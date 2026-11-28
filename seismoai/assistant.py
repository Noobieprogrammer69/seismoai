"""Bounded deterministic question routing. No arbitrary SQL, external LLM or invented facts."""

import hashlib
import json
import re

from .config import ROOT, utcnow
from .db import digest_json

USGS = "https://www.usgs.gov/programs/earthquake-hazards/science/science-earthquakes"


def answer(question):
    text = question.strip().casefold()
    result = {
        "generated_at": utcnow().isoformat() + "Z",
        "question": question,
        "method": "Deterministic intent routing, parameterized database/geodesic queries and curated scientific templates",
        "paragraphs": [],
        "sources": [],
        "limitations": [
            "Acquired catalog and mapped context are incomplete. No exact earthquake prediction, imminent-event assessment or safety advice is generated."
        ],
    }

    def cite(title, url):
        result["sources"].append({"title": title, "url": url})

    if any(
        v in text
        for v in ("imminent", "exact date", "when will", "next earthquake", "will an earthquake", "safe")
    ):
        result["paragraphs"] = [
            "The available evidence cannot establish an exact future earthquake date, location or magnitude, or declare a location safe. Use occurrence forecasts only with their defined area, magnitude, validity period and validation limits."
        ]
        cite(
            "USGS earthquake prediction",
            "https://www.usgs.gov/faqs/can-you-predict-earthquakes",
        )
    elif "magnitude" in text and "intensity" in text:
        result["paragraphs"] = [
            "Magnitude describes an earthquake's size from seismic observations. Intensity describes shaking and effects at a particular location. One earthquake can have many local intensity values.",
            "Magnitude alone cannot specify shaking at your home. Distance, rupture, depth, propagation and site conditions matter. Different magnitude scales can also differ.",
        ]
        cite(
            "USGS magnitude, energy and intensity",
            "https://www.usgs.gov/programs/earthquake-hazards/earthquake-magnitude-energy-release-and-shaking-intensity",
        )
    elif any(v in text for v in ("best model", "performed best", "random forest", "forecast model")):
        pointer_path = ROOT / "artifacts/research/latest.json"
        if not pointer_path.exists():
            result["paragraphs"] = [
                "No saved corrected model comparison is available in this installation. Train and evaluate a research run before comparing forecasting skill. No model ranking or score is inferred."
            ]
            cite("AI Research Lab", "/research")
            result["query_hash"] = digest_json({"question": text, "status": "comparison_unavailable"})
            return result
        pointer = json.loads(pointer_path.read_text())
        path = ROOT / pointer["directory"] / "report.json"
        if hashlib.sha256(path.read_bytes()).hexdigest() != pointer["report_sha256"]:
            raise ValueError("Research report failed integrity check")
        report = json.loads(path.read_text())
        scores = report["test_results"]
        best = min(scores, key=lambda k: scores[k]["brier"])
        result["paragraphs"] = [
            f"In saved experiment {pointer['version']}, {best.replace('_', ' ')} had the lowest reported held-out Brier score: {scores[best]['brier']:.5f}. Lower is better on identical targets.",
            "This test period was previously inspected, so this is an exploratory comparison. No prospective forecasting skill or transfer to another region has been established. The active legacy model is preserved separately; no automatic replacement follows this answer.",
        ]
        result["evidence"] = {
            "experiment": pointer["version"],
            "configuration": report["configuration"],
            "test_brier": {k: v["brier"] for k, v in scores.items()},
            "report_sha256": pointer["report_sha256"],
        }
        cite("Saved experiment evaluation", "/upgrade")
        cite("Forecast competition", "/competition")
    elif "probability" in text or "forecast mean" in text:
        result["paragraphs"] = [
            "An occurrence probability estimates the chance of at least one cataloged earthquake meeting a magnitude threshold inside a defined area during a stated future window. It is not the probability of damaging shaking, tsunami or building damage.",
            "Read the baseline, model version, data cutoff and validation evidence together. Cell probabilities cannot simply be added to obtain a regional probability. Among many comparable calibrated 10% forecasts, about one in ten would contain an event; an individual forecast is not a guarantee.",
        ]
        cite("Forecast definitions and limitations", "/methodology")
    elif "fault" in text and any(v in text for v in ("nearest", "near ", "distance", "close")):
        place_path = ROOT / "data/processed/geology/reference-places.json"
        if not place_path.exists():
            place_path = ROOT / "apps/web/public/places-naturalearth.json"
        places = json.loads(place_path.read_text()) if place_path.exists() else []
        matches = [p for p in places if len(p["name"]) > 2 and p["name"].casefold() in text]
        matches.sort(key=lambda p: len(p["name"]), reverse=True)
        if not matches:
            result["paragraphs"] = [
                "I could not identify an unambiguous reference place. Use Global Fault Explorer to enter coordinates or select a point; distances use the WGS84 ellipsoid and original mapped traces."
            ]
        else:
            names = [p for p in matches if p["name"].casefold() == matches[0]["name"].casefold()]
            if len(names) > 1:
                result["paragraphs"] = [
                    "This place name has multiple reference matches. Select exact coordinates in Global Fault Explorer before comparing fault distances."
                ]
            else:
                from .global_geology import proximity

                p = matches[0]
                near = proximity(p["latitude"], p["longitude"], 3)
                if not near.get("items"):
                    result["paragraphs"] = [
                        "Mapped global fault geometry is unavailable. Run the documented global layer acquisition, then repeat the query. No distance or absence of faults is inferred."
                    ]
                    result["query_hash"] = digest_json({"question": text, "status": "geology_unavailable"})
                    return result
                result["paragraphs"] = [
                    f"For the Natural Earth reference point {p['name']} ({p['latitude']:.4f}°, {p['longitude']:.4f}°), the nearest acquired mapped trace is {near['items'][0]['name']}, {near['items'][0]['distance_km']:.2f} km away.",
                    "This is surface-trace proximity, not a causative fault association or a hazard/safety boundary. Constituent interpretations can overlap; mapping uncertainty is not quantified.",
                ]
                result["evidence"] = {
                    "reference_place": p,
                    "nearest": near["items"],
                    "method": near["method"],
                }
        cite("GEM mapped fault compilation", "https://github.com/GEMScienceTools/gem-global-active-faults")
        cite("Global Fault Explorer", "/faults")
    elif any(
        v in text
        for v in (
            "country",
            "japan",
            "california",
            "chile",
            "philippines",
            "new zealand",
            "indonesia",
            "taiwan",
        )
    ):
        from .geography import context, country

        choices = [f for f in context("countries")["features"] if f["properties"]["name"].casefold() in text]
        if choices:
            feature = max(choices, key=lambda f: len(f["properties"]["name"]))
            d = country(feature["id"], 30)
            result["paragraphs"] = [
                f"The acquired catalog contains {d['recent_count']} recorded earthquakes inside {feature['properties']['name']}'s generalized land polygon over the past 30 days. Offshore events are excluded by this definition.",
                f"Intersecting PB2002 plate context: {', '.join(p['name'] for p in d['plates'])}. Plate interactions help explain broad patterns of seismicity; proximity alone does not identify which structure produced an event.",
                "These are acquired observations with unequal thresholds and historical coverage, not a national hazard ranking or proof of forecast skill.",
            ]
            result["evidence"] = {
                k: d[k]
                for k in (
                    "coverage",
                    "days",
                    "recorded_count",
                    "recent_count",
                    "plates",
                    "forecast_status",
                    "limitations",
                )
            }
            cite("Country Intelligence · exact land-polygon query", "/countries")
            cite("Bird PB2002 plate model", "https://doi.org/10.1029/2001GC000252")
        else:
            result["paragraphs"] = [
                "Select a supported country in Country Intelligence, or a coordinate and radius in Location Intelligence. I cannot infer a supported region from this question."
            ]
    else:
        result["paragraphs"] = [
            "This version supports bounded questions about magnitude versus intensity, forecast probability, saved model performance, nearest mapped faults to named reference places, and acquired country seismicity. Rephrase using one of those topics. It does not run arbitrary research or invent missing information."
        ]
    result["query_hash"] = digest_json(
        {
            "question": re.sub(r"\s+", " ", text),
            "evidence": result.get("evidence"),
            "generated_at": result["generated_at"],
        }
    )
    return result
