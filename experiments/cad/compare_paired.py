"""Bounded independent DXF companion comparison. Not a full CAD fidelity oracle."""
from collections import Counter
import json
import math
import numbers
import sys

import ezdxf
from ezdxf.lldxf.tagwriter import TagCollector
from ezdxf.sections.headervars import HEADER_VAR_MAP

from release_gate import (ABS_MM, COMMON, FIELDS, LENGTH_FIELDS, LIMITATIONS,
                          METADATA_CHECKS, PROFILE, REQUIRED_FIELDS, SCHEMA_VERSION, UNIT_MM,
                          LEGACY_SPACE, gate, space_has_differences)

# Identity and writer-maintained bookkeeping, not drawing content.
VOLATILE_HEADER = {"$HANDSEED", "$TDCREATE", "$TDUCREATE", "$TDUPDATE", "$TDUUPDATE",
                   "$TDINDWG", "$TDUSRTIMER", "$FINGERPRINTGUID", "$VERSIONGUID",
                   "$LASTSAVEDBY"}
# Restrict extra object graphs to the standard infrastructure. Named layouts are
# separately enumerated. Unknown dictionaries, custom objects and extensions fail.
ROOT_KEYS = {"ACAD_COLOR", "ACAD_GROUP", "ACAD_LAYOUT", "ACAD_MATERIAL",
             "ACAD_MLEADERSTYLE", "ACAD_MLINESTYLE", "ACAD_PLOTSETTINGS",
             "ACAD_PLOTSTYLENAME", "ACAD_SCALELIST", "ACAD_TABLESTYLE",
             "ACAD_VISUALSTYLE", "EZDXF_META"}
DEFAULT_CHILDREN = {
    "ACAD_MATERIAL": {"ByBlock": "MATERIAL", "ByLayer": "MATERIAL", "Global": "MATERIAL"},
    "ACAD_MLEADERSTYLE": {"Standard": "MLEADERSTYLE"},
    "ACAD_MLINESTYLE": {"Standard": "MLINESTYLE"},
    "ACAD_PLOTSTYLENAME": {"Normal": "ACDBPLACEHOLDER"},
    "EZDXF_META": {"CREATED_BY_EZDXF": "DICTIONARYVAR", "WRITTEN_BY_EZDXF": "DICTIONARYVAR"},
}
TABLES = ("layers", "linetypes", "styles", "dimstyles", "appids", "views", "viewports", "ucs")
DEFAULT_TABLE_NAMES = {
    "styles": {"Standard"}, "dimstyles": {"Standard"}, "appids": {"ACAD", "EZDXF", "HATCHBACKGROUNDCOLOR"},
    "views": set(), "viewports": {"*Active"}, "ucs": set(),
}


def normalize(value):
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        return float(value)
    if isinstance(value, dict):
        return {k: normalize(v) for k, v in value.items()}
    return [normalize(item) for item in value]


def same(a, b, unit_mm=None):
    """Exact non-length quantities; absolute physical length comparison if requested."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if not (math.isfinite(a) and math.isfinite(b)):
            return False
        return a == b if unit_mm is None else abs(a - b) <= ABS_MM / unit_mm
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, unit_mm) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], unit_mm) for k in a)
    return type(a) is type(b) and a == b


def field_values(entity, names):
    return {name: normalize(entity.dxf.get_default(name)) for name in names
            if entity.dxf.is_supported(name)}


def extras(entity):
    return [name for name in ("xdata", "appdata", "extension_dict", "reactors")
            if getattr(entity, name, None)]


def unsupported(entity):
    kind = entity.dxftype()
    if kind not in FIELDS:
        return ["entity_type"]
    allowed = set(COMMON) | set(FIELDS[kind]) | {"handle", "owner"}
    problems = sorted(set(entity.dxf.all_existing_dxf_attribs()) - allowed) + extras(entity)
    problems.extend("missing_required." + field for field in ("layer",) + REQUIRED_FIELDS[kind]
                    if not entity.dxf.hasattr(field))
    if kind == "INSERT" and (entity.attribs or entity.dxf.get_default("attribs_follow")):
        problems.append("attached_attributes")
    g = geometry(entity)
    if not same(g, g) or not same(field_values(entity, COMMON), field_values(entity, COMMON)):
        problems.append("nonfinite_property")
    if kind in ("ARC", "CIRCLE") and g["radius"] <= 0:
        problems.append("invalid_radius")
    if kind == "ELLIPSE" and (not 0 < g["ratio"] <= 1 or not any(g["major_axis"])):
        problems.append("invalid_ellipse")
    if kind == "LWPOLYLINE":
        if len(g["points"]) < 2 or g["const_width"] < 0 or any(p[2] < 0 or p[3] < 0 for p in g["points"]):
            problems.append("invalid_polyline_payload")
        if g["flags"] & ~129:
            problems.append("unknown_polyline_flags")
    if kind == "SPLINE":
        control, fit, knots, weights = (g[k] for k in ("control", "fit", "knots", "weights"))
        degree = g["degree"]
        if (degree < 1 or (not control and (len(fit) < 2 or knots or weights))
                or (control and (len(control) <= degree or len(knots) != len(control) + degree + 1
                    or any(a > b for a, b in zip(knots, knots[1:]))
                    or (weights and (len(weights) != len(control) or any(w <= 0 for w in weights)))))):
            problems.append("invalid_or_unsupported_spline_payload")
        if g["flags"] & ~31:
            problems.append("unknown_spline_flags")
    return problems


def geometry(entity):
    kind = entity.dxftype()
    result = field_values(entity, FIELDS[kind])
    if kind == "LWPOLYLINE":
        # Keep closing segment, width and signed bulge in the stored order.
        result["points"] = normalize(entity.get_points("xyseb"))
    if kind == "SPLINE":
        result.update(control=normalize(entity.control_points), fit=normalize(entity.fit_points),
                      knots=normalize(entity.knots), weights=normalize(entity.weights))
    return result


def differences(a, b, unit_mm):
    left, right = geometry(a), geometry(b)
    changes = []
    for name in sorted(left.keys() | right.keys()):
        if name not in left or name not in right:
            changes.append(name)
        elif name == "points":
            p, q = left[name], right[name]
            # Exact vertices for bulged curves avoid error amplification at high bulge.
            point_unit = None if any(x[4] for x in p + q) else unit_mm
            if len(p) != len(q) or any(not same(x[:4], y[:4], point_unit) or not same(x[4], y[4])
                                      for x, y in zip(p, q)):
                changes.append(name)
        else:
            length = name in LENGTH_FIELDS  # spline control/fit representation is exact
            if not same(left[name], right[name], unit_mm if length else None):
                changes.append(name)
    common_a, common_b = field_values(a, COMMON), field_values(b, COMMON)
    changes.extend("common." + name for name in sorted(common_a.keys() | common_b.keys())
                   if name not in common_a or name not in common_b
                   or not same(common_a[name], common_b[name]))
    return changes


def compare_space(reference, output, unit_mm=None):
    # Compare storage/draw order conservatively rather than treating handles as identity.
    # Reordering is not established equivalent; this avoids ambiguous/fuzzy matches.
    reference, output = list(reference), list(output)
    source_types = Counter(e.dxftype() for e in reference)
    output_types = Counter(e.dxftype() for e in output)
    checked, unchecked, mismatches, missing = Counter(), Counter(), Counter(), Counter()
    properties, unknown = [], []
    layer_mismatches = renumbered = 0
    for index, entity in enumerate(reference):
        kind = entity.dxftype()
        if index >= len(output) or output[index].dxftype() != kind:
            missing[kind] += 1
            continue
        other = output[index]
        renumbered += entity.dxf.handle != other.dxf.handle
        layer_mismatches += entity.dxf.layer != other.dxf.layer
        unhandled = sorted(set(unsupported(entity)) | set(unsupported(other)))
        if unhandled:
            unchecked[kind] += 1
            unknown.extend(f"{index}:{kind}:{field}" for field in unhandled)
            continue
        checked[kind] += 1
        changed = differences(entity, other, unit_mm)
        if changed:
            mismatches[kind] += 1
            properties.extend(f"{index}:{kind}:{field}" for field in changed)
    return {
        "reference_types": dict(source_types), "output_types": dict(output_types),
        "checked_geometry_by_type": dict(checked), "unchecked_geometry_by_type": dict(unchecked),
        "geometry_mismatches": dict(mismatches), "missing_or_changed_type_by_handle": dict(missing),
        "matched_handle_layer_mismatches": layer_mismatches, "handle_renumbered": renumbered,
        "property_mismatches": properties, "unchecked_properties": unknown,
    }


def spaces(doc):
    result = {"model:Model": doc.modelspace()}
    result.update(("paper:" + layout.name, layout) for layout in doc.layouts if layout.name != "Model")
    result.update(("block:" + block.name, block) for block in doc.blocks if not block.is_any_layout)
    return result


def reference_code(code):
    return 320 <= code <= 369 or 390 <= code <= 399 or code in (480, 481, 1005)


def tag_signature(entity, labels, issues, label):
    """Compare exposed serialized metadata with semantic reference labels, not raw handles."""
    unknown = set(extras(entity))
    if "reactors" in unknown and list(entity.reactors) == [entity.dxf.owner]:
        unknown.remove("reactors")  # standard dictionary owner backlink, also compared in tags
    if unknown:
        issues.append(label + ":extension_data")
    tags = []
    for tag in TagCollector.dxftags(entity, dxfversion=entity.doc.dxfversion):
        code, value = tag.code, normalize(tag.value)
        if code in (5, 105):
            continue
        if reference_code(code):
            if value == "0":
                value = "null"
            elif value in labels:
                value = labels[value]
            else:
                issues.append(label + ":unresolved_reference:" + str(code))
                value = "unresolved"
        tags.append([code, value])
    return tags


def metadata(doc, named):
    issues, labels, objects = [], {"0": "null"}, {}
    tables, layouts, blocks = {}, {}, {}
    def label(entity, name):
        handle = entity.dxf.handle
        if not handle or doc.entitydb.get(handle) is not entity or (handle in labels and labels[handle] != name):
            issues.append(name + ":missing_or_duplicate_handle")
        else:
            labels[handle] = name

    for table_name in TABLES + ("block_records",):
        table = getattr(doc, table_name)
        label(table.head, "table:" + table_name)
        seen_names = set()
        for entry in table:
            if entry.dxf.name.casefold() in seen_names:
                issues.append("table:" + table_name + ":duplicate_name")
            seen_names.add(entry.dxf.name.casefold())
            label(entry, "table:" + table_name + ":" + entry.dxf.name)
    for key, space in named.items():
        # Layouts and blocks share a record; check owner relationships within each file.
        record = space.block_record
        block = record.block
        endblk = record.endblk
        label(block, key + ":BLOCK")
        label(endblk, key + ":ENDBLK")
        for entity, name in ((block, "BLOCK"), (endblk, "ENDBLK")):
            if entity.dxf.owner != record.dxf.handle:
                issues.append(key + ":" + name + ":owner")
        if record.dxf.owner != doc.block_records.head.dxf.handle:
            issues.append(key + ":record_owner")
        for i, entity in enumerate(space):
            name = f"{key}:entity:{i}"
            label(entity, name)
            if entity.dxf.owner != record.dxf.handle:
                issues.append(name + ":owner")
            if entity.dxf.layer not in doc.layers:
                issues.append(name + ":missing_layer")
            if entity.dxf.get_default("linetype") not in doc.linetypes:
                issues.append(name + ":missing_linetype")
            if entity.dxf.get_default("paperspace") != int(key.startswith("paper:")):
                issues.append(name + ":paperspace")
        if key.startswith(("model:", "paper:")):
            layout = space.dxf_layout
            if (layout.dxf.block_record_handle != record.dxf.handle
                    or record.dxf.layout != layout.dxf.handle):
                issues.append(key + ":layout_record_link")
        elif record.dxf.get_default("layout") not in (None, "0"):
            issues.append(key + ":unexpected_layout_link")
        if block.dxf.name != record.dxf.name or (key.startswith("block:") and record.dxf.name != key.split(":", 1)[1]):
            issues.append(key + ":block_name_link")
        if block.dxf.flags & 12 or block.dxf.get_default("xref_path"):
            issues.append(key + ":external_reference")
        # Dynamic/anonymous/attribute flags have additional semantics not covered.
        if block.dxf.flags:
            issues.append(key + ":nonzero_block_flags")

    # Enumerate named object relationships. No arbitrary recursion into unknown dictionaries.
    root = doc.rootdict
    label(root, "objects:root")
    if root.dxf.owner != "0":
        issues.append("objects:root_owner")
    objects["root"] = root
    root_items = dict(root.items())
    for name, entry in root_items.items():
        path = "objects:" + name
        if name not in ROOT_KEYS or isinstance(entry, str) or entry.dxftype() not in ("DICTIONARY", "ACDBDICTIONARYWDFLT"):
            issues.append(path + ":unsupported_root_entry")
            continue
        label(entry, path)
        objects[name] = entry
        if entry.dxf.owner != root.dxf.handle:
            issues.append(path + ":owner")
        allowed = DEFAULT_CHILDREN.get(name, {})
        if name == "ACAD_LAYOUT":
            allowed = {space.name: "LAYOUT" for key, space in named.items()
                       if key.startswith(("model:", "paper:"))}
        for child, obj in entry.items():
            child_path = path + ":" + child
            if child not in allowed or isinstance(obj, str) or obj.dxftype() != allowed[child]:
                issues.append(child_path + ":unsupported_object")
                continue
            label(obj, child_path)
            objects[name + ":" + child] = obj
            if obj.dxf.owner != entry.dxf.handle:
                issues.append(child_path + ":owner")
        if name == "ACAD_PLOTSTYLENAME":
            # Default placeholder may be stored under the default link, not a named item.
            target = doc.entitydb.get(entry.dxf.get_default("default"))
            if target is None or target.dxftype() != "ACDBPLACEHOLDER" or target.dxf.owner != entry.dxf.handle:
                issues.append(path + ":default_plotstyle")
            elif target.dxf.handle not in labels:
                label(target, path + ":default")
                objects[name + ":default"] = target
    for key, space in named.items():
        if key.startswith(("model:", "paper:")) and objects.get("ACAD_LAYOUT:" + space.name) is not space.dxf_layout:
            issues.append(key + ":missing_layout_dictionary_link")
    for obj in doc.objects:
        if obj.dxf.handle not in labels:
            issues.append("objects:unmapped:" + obj.dxftype())
    for table_name in TABLES:
        table = getattr(doc, table_name)
        table_data = {}
        for entry in table:
            name = entry.dxf.name
            key = "table:" + table_name + ":" + name
            if table_name in DEFAULT_TABLE_NAMES and name not in DEFAULT_TABLE_NAMES[table_name]:
                issues.append(key + ":nondefault_record")
            if entry.dxf.owner != table.head.dxf.handle:
                issues.append(key + ":owner")
            if table_name == "linetypes" and any(t.code not in (72, 73, 40, 49, 74)
                                                or (t.code == 74 and t.value != 0)
                                                for t in entry.pattern_tags.tags):
                issues.append(key + ":complex_linetype")
            signature = tag_signature(entry, labels, issues, key)
            if table_name == "layers":
                layer_fields = ("flags", "color", "true_color", "linetype", "plot", "lineweight")
                values = field_values(entry, layer_fields)
                if entry.dxf.hasattr("unknown1"):
                    issues.append(key + ":unknown_layer_property")
                for ref in ("material_handle", "plotstyle_handle"):
                    if entry.dxf.hasattr(ref):
                        value = entry.dxf.get(ref)
                        if value not in labels:
                            issues.append(key + ":unresolved_" + ref)
                        values[ref] = labels.get(value, "unresolved")
                signature = [signature, values]
            table_data[name] = signature
        tables[table_name] = table_data

    object_data = {}
    for name, obj in objects.items():
        if name.startswith("EZDXF_META:"):
            # Ignore only known writer identity/timestamp entries, not other graph data.
            if extras(obj):
                issues.append("objects:" + name + ":extension_data")
            continue
        if obj.dxftype() == "LAYOUT":
            layouts[name] = tag_signature(obj, labels, issues, "objects:" + name)
        elif obj.dxftype() in ("DICTIONARY", "ACDBDICTIONARYWDFLT"):
            # Dictionary entry order is not geometry/draw order.
            if extras(obj):
                issues.append("objects:" + name + ":extension_data")
            attrs = field_values(obj, ("hard_owned", "cloning"))
            children = sorted(k for k in obj.keys() if k != "EZDXF_META")
            if name == "EZDXF_META":
                continue
            object_data[name] = [attrs, children]
        else:
            object_data[name] = tag_signature(obj, labels, issues, "objects:" + name)
    for key, space in named.items():
        record = space.block_record
        blocks[key] = [tag_signature(e, labels, issues, key) for e in (record, record.block, record.endblk)]
    # Compare exposed header values exactly, except explicit writer bookkeeping.
    header = {}
    for name in doc.header.varnames():
        if name in VOLATILE_HEADER:
            continue
        definition = HEADER_VAR_MAP.get(name)
        if definition is None:
            issues.append("header:" + name + ":unknown_variable")
            continue
        if not definition.mindxf <= doc.dxfversion <= definition.maxdxf:
            continue  # in-memory ezdxf template contains defaults for newer versions
        value = normalize(doc.header.get(name))
        variable = doc.header.hdrvars[name]
        if reference_code(variable.code):
            if value not in labels:
                issues.append("header:" + name + ":unresolved_reference")
            value = labels.get(value, "unresolved")
        header[name] = value
    # Validate each INSERT reference and reject cyclic block expansion.
    graph = {}
    for key, space in named.items():
        targets = []
        for entity in space.query("INSERT"):
            target = "block:" + entity.dxf.name
            if target not in named:
                issues.append(key + ":unresolved_insert:" + entity.dxf.name)
            else:
                targets.append(target)
        graph[key] = targets
    visited, visiting = set(), set()
    def visit(key, depth):
        if key in visiting or depth > 128:
            issues.append(key + ":cyclic_or_excessively_nested_insert")
            return
        if key in visited:
            return
        visiting.add(key)
        for target in graph[key]:
            visit(target, depth + 1)
        visiting.remove(key)
        visited.add(key)
    for key in graph:
        visit(key, 0)
    return {"header": header, "tables": tables, "objects": object_data,
            "layouts": layouts, "blocks": blocks}, sorted(set(issues))


def compare_documents(reference, output):
    sources, targets = spaces(reference), spaces(output)
    ref_units, out_units = reference.header.get("$INSUNITS"), output.header.get("$INSUNITS")
    unit_mm = UNIT_MM.get(ref_units) if ref_units == out_units else None
    results, paper, blocks = {}, {}, {}
    for key in sorted(sources.keys() | targets.keys()):
        # Exact local block coordinates avoid amplification by nested INSERT scale.
        result = compare_space(sources.get(key, []), targets.get(key, []),
                               None if key.startswith("block:") else unit_mm)
        results[key] = result
        if key == "model:Model":
            continue
        target = blocks if key.startswith("block:") else paper
        name = key.split(":", 1)[1]
        if key not in sources or key not in targets:
            target[name] = {"presence_changed": True}
        elif space_has_differences(result):
            target[name] = result.copy()
    left, left_issues = metadata(reference, sources)
    right, right_issues = metadata(output, targets)
    metadata_changes = []
    for key in ("header", "objects", "layouts"):
        for name in sorted(left[key].keys() | right[key].keys()):
            if name not in left[key] or name not in right[key] or not same(left[key][name], right[key][name]):
                metadata_changes.append(key + ":" + name)
    for table in TABLES:
        if table != "layers" and not same(left["tables"][table], right["tables"][table]):
            metadata_changes.append("table:" + table)
    for key in sorted(left["blocks"].keys() & right["blocks"].keys()):
        if not same(left["blocks"][key], right["blocks"][key]):
            if key.startswith("block:"):
                blocks.setdefault(key.split(":", 1)[1], {})["block_header_changed"] = True
            else:
                metadata_changes.append("block_header:" + key)
    ref_layers, out_layers = left["tables"]["layers"], right["tables"]["layers"]
    return {
        "schema_version": SCHEMA_VERSION, "coverage_profile": PROFILE,
        **{k: results["model:Model"][k] for k in LEGACY_SPACE},
        "reference_units": ref_units, "output_units": out_units,
        "reference_layers": sorted(ref_layers), "output_layers": sorted(out_layers),
        "layer_semantic_mismatches": [name for name in sorted(ref_layers.keys() & out_layers.keys())
                                      if not same(ref_layers[name], out_layers[name])],
        "paper_space_mismatches": paper, "block_definition_mismatches": blocks,
        "coverage": {
            "spaces": results, "reference_spaces": sorted(sources), "output_spaces": sorted(targets),
            "metadata_checks": list(METADATA_CHECKS), "metadata_mismatches": metadata_changes,
            "unchecked_material": ["reference:" + x for x in left_issues] +
                                  ["output:" + x for x in right_issues],
            "limitations": list(LIMITATIONS), "absolute_mm": ABS_MM,
        },
    }


def read(path):
    doc = ezdxf.readfile(path)
    audit = doc.audit()
    return doc, {"errors": len(audit.errors), "fixes": len(audit.fixes)}


def main(reference_path, output_path):
    try:
        reference, reference_audit = read(reference_path)
        output, output_audit = read(output_path)
        report = {"fixture": reference_path, "reference_audit": reference_audit,
                  "output_audit": output_audit, **compare_documents(reference, output)}
        report["status"] = "differences_require_review" if gate(report) else "limited_checks_match"
        print(json.dumps(report, sort_keys=True, allow_nan=False))
        return 0  # historical diagnostic CLI; pipe JSON to release_gate.py for blocking exit.
    except Exception as exc:
        # No incomplete comparison can be mistaken for a passing report.
        print(json.dumps({"status": "differences_require_review",
                          "comparison_error": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(json.dumps({"status": "differences_require_review", "comparison_error": "arguments"}))
        sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
