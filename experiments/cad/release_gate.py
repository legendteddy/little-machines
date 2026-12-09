"""Validate versioned independent companion evidence; never grant production release."""
import json
import sys

SCHEMA_VERSION = 2
PROFILE = "cad-q01-ordered-dxf-v1"
# Diagnostic only, not a manufacturing tolerance. No magnitude-relative allowance.
ABS_MM = 1e-6
UNIT_MM = {1: 25.4, 4: 1.0}
COMMON = ("layer", "linetype", "color", "lineweight", "ltscale", "invisible",
          "true_color", "color_name", "transparency", "paperspace", "shadow_mode",
          "plotstyle_enum")
FIELDS = {
    "LINE": ("start", "end", "extrusion", "thickness"),
    "CIRCLE": ("center", "radius", "extrusion", "thickness"),
    "ARC": ("center", "radius", "start_angle", "end_angle", "extrusion", "thickness"),
    "LWPOLYLINE": ("elevation", "extrusion", "const_width", "thickness", "flags"),
    "SPLINE": ("degree", "flags", "start_tangent", "end_tangent", "extrusion",
               "knot_tolerance", "control_point_tolerance", "fit_tolerance"),
    "INSERT": ("name", "insert", "elevation", "rotation", "xscale", "yscale", "zscale",
               "extrusion", "row_count", "column_count", "row_spacing", "column_spacing",
               "attribs_follow"),
    "ELLIPSE": ("center", "major_axis", "ratio", "start_param", "end_param", "extrusion"),
    "POINT": ("location", "extrusion", "thickness", "angle"),
}
REQUIRED_FIELDS = {
    "LINE": ("start", "end"),
    "CIRCLE": ("center", "radius"),
    "ARC": ("center", "radius", "start_angle", "end_angle"),
    "LWPOLYLINE": ("flags",),
    "SPLINE": ("degree", "flags"),
    "INSERT": ("name", "insert"),
    "ELLIPSE": ("center", "major_axis", "ratio", "start_param", "end_param"),
    "POINT": ("location",),
}
LENGTH_FIELDS = ("start", "end", "center", "radius", "thickness", "elevation", "const_width",
                 "location", "insert", "row_spacing", "column_spacing", "major_axis")
METADATA_CHECKS = ("header", "layers", "linetypes", "named_tables", "default_objects",
                   "layout_metadata", "block_headers", "ownership", "insert_references")
LIMITATIONS = (
    "DXF parsed representation only; not an independent DWG source oracle",
    "Ordered correspondence only; reordered or differently parameterized equivalents may be rejected",
    "Spline representation only; no reconstructed curve or sampled world-space equivalence",
    "No full object graph, raw tag completeness, rendering, CAD application or CNC qualification",
)
COUNTERS = ("reference_types", "output_types", "checked_geometry_by_type",
            "unchecked_geometry_by_type", "geometry_mismatches", "missing_or_changed_type_by_handle")
SPACE_FIELDS = COUNTERS + ("matched_handle_layer_mismatches", "handle_renumbered",
                          "property_mismatches", "unchecked_properties")
LEGACY_SPACE = COUNTERS + ("matched_handle_layer_mismatches",)
DEFECTS = ("unchecked_geometry_by_type", "geometry_mismatches", "missing_or_changed_type_by_handle",
           "matched_handle_layer_mismatches", "property_mismatches", "unchecked_properties")


def natural(value):
    return type(value) is int and value >= 0


def string_list(value):
    return type(value) is list and all(type(x) is str and x for x in value)


def counter(value):
    return (type(value) is dict and all(type(k) is str and k and natural(v) and v > 0
                                        for k, v in value.items()))


def space_valid(s):
    if type(s) is not dict or set(s) != set(SPACE_FIELDS):
        return False
    if not all(counter(s[k]) for k in COUNTERS):
        return False
    if not all(natural(s[k]) for k in ("matched_handle_layer_mismatches", "handle_renumbered")):
        return False
    if not all(string_list(s[k]) for k in ("property_mismatches", "unchecked_properties")):
        return False
    checked, unchecked, missing = (s[k] for k in (
        "checked_geometry_by_type", "unchecked_geometry_by_type", "missing_or_changed_type_by_handle"))
    if not set(checked) <= set(FIELDS):
        return False
    reference, output, mismatches = (s[k] for k in (
        "reference_types", "output_types", "geometry_mismatches"))
    kinds = set(checked) | set(unchecked) | set(missing) | set(mismatches) | set(reference)
    if any(checked.get(k, 0) + unchecked.get(k, 0) + missing.get(k, 0) != reference.get(k, 0)
           or mismatches.get(k, 0) > checked.get(k, 0)
           or checked.get(k, 0) + unchecked.get(k, 0) > output.get(k, 0) for k in kinds):
        return False
    for field, counts in (("property_mismatches", mismatches), ("unchecked_properties", unchecked)):
        records = s[field]
        seen = {}
        if len(records) != len(set(records)):
            return False
        for record in records:
            pieces = record.split(":", 2)
            if len(pieces) != 3 or not pieces[0].isascii() or not pieces[0].isdigit() or not pieces[2]:
                return False
            try:
                index = int(pieces[0])
            except ValueError:
                return False
            kind = pieces[1]
            if index >= sum(reference.values()) or kind not in counts or (index in seen and seen[index] != kind):
                return False
            seen[index] = kind
        if any(sum(v == k for v in seen.values()) != n for k, n in counts.items()):
            return False
    pairs = sum(checked.values()) + sum(unchecked.values())
    return (s["handle_renumbered"] <= pairs and s["matched_handle_layer_mismatches"] <= pairs
            and bool(mismatches) == bool(s["property_mismatches"])
            and bool(unchecked) == bool(s["unchecked_properties"]))


def space_has_differences(s):
    return s["reference_types"] != s["output_types"] or any(s[k] for k in DEFECTS)


def gate(report):
    """Return nonempty reasons for malformed, missing, inconsistent or failing evidence."""
    if type(report) is not dict:
        return ["schema:report"]
    problems = []
    required_top = set(LEGACY_SPACE) | {
        "schema_version", "coverage_profile", "reference_audit", "output_audit",
        "reference_units", "output_units", "reference_layers", "output_layers",
        "layer_semantic_mismatches", "paper_space_mismatches", "block_definition_mismatches",
        "coverage",
    }
    if not required_top <= report.keys() or not report.keys() <= required_top | {"fixture", "status"}:
        problems.append("schema:report_fields")
    if "fixture" in report and (type(report["fixture"]) is not str or not report["fixture"]):
        problems.append("schema:fixture")
    if "status" in report and report["status"] not in ("limited_checks_match", "differences_require_review"):
        problems.append("schema:status")
    for name in ("reference_audit", "output_audit"):
        audit = report.get(name)
        if (type(audit) is not dict or set(audit) != {"errors", "fixes"}
                or not all(natural(v) for v in audit.values())):
            problems.append("schema:" + name)
        elif any(audit.values()):
            problems.append(name)
    if type(report.get("schema_version")) is not int or report["schema_version"] != SCHEMA_VERSION:
        problems.append("schema:version")
    if report.get("coverage_profile") != PROFILE:
        problems.append("schema:coverage_profile")
    for name in ("reference_units", "output_units"):
        unit = report.get(name)
        if type(unit) is not int or unit not in UNIT_MM:
            problems.append("unknown_or_unsupported:" + name)
    for left, right in (("reference_units", "output_units"), ("reference_types", "output_types"),
                        ("reference_layers", "output_layers")):
        if report.get(left) != report.get(right):
            problems.append(left)
    for name in ("reference_layers", "output_layers", "layer_semantic_mismatches"):
        values = report.get(name)
        if not string_list(values) or len(set(values)) != len(values):
            problems.append("schema:" + name)
    for name in ("paper_space_mismatches", "block_definition_mismatches"):
        if type(report.get(name)) is not dict:
            problems.append("schema:" + name)
    for name in ("geometry_mismatches", "missing_or_changed_type_by_handle",
                 "matched_handle_layer_mismatches", "unchecked_geometry_by_type",
                 "layer_semantic_mismatches", "paper_space_mismatches", "block_definition_mismatches"):
        if report.get(name):
            problems.append(name)
    coverage = report.get("coverage")
    required = {"spaces", "reference_spaces", "output_spaces", "metadata_checks",
                "metadata_mismatches", "unchecked_material", "limitations", "absolute_mm"}
    if type(coverage) is not dict or set(coverage) != required:
        return problems + ["schema:coverage"]
    if coverage["metadata_checks"] != list(METADATA_CHECKS) or coverage["limitations"] != list(LIMITATIONS):
        problems.append("schema:coverage_profile_details")
    if type(coverage["absolute_mm"]) is not float or coverage["absolute_mm"] != ABS_MM:
        problems.append("schema:tolerance")
    for name in ("metadata_mismatches", "unchecked_material"):
        if not string_list(coverage[name]):
            problems.append("schema:" + name)
        elif coverage[name]:
            problems.append(name)
    inventories = [coverage[k] for k in ("reference_spaces", "output_spaces")]
    if not all(string_list(v) and len(set(v)) == len(v) and "model:Model" in v for v in inventories):
        return problems + ["schema:space_inventory"]
    spaces = coverage["spaces"]
    if (type(spaces) is not dict or set(spaces) != set(inventories[0]) | set(inventories[1])
            or not all(type(k) is str and (k == "model:Model" or k.startswith(("paper:", "block:"))) and space_valid(s)
                       for k, s in spaces.items())):
        return problems + ["schema:spaces"]
    if inventories[0] != inventories[1]:
        problems.append("space_inventory_changed")
    for k, s in spaces.items():
        if k not in inventories[0] and s["reference_types"] or k not in inventories[1] and s["output_types"]:
            problems.append("schema:space_presence")
        if space_has_differences(s):
            if k.startswith("paper:") and not report.get("paper_space_mismatches"):
                problems.append("schema:paper_space_mismatches")
            if k.startswith("block:") and not report.get("block_definition_mismatches"):
                problems.append("schema:block_definition_mismatches")
            if k != "model:Model":
                problems.append("space_difference:" + k)
    if not any(s["reference_types"] for s in spaces.values()):
        problems.append("no_entity_evidence")
    model = spaces["model:Model"]
    for k in LEGACY_SPACE:
        # Equality alone equates bool/int, so validate root types too.
        value = report.get(k)
        if (not (counter(value) if k in COUNTERS else natural(value)) or value != model[k]):
            problems.append("schema:root_space:" + k)
    if report.get("status") == "differences_require_review" and not problems:
        problems.append("schema:status_conflict")
    return list(dict.fromkeys(problems))


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def main():
    try:
        report = json.load(sys.stdin, object_pairs_hook=_unique_object,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
        problems = gate(report)
    except (ValueError, TypeError, RecursionError):
        problems = ["schema:invalid_json"]
    print(json.dumps({"status": "blocked" if problems else "limited_checks_match", "reasons": problems}))
    return 2 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
