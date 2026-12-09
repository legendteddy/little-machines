"""Compare independent companion DXFs as a bounded, fail-closed laboratory gate."""
from collections import Counter
import json
import math
import sys

import ezdxf

FIELDS = {
    'LINE': ('start', 'end', 'extrusion', 'thickness'),
    'CIRCLE': ('center', 'radius', 'extrusion', 'thickness'),
    'ARC': ('center', 'radius', 'start_angle', 'end_angle', 'extrusion', 'thickness'),
    'LWPOLYLINE': ('elevation', 'extrusion', 'const_width', 'thickness'),
    'SPLINE': ('degree', 'flags', 'start_tangent', 'end_tangent', 'knot_tolerance',
               'control_point_tolerance', 'fit_tolerance'),
    'INSERT': ('name', 'insert', 'rotation', 'xscale', 'yscale', 'zscale', 'extrusion',
               'row_count', 'column_count', 'row_spacing', 'column_spacing'),
    'ELLIPSE': ('center', 'major_axis', 'ratio', 'start_param', 'end_param', 'extrusion'),
    'POINT': ('location', 'extrusion', 'thickness'),
}


def normalize(value):
    if isinstance(value, (str, int, float)) or value is None:
        return value
    try:
        return [normalize(item) for item in value]
    except TypeError:
        return str(value)


def same(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def geometry(entity):
    entity_type = entity.dxftype()
    result = {field: normalize(entity.dxf.get_default(field)) for field in FIELDS[entity_type]}
    if entity_type == 'LWPOLYLINE':
        result.update(closed=entity.closed, points=normalize(entity.get_points('xyseb')))
    if entity_type == 'SPLINE':
        result.update(control=normalize(entity.control_points), fit=normalize(entity.fit_points),
                      knots=normalize(entity.knots), weights=normalize(entity.weights))
    return result


def compare_space(reference, output):
    source_types = Counter(entity.dxftype() for entity in reference)
    output_types = Counter(entity.dxftype() for entity in output)
    outputs_by_handle = {entity.dxf.handle: entity for entity in output}
    checked, unchecked, mismatches, missing = Counter(), Counter(), Counter(), Counter()
    layer_mismatches = 0
    for entity in reference:
        entity_type = entity.dxftype()
        other = outputs_by_handle.get(entity.dxf.handle)
        if other is None or other.dxftype() != entity_type:
            missing[entity_type] += 1
            continue
        if entity.dxf.layer != other.dxf.layer:
            layer_mismatches += 1
        if entity_type not in FIELDS or (entity_type == 'INSERT' and (entity.attribs or other.attribs)):
            unchecked[entity_type] += 1
            continue
        checked[entity_type] += 1
        left, right = geometry(entity), geometry(other)
        if not all(same(left[field], right[field]) for field in left):
            mismatches[entity_type] += 1
    return {
        'reference_types': dict(source_types),
        'output_types': dict(output_types),
        'checked_geometry_by_type': dict(checked),
        'unchecked_geometry_by_type': dict(unchecked),
        'geometry_mismatches': dict(mismatches),
        'missing_or_changed_type_by_handle': dict(missing),
        'matched_handle_layer_mismatches': layer_mismatches,
    }


def space_has_differences(result):
    return (result['reference_types'] != result['output_types'] or
            any(result[field] for field in (
                'unchecked_geometry_by_type', 'geometry_mismatches',
                'missing_or_changed_type_by_handle', 'matched_handle_layer_mismatches',
            )))


def compare_named_spaces(reference, output):
    mismatches = {}
    for name in sorted(reference.keys() | output.keys()):
        if name not in reference or name not in output:
            mismatches[name] = {'presence_changed': True}
            continue
        result = compare_space(list(reference[name]), list(output[name]))
        if space_has_differences(result):
            mismatches[name] = result
    return mismatches


def compare_blocks(reference, output):
    def definitions(doc):
        return {block.name: block for block in doc.blocks if not block.is_any_layout}

    sources, targets = definitions(reference), definitions(output)
    mismatches = compare_named_spaces(sources, targets)
    for name in sorted(sources.keys() & targets.keys()):
        left, right = sources[name].block.dxf, targets[name].block.dxf
        if left.flags & 12 or right.flags & 12:
            mismatches.setdefault(name, {})['external_reference_unchecked'] = True
        if left.flags != right.flags or not same(normalize(left.base_point), normalize(right.base_point)):
            mismatches.setdefault(name, {})['block_header_changed'] = True
    return mismatches


def compare_documents(reference, output):
    def papers(doc):
        return {layout.name: layout for layout in doc.layouts if layout.name != 'Model'}

    def layers(doc):
        return {layer.dxf.name: tuple(layer.dxf.get_default(field) for field in (
                'flags', 'color', 'true_color', 'linetype', 'lineweight', 'plot',
                )) for layer in doc.layers}

    ref_layers, out_layers = layers(reference), layers(output)
    return {
        **compare_space(list(reference.modelspace()), list(output.modelspace())),
        'reference_units': reference.units,
        'output_units': output.units,
        'reference_layers': sorted(ref_layers),
        'output_layers': sorted(out_layers),
        'layer_semantic_mismatches': [name for name in sorted(ref_layers.keys() & out_layers.keys())
                                      if ref_layers[name] != out_layers[name]],
        'paper_space_mismatches': compare_named_spaces(papers(reference), papers(output)),
        'block_definition_mismatches': compare_blocks(reference, output),
    }


def read(path):
    doc = ezdxf.readfile(path)
    audit = doc.audit()
    return doc, {'errors': len(audit.errors), 'fixes': len(audit.fixes)}


def main(reference_path, output_path):
    from release_gate import gate

    reference, reference_audit = read(reference_path)
    output, output_audit = read(output_path)
    report = {
        'fixture': reference_path,
        'reference_audit': reference_audit,
        'output_audit': output_audit,
        **compare_documents(reference, output),
    }
    report['status'] = 'differences_require_review' if gate(report) else 'limited_checks_match'
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main(*sys.argv[1:])
