"""Frozen exploratory comparisons. Never promote against a previously inspected holdout."""

import hashlib
import json
import shutil
import time
import uuid

import joblib
import numpy as np
import pandas as pd
import psutil
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from . import etas, point_process
from .config import ROOT, utcnow
from .db import digest_json
from .durable import save_joblib, write_json
from .evaluation import metrics, paired_block_interval
from .features import FEATURES, cell_events, cells, split_samples
from .science import completeness, occurrence_probability
from .training import PlattCalibrator, baseline_fit, baseline_predict, load_active

EXTRA = [
    "count_3d",
    "count_14d",
    "interevent_cv",
    "missing_depth_fraction",
    "mc_maxc",
    "mc_missing",
    "b_missing",
    "depth_std_365d",
]


def augment(frame, samples, config):
    rows = []
    for issue, group in samples.groupby("issuance", sort=True):
        cutoff = issue - pd.Timedelta(days=config["reporting_delay_days"])
        history = frame[
            (frame.time < cutoff)
            & (frame.time >= cutoff - pd.Timedelta(days=365))
            & (frame.magnitude >= config["threshold"])
        ]
        for cell in cells(config):
            past = cell_events(history, cell).sort_values("time")
            gaps = past.time.diff().dt.total_seconds().dropna().values / 86400
            mc = completeness(past.magnitude.values)
            rows.append(
                {
                    "count_3d": int((past.time >= cutoff - pd.Timedelta(days=3)).sum()),
                    "count_14d": int((past.time >= cutoff - pd.Timedelta(days=14)).sum()),
                    "interevent_cv": float(gaps.std() / max(gaps.mean(), 1e-8)) if len(gaps) >= 3 else 0,
                    "missing_depth_fraction": float(past.depth.isna().mean()) if len(past) else 1,
                    "mc_maxc": mc or 0,
                    "mc_missing": int(mc is None),
                    "b_missing": int(len(past) < 30),
                    "depth_std_365d": float(past.depth.std(ddof=0)) if past.depth.notna().sum() else 0,
                }
            )
    return pd.concat([samples.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


class ResidualPoisson:
    """Positive count-rate correction to a frozen scientific background offset."""

    def fit(self, x, y, baseline):
        self.scaler = StandardScaler().fit(x)
        z = np.column_stack((np.ones(len(x)), self.scaler.transform(x)))
        offset = np.log(np.maximum(baseline, 1e-8))

        def objective(w):
            eta = np.clip(offset + z @ w, -15, 10)
            mean = np.exp(eta)
            loss = np.mean(mean - y * eta) + 0.1 * (w[1:] ** 2).sum()
            gradient = z.T @ (mean - y) / len(y) + np.r_[0, 0.2 * w[1:]]
            return loss, gradient

        result = minimize(objective, np.zeros(z.shape[1]), jac=True, method="L-BFGS-B")
        self.weights = result.x
        self.converged = bool(result.success)
        return self

    def predict(self, x, baseline):
        z = np.column_stack((np.ones(len(x)), self.scaler.transform(x)))
        return np.exp(np.clip(np.log(np.maximum(baseline, 1e-8)) + z @ self.weights, -15, 10))


def run(repeats=128, source_version="20261126T140435-189f16", benchmark=False):
    tick = time.perf_counter()
    version = "v2-" + utcnow().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    directory = ROOT / "artifacts/research" / version
    directory.mkdir(parents=True)
    source = ROOT / "artifacts/models" / source_version
    original = json.loads((source / "report.json").read_text())
    config = original["configuration"]
    benchmark_report = benchmark_probe(directory, config) if benchmark else None
    frame = pd.read_parquet(source / "catalog-snapshot.parquet")
    original_samples = pd.read_parquet(ROOT / "data/features/samples.parquet").reset_index(drop=True)
    meta = json.loads((ROOT / "data/features/metadata.json").read_text())
    if meta["dataset_hash"] != original["feature_metadata"]["dataset_hash"] or meta["config"] != config:
        raise ValueError(
            "Frozen feature catalog/config differs; regenerate from the source snapshot before comparing"
        )
    samples = augment(frame, original_samples, config)
    samples.to_parquet(directory / "samples.parquet", index=False)
    shutil.copy2(source / "catalog-snapshot.parquet", directory / "catalog-snapshot.parquet")
    tr, cal, val, test = split_samples(samples, config["horizon_days"], config["reporting_delay_days"])
    spec = baseline_fit(tr, config)
    predictions = baseline_predict(spec, samples, config)
    baseline_mean = predictions["stationary_poisson"][1]
    models, calibrators, durations = {}, {}, {}
    mask_cal, mask_test, mask_val = [samples.index.isin(p.index) for p in (cal, test, val)]
    for name, features in [
        ("random_forest_reference", FEATURES),
        ("random_forest_enriched", FEATURES + EXTRA),
    ]:
        start = time.perf_counter()
        model = RandomForestClassifier(
            n_estimators=80,
            max_depth=7,
            min_samples_leaf=15,
            class_weight="balanced_subsample",
            random_state=config["seed"],
            n_jobs=2,
        )
        with threadpool_limits(2):
            model.fit(tr[features], tr.target)
            raw = model.predict_proba(samples[features])[:, 1]
        calibration = PlattCalibrator().fit(raw[mask_cal], cal.target)
        p = calibration.predict(raw)
        predictions[name] = (p, -np.log1p(-np.clip(p, 0, 1 - 1e-7)))
        models[name], calibrators[name] = model, calibration
        durations[name] = {"seconds": time.perf_counter() - start}
    residual = ResidualPoisson().fit(tr[FEATURES + EXTRA], tr["count"].values, baseline_mean[tr.index])
    mean = residual.predict(samples[FEATURES + EXTRA], baseline_mean)
    predictions["poisson_residual"] = (occurrence_probability(mean), mean)
    models["poisson_residual"] = residual
    # NB2 shared dispersion fitted using natural, unresampled training count observations.
    y, mu = tr["count"].values, baseline_mean[tr.index]

    def nb_loss(logr):
        r = np.exp(logr)
        return -float(
            np.sum(
                gammaln(y + r)
                - gammaln(r)
                - gammaln(y + 1)
                + r * np.log(r / (r + mu))
                + y * np.log(np.maximum(mu, 1e-10) / (r + mu))
            )
        )

    nb = minimize_scalar(nb_loss, bounds=(-4, 10), method="bounded")
    dispersion = float(np.exp(nb.x))
    predictions["negative_binomial"] = (
        -np.expm1(-dispersion * np.log1p(baseline_mean / dispersion)),
        baseline_mean,
    )
    # Independent internal early stopping, followed by untouched external calibration.
    from .deep import train_sequence

    boundary = sorted(tr.issuance.unique())[int(tr.issuance.nunique() * 0.85)]
    early = tr[tr.issuance >= boundary]
    fit_tr = tr[tr.label_end + pd.Timedelta(days=config["reporting_delay_days"]) <= boundary]
    deep, raw, durations["gru"] = train_sequence(samples, fit_tr, early, config, "gru", directory / "gru.pt")
    calibrators["gru"] = PlattCalibrator().fit(raw[mask_cal], cal.target)
    p = calibrators["gru"].predict(raw)
    predictions["gru"] = (p, -np.log1p(-np.clip(p, 0, 1 - 1e-7)))
    train_end = tr.label_end.max()
    train_start = train_end - pd.Timedelta(days=3 * 365)
    print("Fitting regional ETAS and recurrent point process", flush=True)
    etas_spec = etas.fit(frame, config, train_start, train_end)
    npp_spec = point_process.fit(frame, config, train_start, train_end, directory / "point-process.pt")
    write_json(directory / "etas.json", etas_spec)
    write_json(directory / "point-process.json", npp_spec)
    for name, model_spec, generator in [
        ("regional_etas", etas_spec, etas.simulate),
        ("recurrent_point_process", npp_spec, point_process.simulate),
    ]:
        start = time.perf_counter()
        probability, expected = np.full(len(samples), np.nan), np.full(len(samples), np.nan)
        for k, (issue, group) in enumerate(samples[mask_val | mask_test].groupby("issuance", sort=True)):
            cutoff = issue - pd.Timedelta(days=config["reporting_delay_days"])
            catalogs = generator(
                model_spec,
                frame,
                cutoff,
                config["horizon_days"] + config["reporting_delay_days"],
                repeats=repeats,
                seed=config["seed"] + k,
            )
            summary = etas.summarize(
                catalogs,
                config,
                start_days=config["reporting_delay_days"],
                horizon_days=config["horizon_days"],
            )
            probability[group.index], expected[group.index] = (
                summary["probability"],
                summary["expected_count"],
            )
        predictions[name] = (probability, expected)
        durations[name] = {"forecast_seconds": time.perf_counter() - start, "catalogs_per_window": repeats}
        print(f"Evaluated {name}", flush=True)
    results = {}
    reference = predictions["random_forest_reference"][0][mask_test]
    poisson = predictions["stationary_poisson"][0][mask_test]
    for name, (p, e) in predictions.items():
        result = metrics(
            test.target, p[mask_test], test["count"], e[mask_test], metrics(test.target, poisson)["brier"]
        )
        result["versus_reference_rf"] = paired_block_interval(
            test.target, reference, p[mask_test], test.issuance.values
        )
        result["versus_etas"] = paired_block_interval(
            test.target, predictions["regional_etas"][0][mask_test], p[mask_test], test.issuance.values
        )
        results[name] = result
    selection = {
        name: metrics(val.target, p[mask_val], val["count"], e[mask_val])
        for name, (p, e) in predictions.items()
    }
    best = min(selection, key=lambda name: selection[name]["brier"])
    save_joblib(
        directory / "candidates.joblib",
        {
            "config": config,
            "baseline": spec,
            "models": models,
            "calibrators": calibrators,
            "gru": deep,
            "negative_binomial_size": dispersion,
            "features": FEATURES + EXTRA,
        },
    )
    pd.DataFrame(
        {
            "issuance": test.issuance,
            "cell_id": test.cell_id,
            "observed": test.target,
            **{name: p[mask_test] for name, (p, _) in predictions.items()},
        }
    ).to_parquet(directory / "test-predictions.parquet", index=False)
    report = {
        "version": version,
        "created_at": utcnow().isoformat() + "Z",
        "status": "exploratory_retrospective_not_promoted",
        "source_version": source_version,
        "configuration": config,
        "dataset_hash": digest_json(frame[["id", "raw_hash"]].values.tolist()),
        "catalog_events": len(frame),
        "features": FEATURES + EXTRA,
        "splits": {
            name: {
                "samples": len(part),
                "windows": int(part.issuance.nunique()),
                "first_issue": str(part.issuance.min()),
                "last_issue": str(part.issuance.max()),
                "label_available_by": str(
                    part.label_end.max() + pd.Timedelta(days=config["reporting_delay_days"])
                ),
            }
            for name, part in zip(("training", "calibration", "selection", "test"), (tr, cal, val, test))
        },
        "selection_results": selection,
        "best_validation_candidate": best,
        "test_results": results,
        "training": durations,
        "etas": etas_spec,
        "point_process": npp_spec,
        "negative_binomial_size": dispersion,
        "total_seconds": time.perf_counter() - tick,
        "resident_memory_mb_end": psutil.Process().memory_info().rss / 1048576,
        "active_version_retained": load_active()["version"],
        "limitations": [
            "Previously examined final test; no fresh blind evidence and no automatic activation",
            "Corrected label-availability purge and independent GRU early-stopping segment",
            "RF reference/enriched are identical models except added feature set; same splits and catalog",
            "Point processes use a declared three-year fit for bounded likelihood memory; other baselines use the complete training partition",
            "ETAS simulation sampling error remains; 0/1 Monte Carlo probabilities are clipped by scoring only",
            "Conditional Poisson count metrics for classifiers are distribution assumptions, not calibrated count forecasts",
            "No proof of regional catalog completeness; mixed magnitude types are not converted without a calibrated relation",
            "No confirmed short-term earthquake precursors or official safety interpretation",
        ],
    }
    if benchmark_report:
        report["benchmark"] = benchmark_report
    write_json(directory / "report.json", report)
    pointer = {
        "version": version,
        "directory": str(directory.relative_to(ROOT)),
        "report_sha256": hashlib.sha256((directory / "report.json").read_bytes()).hexdigest(),
    }
    write_json(ROOT / "artifacts/research/latest.json", pointer)
    print(
        json.dumps(
            {
                "version": version,
                "seconds": report["total_seconds"],
                "best_validation": best,
                "test_brier": {n: r["brier"] for n, r in results.items()},
            },
            indent=2,
        ),
        flush=True,
    )
    return report


def recover_completed(version):
    """Re-open the checksummed completed run without fitting any model again."""
    pointer = json.loads((ROOT / "artifacts/research/latest.json").read_text())
    if version != pointer["version"]:
        raise ValueError(
            "Only the recorded completed research run can be recovered automatically; partial legacy runs are retained for inspection"
        )
    directory = ROOT / pointer["directory"]
    path = directory / "report.json"
    if hashlib.sha256(path.read_bytes()).hexdigest() != pointer["report_sha256"]:
        raise ValueError("Research report checksum mismatch")
    report = json.loads(path.read_text())
    frame = pd.read_parquet(directory / "catalog-snapshot.parquet")
    if digest_json(frame[["id", "raw_hash"]].values.tolist()) != report["dataset_hash"]:
        raise ValueError("Research catalog checksum mismatch")
    joblib.load(directory / "candidates.joblib")  # Trusted local artifacts only.
    point_process.load(report["point_process"])
    return report


def benchmark_probe(directory, config):
    path = ROOT / "data/raw/benchmarks/ComCat_catalog.csv"
    if not path.exists():
        return {"status": "unavailable", "reason": "Run scripts/acquire_npp_benchmark.py first"}
    frame = pd.read_csv(path, parse_dates=["time"])
    # Small declared protocol probe, not the paper's full training/reproduction.
    cfg = config | {
        "name": "earthquakenpp-comcat-probe",
        "bounds": [-124.5, 31, -113, 43],
        "cell_degrees": 3,
        "threshold": 2.5,
    }
    model = point_process.fit(
        frame, cfg, "1997-01-01", "1998-01-01", directory / "benchmark-npp.pt", epochs=4
    )
    comparison = etas.fit(frame, cfg, "1997-01-01", "1998-01-01", max_pairs=4_000_000, maxiter=30)
    dates = pd.date_range("2007-01-01", "2007-03-01", freq="7D")
    observed, pn, pe = [], [], []
    for i, issue in enumerate(dates):
        target = frame[(frame.time >= issue) & (frame.time < issue + pd.Timedelta(days=7))]
        observed.extend([int(len(cell_events(target, c)) > 0) for c in cells(cfg)])
        for spec, generator, values in [(model, point_process.simulate, pn), (comparison, etas.simulate, pe)]:
            values.extend(
                etas.summarize(generator(spec, frame, issue, 7, repeats=64, seed=42 + i), cfg)["probability"]
            )
    return {
        "status": "protocol_probe_not_full_reproduction",
        "source_records": len(frame),
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "npp": model,
        "etas": comparison,
        "evaluation_start": str(dates.min()),
        "last_issue": str(dates.max()),
        "npp_metrics": metrics(observed, pn),
        "etas_metrics": metrics(observed, pe),
        "limitations": [
            "Nine weekly evaluation windows and shortened training; cannot reproduce paper scores",
            "Original lightweight neural architecture and restricted ETAS differ from author implementations",
            "Benchmark evaluated separately; never merged into Philippine observations",
        ],
    }
