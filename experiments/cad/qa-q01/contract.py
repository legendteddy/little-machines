"""Generate the machine-readable CAD-Q01 profile and structural evidence schema."""
import json
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from release_gate import (ABS_MM, COMMON, COUNTERS, FIELDS, LEGACY_SPACE, LENGTH_FIELDS,
                          LIMITATIONS, METADATA_CHECKS, PROFILE, REQUIRED_FIELDS,
                          SCHEMA_VERSION, SPACE_FIELDS, UNIT_MM)


def profile():
    return {
        "report_schema_version": SCHEMA_VERSION,
        "coverage_profile": PROFILE,
        "classification": "limited_lab_diagnostic_only",
        "promotion_qualified": False,
        "common_fields": list(COMMON),
        "entity_fields": {k: list(v) for k, v in FIELDS.items()},
        "required_fields": {k: ["layer", *v] for k, v in REQUIRED_FIELDS.items()},
        "additional_entity_payloads": {
            "LWPOLYLINE": "ordered xyseb vertices, flags; exact vertices if any nonzero bulge",
            "SPLINE": "exact control and fit points, knots, weights and fields; basic payload checks",
            "INSERT": "named block, transform, array and extrusion; attached attributes unsupported",
        },
        "matching": "same named space, same stored entity position and type, then fields; handles diagnostic only",
        "physical_length_fields": list(LENGTH_FIELDS),
        "unit_mm_per_drawing_unit": {str(k): v for k, v in UNIT_MM.items()},
        "absolute_mm_per_component": ABS_MM,
        "relative_tolerance": 0,
        "exceptions": ["exact local block content and block header",
                       "exact bulged polyline vertices and spline representation",
                       "exact angles, directions, scale factors, flags and metadata",
                       "unknown/unsupported units or differing unit codes block"],
        "metadata_checks": list(METADATA_CHECKS),
        "unchecked_material_policy": "block unsupported entities/properties, missing required parsed property, unknown flags, extension data, unresolved owner/reference, custom object/table scope, cyclic/deep block graph, nonfinite values",
        "limitations": list(LIMITATIONS),
        "legacy_aliases": {
            "missing_or_changed_type_by_handle": "unmatched source positions or type changes",
            "matched_handle_layer_mismatches": "layer changes in ordered matched pairs",
            "geometry_mismatches": "supported entity geometry OR common-property changes",
        },
        "cli": {"comparator": "two DXF paths; JSON stdout; exit 0 diagnostic report, 2 comparison/argument failure",
                "gate": "JSON stdin; JSON stdout; exit 0 limited_checks_match, 2 blocked"},
    }


def schema():
    natural = {"type": "integer", "minimum": 0}
    string = {"type": "string", "minLength": 1}
    strings = {"type": "array", "items": string}
    unique_strings = {**strings, "uniqueItems": True}
    count = {"type": "object", "propertyNames": string,
             "additionalProperties": {"type": "integer", "minimum": 1}}
    audit = {"type": "object", "required": ["errors", "fixes"],
             "additionalProperties": False, "properties": {"errors": natural, "fixes": natural}}
    def strict(properties):
        return {"type": "object", "required": sorted(properties),
                "additionalProperties": False, "properties": properties}
    space_props = {k: count for k in COUNTERS}
    space_props.update({"matched_handle_layer_mismatches": natural, "handle_renumbered": natural,
                        "property_mismatches": unique_strings, "unchecked_properties": unique_strings})
    assert set(space_props) == set(SPACE_FIELDS)
    coverage = strict({
        "spaces": {"type": "object", "required": ["model:Model"],
                   "propertyNames": {"pattern": "^(model:Model|paper:.+|block:.+)$"},
                   "additionalProperties": strict(space_props)},
        "reference_spaces": unique_strings, "output_spaces": unique_strings,
        "metadata_checks": {"const": list(METADATA_CHECKS)},
        "metadata_mismatches": strings, "unchecked_material": strings,
        "limitations": {"const": list(LIMITATIONS)}, "absolute_mm": {"const": ABS_MM},
    })
    props = {k: space_props[k] for k in LEGACY_SPACE}
    props.update({
        "schema_version": {"const": SCHEMA_VERSION},
        "coverage_profile": {"const": PROFILE},
        "reference_audit": audit, "output_audit": audit,
        "reference_units": {"type": ["integer", "null"]},
        "output_units": {"type": ["integer", "null"]},
        "reference_layers": unique_strings, "output_layers": unique_strings,
        "layer_semantic_mismatches": unique_strings,
        "paper_space_mismatches": {"type": "object"},
        "block_definition_mismatches": {"type": "object"},
        "coverage": coverage,
    })
    result = strict(props)
    result["properties"] = {**props, "fixture": string,
                            "status": {"enum": ["limited_checks_match", "differences_require_review"]}}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": "CAD-Q01 version 2 diagnostic comparison report",
            "description": "Structural only. release_gate.py enforces exact Python types, unit support, coverage/counter reconciliation and failure reasons. Error envelopes intentionally do not satisfy this schema.",
            **result}


if __name__ == "__main__":
    for name, obj in (("coverage-profile.json", profile()), ("evidence.schema.json", schema())):
        (HERE / name).write_text(json.dumps(obj, indent=2, sort_keys=True)+"\n", encoding="utf-8")
