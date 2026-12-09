import io
import unittest
from copy import deepcopy

import ezdxf

from compare_paired import compare_documents
from release_gate import gate


class GateTests(unittest.TestCase):
    def setUp(self):
        self.report = {
            'reference_audit': {'errors': 0, 'fixes': 0},
            'output_audit': {'errors': 0, 'fixes': 0},
            'reference_units': 4, 'output_units': 4,
            'reference_types': {'LINE': 1}, 'output_types': {'LINE': 1},
            'reference_layers': ['0'], 'output_layers': ['0'],
            'geometry_mismatches': {}, 'missing_or_changed_type_by_handle': {},
            'matched_handle_layer_mismatches': 0, 'unchecked_geometry_by_type': {},
            'layer_semantic_mismatches': [], 'paper_space_mismatches': {},
            'block_definition_mismatches': {},
        }

    def test_matching_limited_checks(self):
        self.assertEqual(gate(self.report), [])

    def test_each_defect_blocks(self):
        for field, value in [
            ('output_audit', {'errors': 0, 'fixes': 1}), ('output_units', 1),
            ('output_types', {}), ('output_layers', []), ('geometry_mismatches', {'SPLINE': 1}),
            ('missing_or_changed_type_by_handle', {'LIGHT': 1}), ('matched_handle_layer_mismatches', 1),
            ('unchecked_geometry_by_type', {'TEXT': 1}), ('layer_semantic_mismatches', ['0']),
            ('paper_space_mismatches', {'Layout1': {'presence_changed': True}}),
            ('block_definition_mismatches', {'Profile': {'block_header_changed': True}}),
        ]:
            with self.subTest(field=field):
                report = deepcopy(self.report)
                report[field] = value
                self.assertTrue(gate(report))

    def test_missing_evidence_fails_closed(self):
        del self.report['output_audit']
        with self.assertRaises(KeyError):
            gate(self.report)


class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.reference = ezdxf.new('R2000')
        self.reference.units = 4
        block = self.reference.blocks.new('Profile', base_point=(1, 2))
        block.add_ellipse((2, 3), major_axis=(5, 1), ratio=0.5)
        self.reference.modelspace().add_blockref('Profile', (15, 20), dxfattribs={'rotation': 90, 'xscale': 2})
        self.reference.modelspace().add_spline([(0, 0), (1, 2), (2, 0)])
        self.reference.layout().add_circle((4, 8), 3)
        self.output = self.copy_reference()

    def copy_reference(self):
        buffer = io.StringIO()
        self.reference.write(buffer)
        return ezdxf.read(io.StringIO(buffer.getvalue()))

    def check(self, *expected):
        report = {
            **compare_documents(self.reference, self.output),
            'reference_audit': {'errors': 0, 'fixes': 0},
            'output_audit': {'errors': 0, 'fixes': 0},
        }
        self.assertCountEqual(gate(report), expected)

    def test_identical_companions(self):
        self.check()

    def test_block_payload_base_point_and_insert_transform(self):
        block = self.output.blocks.get('Profile')
        block.block.dxf.base_point = (0, 0, 0)
        block.query('ELLIPSE')[0].dxf.ratio = 0.75
        self.output.modelspace().query('INSERT')[0].dxf.rotation = 45
        self.check('geometry_mismatches', 'block_definition_mismatches')

    def test_paper_space_and_layer_changes(self):
        self.output.layout().query('CIRCLE')[0].dxf.radius = 5
        self.output.layers.get('0').off()
        self.check('paper_space_mismatches', 'layer_semantic_mismatches')

    def test_equal_unchecked_type_blocks(self):
        # Match both handles and type strings, which previously looked like a pass.
        self.reference.modelspace().add_text('Label')
        self.output = self.copy_reference()
        self.check('unchecked_geometry_by_type')


if __name__ == '__main__':
    unittest.main()
