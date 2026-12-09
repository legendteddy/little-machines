"""Fail closed on known fixture comparison defects in the laboratory."""
import json
import sys


def gate(report):
    problems = []
    for name in ('reference_audit', 'output_audit'):
        if any(report[name].values()):
            problems.append(name)
    for left, right in (
        ('reference_units', 'output_units'),
        ('reference_types', 'output_types'),
        ('reference_layers', 'output_layers'),
    ):
        if report[left] != report[right]:
            problems.append(left)
    for name in (
        'geometry_mismatches', 'missing_or_changed_type_by_handle',
        'matched_handle_layer_mismatches', 'unchecked_geometry_by_type',
        'layer_semantic_mismatches', 'paper_space_mismatches', 'block_definition_mismatches',
    ):
        if report[name]:
            problems.append(name)
    return problems


if __name__ == '__main__':
    problems = gate(json.load(sys.stdin))
    status = 'blocked' if problems else 'limited_checks_match'
    print(json.dumps({'status': status, 'reasons': problems}))
    sys.exit(2 if problems else 0)
