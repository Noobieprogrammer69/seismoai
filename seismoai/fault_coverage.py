"""Presence of acquired mapped traces, never national fault completeness or hazard."""

from collections import Counter
from functools import lru_cache

from shapely.geometry import shape

from .efsm20 import country_count
from .geography import camera_bounds, context
from .global_geology import global_layer, index

NOTE = (
    "No mapped records means this acquired inventory has no intersecting traces, not that faults "
    "are absent. Records present also does not establish completeness. Generalized land polygons "
    "omit offshore areas and some small islands; faults outside a country can still matter."
)


@lru_cache(maxsize=1)
def coverage():
    countries = context("countries")
    inventory = global_layer()
    available = bool(inventory.get("available") and countries.get("available"))
    features, tree, _, _ = index() if available else ([], None, None, None)
    items = []
    for country in countries["features"]:
        polygon = shape(country["geometry"])
        counts = Counter()
        if available:
            for i in tree.query(polygon, predicate="intersects"):
                p = features[int(i)]["properties"]
                if p["structure_class"] == "fault_or_unclassified":
                    counts[p.get("source_catalog") or p.get("catalog_name") or "Unspecified"] += 1
        count = sum(counts.values()) if available else None
        items.append(
            {
                "code": country["id"],
                "name": country["properties"]["name"],
                "mapped_segments": count,
                "source_catalogs": dict(counts),
                "efsm20_source_models": country_count(polygon),
                "status": "inventory_unavailable"
                if count is None
                else "mapped_records_present"
                if count
                else "no_records_in_inventory",
                "completeness": "not_established",
                "camera_bounds": camera_bounds(country["geometry"]),
            }
        )
    return {
        "available": available,
        "inventory": "GEM harmonized reference; documented folds/ridge excluded",
        "source_version": inventory.get("metadata", {}).get("version"),
        "acquired_at": inventory.get("metadata", {}).get("downloaded_at"),
        "source_url": inventory.get("metadata", {}).get("source_url"),
        "provider_documentation": "https://github.com/GEMScienceTools/gem-global-active-faults",
        "countries_checked": len(items),
        "countries_with_records": sum((v["mapped_segments"] or 0) > 0 for v in items) if available else None,
        "countries_without_records": sum(v["mapped_segments"] == 0 for v in items) if available else None,
        "completeness": "not_established",
        "definition": "Full original trace intersections with generalized Natural Earth country land geometry; alternative source interpretations remain separate.",
        "limitations": NOTE,
        "countries": items,
    }


def country_support(code):
    return next((v for v in coverage()["countries"] if v["code"] == code), None)
