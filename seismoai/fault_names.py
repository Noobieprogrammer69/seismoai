"""Source-backed display labels, keeping segment and group names distinct."""

MISSING_NAMES = {
    "",
    "none",
    "null",
    "nan",
    "n/a",
    "unknown",
    "unnamed",
    "unnamed fault",
    "unnamed mapped segment",  # Legacy application fallback, not a published name.
    "-",
}


def supplied_name(value):
    if not isinstance(value, str) or value.strip().casefold() in MISSING_NAMES:
        return None
    return value.strip()


def fault_identity(properties, identifier):
    """Derive UI text without inferring a name from proximity or another trace."""
    name_field = next((k for k in ("name", "Name") if supplied_name(properties.get(k))), None)
    group_field = next((k for k in ("fs_name", "fz_name") if supplied_name(properties.get(k))), None)
    source_name = properties.get(name_field) if name_field else None
    group = supplied_name(properties.get(group_field)) if group_field else None
    segment = str(properties.get("segment_id") or identifier)
    if name_field:
        label = supplied_name(source_name)
        status, field, map_label = "named", name_field, label
    elif group_field:
        label = f"{group} · segment {segment}"
        status, field, map_label = "group_only", group_field, f"{group} (group)"
    else:
        label = f"Mapped segment {segment}"
        # Do not label thousands of nameless traces with identical generic map text.
        status, field, map_label = "not_supplied", None, ""
    return {
        "name": label,
        "source_name": source_name,
        "fault_system_name": group,
        "name_status": status,
        "name_source_field": field,
        "map_label": map_label,
    }
