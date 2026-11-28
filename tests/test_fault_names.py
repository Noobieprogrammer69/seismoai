"""Naming is source provenance, never a nearest-place/fault attribution."""

import pytest

from seismoai.fault_names import fault_identity


def test_published_name_wins_and_original_attributes_are_untouched():
    properties = {"name": " Published fault ", "fs_name": "Larger group", "catalog_id": "test-1"}
    before = properties.copy()
    d = fault_identity(properties, "test-segment")
    assert properties == before
    assert d["name"] == d["map_label"] == "Published fault"
    assert d["source_name"] == " Published fault "
    assert d["fault_system_name"] == "Larger group"
    assert d["name_status"] == "named" and d["name_source_field"] == "name"


def test_group_name_is_available_without_becoming_an_individual_fault_name():
    d = fault_identity({"name": "Unnamed mapped segment", "fs_name": "Published group"}, "test-id")
    assert d["name"] == "Published group · segment test-id"
    assert d["source_name"] is None and d["name_status"] == "group_only"
    assert d["map_label"] == "Published group (group)"
    assert d["name_source_field"] == "fs_name"
    zone = fault_identity({"fz_name": "Published zone"}, "test-id")
    assert zone["fault_system_name"] == "Published zone" and zone["name_source_field"] == "fz_name"


@pytest.mark.parametrize("name", [None, "", "  ", "None", "n/a", "NULL", "Unnamed mapped segment", 0])
def test_missing_names_are_identified_and_never_inferred_from_other_attributes(name):
    properties = {"name": name, "fs_name": "None", "city": "Nearby city", "notes": "Nearby named fault"}
    d = fault_identity(properties, "test-unique-id")
    assert d["name"] == "Mapped segment test-unique-id"
    assert d["source_name"] is d["fault_system_name"] is d["name_source_field"] is None
    assert d["name_status"] == "not_supplied" and d["map_label"] == ""


def test_duplicate_catalog_records_keep_distinct_segment_labels():
    a = fault_identity({"catalog_id": "same", "segment_id": "test:same"}, 1)
    b = fault_identity({"catalog_id": "same", "segment_id": "test:same:2"}, 2)
    assert a["name"] != b["name"]
    assert fault_identity({"name": "Unknown Valley Fault"}, 3)["name_status"] == "named"
