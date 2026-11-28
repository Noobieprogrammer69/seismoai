import hashlib
import json
import re
import shutil
import time
import uuid
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import psutil
from scipy.ndimage import gaussian_filter
from scipy.optimize import minimize, minimize_scalar
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .config import CONFIG, ROOT, utcnow
from .db import ModelVersion, digest_json, initialize, session
from .durable import atomic_path, save_joblib, write_json
from .evaluation import metrics, paired_block_interval
from .features import FEATURES, cells, split_samples
from .resources import check
from .science import occurrence_probability


class PlattCalibrator:
    def fit(self, p, y):
        self.model = LogisticRegression(C=10, max_iter=500).fit(self.transform(p), y)
        return self

    @staticmethod
    def transform(p):
        p = np.clip(np.asarray(p), 1e-6, 1 - 1e-6)
        return np.log(p / (1 - p)).reshape(-1, 1)

    def predict(self, p):
        return self.model.predict_proba(self.transform(p))[:, 1]


def baseline_fit(train, config):
    ids = [cell["id"] for cell in cells(config)]
    global_rate = float(train["count"].mean())
    grouped = train.groupby("cell_id")
    # One cell-window equivalent of regional-rate shrinkage, declared as a modeling assumption.
    rates = {
        cell: float((grouped["count"].sum().get(cell, 0) + global_rate) / (grouped.size().get(cell, 0) + 1))
        for cell in ids
    }
    frequencies = {
        cell: float((grouped.target.sum().get(cell, 0) + 0.5) / (grouped.size().get(cell, 0) + 1))
        for cell in ids
    }
    nrows = len({cell["row"] for cell in cells(config)})
    ncols = len({cell["col"] for cell in cells(config)})
    grid = np.array([rates[cell] for cell in ids]).reshape(nrows, ncols)
    smoothed_grid = gaussian_filter(grid, 0.7, mode="reflect")
    smoothed_grid *= grid.sum() / max(smoothed_grid.sum(), 1e-9)
    smoothed = dict(zip(ids, smoothed_grid.ravel().tolist()))
    base = train.cell_id.map(rates).to_numpy()
    recent = (train.count_7d.values + train.count_30d.values) / 37 * config["horizon_days"]
    result = minimize_scalar(
        lambda a: float(
            np.mean(
                (1 - a) * base
                + a * recent
                - train["count"].values * np.log(np.maximum((1 - a) * base + a * recent, 1e-8))
            )
        ),
        bounds=(0, 1),
        method="bounded",
    )
    return {
        "distribution_version": 2,
        "rates": rates,
        "frequencies": frequencies,
        "smoothed": smoothed,
        "trigger_weight": float(result.x),
        "training_windows": int(train.issuance.nunique()),
    }


def baseline_predict(spec, samples, config):
    expected = samples.cell_id.map(spec["rates"]).to_numpy()
    smooth = samples.cell_id.map(spec["smoothed"]).to_numpy()
    recent = (samples.count_7d.values + samples.count_30d.values) / 37 * config["horizon_days"]
    triggered = (1 - spec["trigger_weight"]) * expected + spec["trigger_weight"] * recent
    frequency = samples.cell_id.map(spec["frequencies"]).to_numpy()
    frequency_mean = np.maximum(expected, frequency) if spec.get("distribution_version") == 2 else expected
    return {
        "historical_frequency": (frequency, frequency_mean),
        "stationary_poisson": (occurrence_probability(expected), expected),
        "smoothed_poisson": (occurrence_probability(smooth), smooth),
        "recent_rate_mixture": (occurrence_probability(triggered), triggered),
    }


def train(mode="all", config=CONFIG, architectures=("gru", "lstm", "tcn"), resume_version=None):
    initialize()
    started = time.perf_counter()
    process = psutil.Process()
    metadata = json.loads((ROOT / "data/features/metadata.json").read_text())
    sample_path = ROOT / metadata.get("samples_path", "data/features/samples.parquet")
    samples = pd.read_parquet(sample_path).reset_index(drop=True)
    if metadata["config"] != config:
        raise ValueError("Feature configuration mismatch; rebuild features")
    tr, cal, val, test = split_samples(samples, config["horizon_days"], config["reporting_delay_days"])
    if min(tr.target.nunique(), cal.target.nunique(), val.target.nunique(), test.target.nunique()) < 2:
        raise ValueError("Insufficient positive and negative examples in chronological splits")
    if resume_version and not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", resume_version):
        raise ValueError("Invalid training version")
    version = resume_version or datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    directory = ROOT / "artifacts/models" / version
    directory.mkdir(parents=True, exist_ok=bool(resume_version))
    state_path = directory / "state.json"
    identity = digest_json(
        {
            "config": config,
            "metadata": metadata,
            "samples_sha256": hashlib.sha256(sample_path.read_bytes()).hexdigest(),
            "mode": mode,
            "architectures": architectures,
        }
    )
    state = {
        "identity": identity,
        "version": version,
        "status": "running",
        "completed_stages": {},
        "resources": check(),
    }
    if resume_version:
        if not state_path.exists():
            raise ValueError(
                "Legacy run has no compatible resume manifest; completed artifacts are preserved"
            )
        state = json.loads(state_path.read_text())
        if state["identity"] != identity:
            raise ValueError("Training inputs/configuration changed; resume with original frozen features")
        if state["status"] == "completed":
            if all(
                path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == state.get(key)
                for path, key in [
                    (directory / "report.json", "report_sha256"),
                    (directory / "bundle.joblib", "bundle_sha256"),
                ]
            ):
                return json.loads((directory / "report.json").read_text())
            state["status"] = "recovering_artifacts"
    write_json(state_path, state)

    def restore(name):
        info = state["completed_stages"].get(name)
        path = directory / (name + ".stage.joblib")
        if not info or not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            return None
        for external, expected in info.get("external_artifacts", {}).items():
            if (
                not (ROOT / external).exists()
                or hashlib.sha256((ROOT / external).read_bytes()).hexdigest() != expected
            ):
                return None
        return joblib.load(path)

    def checkpoint(name, value):
        path = directory / (name + ".stage.joblib")
        save_joblib(path, value)
        state["completed_stages"][name] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        if isinstance(value[0], dict) and value[0].get("path"):
            external = value[0]["path"]
            state["completed_stages"][name]["external_artifacts"] = {
                external: hashlib.sha256((ROOT / external).read_bytes()).hexdigest()
            }
        state.update(
            last_stage=name,
            updated_at=utcnow().isoformat() + "Z",
            resources=__import__("seismoai.resources", fromlist=["snapshot"]).snapshot(),
        )
        write_json(state_path, state)

    if metadata.get("catalog_snapshot"):
        shutil.copy2(ROOT / metadata["catalog_snapshot"], directory / "catalog-snapshot.parquet")
    from .anomaly_reference import fit_reference

    anomaly_reference = fit_reference(tr, directory, config)
    spec = baseline_fit(tr, config)
    predictions = baseline_predict(spec, samples, config)
    models, calibrators, deep, durations = {}, {}, {}, {}
    cal_mask = samples.index.isin(cal.index)
    val_mask = samples.index.isin(val.index)
    test_mask = samples.index.isin(test.index)
    if mode in ("all", "ml"):
        candidates = {
            "logistic_regression": make_pipeline(
                StandardScaler(),
                LogisticRegression(C=0.1, max_iter=500, class_weight="balanced", random_state=config["seed"]),
            ),
            "random_forest": RandomForestClassifier(
                n_estimators=80,
                max_depth=7,
                min_samples_leaf=15,
                class_weight="balanced_subsample",
                n_jobs=config["threads"],
                random_state=config["seed"],
            ),
            "hist_gradient_boosting": HistGradientBoostingClassifier(
                max_iter=80,
                max_leaf_nodes=10,
                l2_regularization=5,
                early_stopping=False,
                random_state=config["seed"],
            ),
            "poisson_boosting": HistGradientBoostingRegressor(
                loss="poisson",
                max_iter=80,
                max_leaf_nodes=10,
                l2_regularization=5,
                early_stopping=False,
                random_state=config["seed"],
            ),
        }
        for name, model in candidates.items():
            restored = restore(name)
            if restored:
                model, calibrator, prediction, duration = restored
                models[name], calibrators[name], predictions[name], durations[name] = (
                    model,
                    calibrator,
                    prediction,
                    duration,
                )
                continue
            check()
            tick = time.perf_counter()
            with threadpool_limits(config["threads"]):
                model.fit(tr[FEATURES], tr["count"] if name == "poisson_boosting" else tr.target)
                if name == "poisson_boosting":
                    expected = np.maximum(0, model.predict(samples[FEATURES]))
                    p = occurrence_probability(expected)
                else:
                    p = model.predict_proba(samples[FEATURES])[:, 1]
                    expected = -np.log1p(-np.clip(p, 0, 1 - 1e-7))
            calibrator = PlattCalibrator().fit(p[cal_mask], cal.target)
            probability = calibrator.predict(p)
            predictions[name] = (probability, -np.log1p(-np.clip(probability, 0, 1 - 1e-7)))
            models[name], calibrators[name] = model, calibrator
            durations[name] = {"seconds": time.perf_counter() - tick}
            checkpoint(name, (model, calibrator, predictions[name], durations[name]))
            print(f"Trained {name} in {durations[name]['seconds']:.2f}s", flush=True)
    if mode in ("all", "dl"):
        from .deep import train_sequence

        stop_boundary = sorted(tr.issuance.unique())[int(tr.issuance.nunique() * 0.85)]
        early = tr[tr.issuance >= stop_boundary]
        fit_tr = tr[tr.label_end + pd.Timedelta(days=config["reporting_delay_days"]) <= stop_boundary]
        for name in architectures:
            restored = restore(name)
            if restored:
                deep[name], calibrators[name], predictions[name], durations[name] = restored
                continue
            deep[name], raw, durations[name] = train_sequence(
                samples, fit_tr, early, config, name, directory / f"{name}.pt", resume=bool(resume_version)
            )
            calibrator = PlattCalibrator().fit(raw[cal_mask], cal.target)
            probability = calibrator.predict(raw)
            predictions[name] = (probability, -np.log1p(-np.clip(probability, 0, 1 - 1e-7)))
            calibrators[name] = calibrator
            checkpoint(name, (deep[name], calibrator, predictions[name], durations[name]))
    # Weights learned exclusively on model-selection validation windows, with final test untouched.
    names = list(predictions)
    if len(names) > 4:
        matrix = np.column_stack([predictions[n][0][val_mask] for n in names])
        y = val.target.values

        def objective(w):
            return float(
                -np.mean(
                    y * np.log(np.clip(matrix @ w, 1e-7, 1 - 1e-7))
                    + (1 - y) * np.log(np.clip(1 - matrix @ w, 1e-7, 1))
                )
            )

        fitted = minimize(
            objective,
            np.ones(len(names)) / len(names),
            bounds=[(0, 1)] * len(names),
            constraints={"type": "eq", "fun": lambda w: w.sum() - 1},
            method="SLSQP",
        )
        weights = dict(zip(names, fitted.x.tolist())) if fitted.success else {}
        if weights:
            predictions["validation_ensemble"] = (
                sum(weights[n] * predictions[n][0] for n in names),
                sum(weights[n] * predictions[n][1] for n in names),
            )
    else:
        weights = {}
    baseline = predictions["stationary_poisson"][0]
    val_brier = metrics(val.target, baseline[val_mask])["brier"]
    val_results = {
        name: metrics(val.target, p[val_mask], val["count"], count[val_mask], val_brier)
        for name, (p, count) in predictions.items()
    }
    chosen = min(val_results, key=lambda name: val_results[name]["brier"])
    selection_interval = paired_block_interval(
        val.target, baseline[val_mask], predictions[chosen][0][val_mask], val.issuance.values
    )
    lower = selection_interval["ci95"][0]
    # Conservative promotion: 2% validation Brier gain, positive block interval, no log-loss deterioration.
    promoted = (
        chosen != "stationary_poisson"
        and val_results[chosen]["brier_skill"] > 0.02
        and lower is not None
        and lower > 0
        and val_results[chosen]["log_loss"] <= val_results["stationary_poisson"]["log_loss"]
    )
    selected = chosen if promoted else "stationary_poisson"
    test_brier = metrics(test.target, baseline[test_mask])["brier"]
    test_results = {}
    for name, (p, count) in predictions.items():
        result = metrics(test.target, p[test_mask], test["count"], count[test_mask], test_brier)
        result["paired_baseline_comparison"] = paired_block_interval(
            test.target, baseline[test_mask], p[test_mask], test.issuance.values
        )
        result["baseline_comparisons"] = {
            baseline_name: paired_block_interval(
                test.target, predictions[baseline_name][0][test_mask], p[test_mask], test.issuance.values
            )
            for baseline_name in (
                "historical_frequency",
                "stationary_poisson",
                "smoothed_poisson",
                "recent_rate_mixture",
            )
        }
        result["information_gain_nats_per_cell_window"] = (
            metrics(test.target, baseline[test_mask])["log_loss"] - result["log_loss"]
        )
        test_results[name] = result
    split_report = {
        name: {
            "start": str(part.issuance.min()),
            "last_issue": str(part.issuance.max()),
            "last_label_end": str(part.label_end.max()),
            "samples": len(part),
            "positive_samples": int(part.target.sum()),
            "windows": int(part.issuance.nunique()),
        }
        for name, part in zip(("training", "calibration", "selection", "test"), (tr, cal, val, test))
    }
    bundle = {
        "schema_version": 2,
        "version": version,
        "config": config,
        "metadata": metadata,
        "baseline": spec,
        "models": models,
        "calibrators": calibrators,
        "deep": deep,
        "ensemble_weights": weights,
        "selected": selected,
        "features": FEATURES,
    }
    artifact_path = directory / "bundle.joblib"
    save_joblib(artifact_path, bundle)
    report = {
        "version": version,
        "created_at": utcnow().isoformat() + "Z",
        "configuration": config,
        "feature_metadata": metadata,
        "splits": split_report,
        "selected_model": selected,
        "best_validation_candidate": chosen,
        "promotion_passed": bool(promoted),
        "selection_interval": selection_interval,
        "selection_results": val_results,
        "test_results": test_results,
        "training": durations,
        "total_seconds": time.perf_counter() - started,
        "resident_memory_mb_end": process.memory_info().rss / 1048576,
        "seed": config["seed"],
        "anomaly_reference": anomaly_reference,
        "ensemble_weights": weights,
        "feature_importance": {
            name: [
                {"feature": feature, "value": float(value)}
                for feature, value in zip(FEATURES, model.feature_importances_)
            ]
            for name, model in models.items()
            if hasattr(model, "feature_importances_")
        },
        "limitations": [
            "Retrospective revised catalog with a fixed reporting-delay approximation",
            "M4.0 acquisition floor cannot prove regional magnitude completeness",
            "One regional configuration and one final holdout; multiple model comparisons are exploratory",
            "Overlapping sequences retained within chronological splits; bootstrap keeps spatial cells together",
            "Recent-rate mixture is NOT ETAS; secondary triggering is not implemented",
            "Classifier-implied Poisson means are assumptions, not separately calibrated counts",
            "No official hazard, shaking, damage, tsunami or early-warning interpretation",
        ],
    }
    # Promotion must protect the incumbent and cannot recycle its already inspected test set.
    pointer_path = ROOT / "artifacts/models/active.json"
    eligible = not pointer_path.exists()
    promotion_reason = "Initial model; validation gate determines baseline or candidate"
    if pointer_path.exists():
        incumbent = load_active()
        incumbent_last = pd.Timestamp(incumbent["metadata"]["last_issue"])
        eligible = bool(val.issuance.min() > incumbent_last + pd.Timedelta(days=config["horizon_days"]))
        promotion_reason = "No fresh selection period beyond incumbent's inspected data; retain incumbent"
        if eligible and incumbent["config"] == config:
            from .forecasting import predict

            incumbent_p = predict(incumbent, samples)[0][val_mask]
            incumbent_metrics = metrics(val.target, incumbent_p)
            interval = paired_block_interval(
                val.target, incumbent_p, predictions[selected][0][val_mask], val.issuance
            )
            eligible = bool(
                interval["ci95"][0] is not None
                and interval["ci95"][0] > 0
                and val_results[selected]["brier"] < 0.98 * incumbent_metrics["brier"]
                and val_results[selected]["log_loss"] <= incumbent_metrics["log_loss"]
            )
            promotion_reason = (
                "Fresh validation comparison with incumbent passed"
                if eligible
                else "Incumbent comparison failed"
            )
        elif eligible:
            eligible = False
            promotion_reason = "Configuration differs from incumbent; controlled comparison required"
    report["activated"] = eligible
    report["activation_reason"] = promotion_reason
    write_json(directory / "report.json", report)
    write_json(ROOT / "artifacts/reports/latest-training.json", report)
    if eligible:
        write_json(
            pointer_path,
            {
                "version": version,
                "path": str(artifact_path.relative_to(ROOT)),
                "sha256": __import__("hashlib").sha256(artifact_path.read_bytes()).hexdigest(),
            },
        )
    with session() as db:
        db.merge(ModelVersion(id=version, report=report, artifact_path=str(artifact_path.relative_to(ROOT))))
    output = pd.DataFrame(
        {
            "issuance": test.issuance,
            "cell_id": test.cell_id,
            "observed": test.target,
            **{n: p[test_mask] for n, (p, _) in predictions.items()},
        }
    )
    with atomic_path(directory / "test-predictions.parquet") as temporary:
        output.to_parquet(temporary, index=False)
    state.update(
        status="completed",
        finished_at=utcnow().isoformat() + "Z",
        report_sha256=hashlib.sha256((directory / "report.json").read_bytes()).hexdigest(),
        bundle_sha256=hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
    )
    write_json(state_path, state)
    return report


def load_active():
    pointer = ROOT / "artifacts/models/active.json"
    if not pointer.exists():
        raise ValueError("No trained model artifacts. Run make train.")
    info = json.loads(pointer.read_text())
    path = __import__("pathlib").Path(ROOT / info["path"])
    if __import__("hashlib").sha256(path.read_bytes()).hexdigest() != info["sha256"]:
        raise ValueError("Artifact checksum mismatch")
    bundle = joblib.load(path)  # Only locally generated artifacts, never uploaded files.
    bundle["_artifact_sha256"] = info["sha256"]
    return bundle


def walk_forward():
    metadata = json.loads((ROOT / "data/features/metadata.json").read_text())
    samples = pd.read_parquet(ROOT / metadata.get("samples_path", "data/features/samples.parquet"))
    dates = np.array(sorted(samples.issuance.unique()))
    # Expanding origins before the final test; no final test reuse for tuning.
    results = []
    for fraction in (0.35, 0.50, 0.65):
        i = int(len(dates) * fraction)
        left, right = dates[i], dates[min(i + int(len(dates) * 0.1), int(len(dates) * 0.8) - 1)]
        train_rows = samples[(samples.label_end <= left) & (samples.issuance < left)]
        test_rows = samples[(samples.issuance >= left) & (samples.label_end <= right)]
        spec = baseline_fit(train_rows, CONFIG)
        base = baseline_predict(spec, test_rows, CONFIG)["stationary_poisson"][0]
        model = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=500, random_state=42))
        model.fit(train_rows[FEATURES], train_rows.target)
        prediction = model.predict_proba(test_rows[FEATURES])[:, 1]
        results.append(
            {
                "origin": str(left),
                "end": str(right),
                "training_samples": len(train_rows),
                "poisson": metrics(test_rows.target, base),
                "logistic_regression_uncalibrated": metrics(
                    test_rows.target, prediction, baseline_brier=metrics(test_rows.target, base)["brier"]
                ),
            }
        )
    (ROOT / "artifacts/reports/walk-forward.json").write_text(json.dumps(results, indent=2))
    return results
