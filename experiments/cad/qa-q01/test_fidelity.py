"""CAD-Q01 independent synthetic regression cases; no external fixture redistribution."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import ezdxf

CAD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAD))
from compare_paired import compare_documents, read, same
from release_gate import gate


def clone(doc):
    buffer = io.StringIO()
    doc.write(buffer)
    return ezdxf.read(io.StringIO(buffer.getvalue()))


def line_doc(units=4, x=0, version="R2000"):
    doc = ezdxf.new(version)
    doc.units = units
    doc.modelspace().add_line((x, 0), (x + 10, 0))
    return clone(doc)


def evidence(a, b):
    result = compare_documents(a, b)
    # Audit after comparing, so invalid-owner test is not hidden by audit repairs.
    for name, doc in (("reference_audit", a), ("output_audit", b)):
        audit = doc.audit()
        result[name] = {"errors": len(audit.errors), "fixes": len(audit.fixes)}
    return result


class FidelityTests(unittest.TestCase):
    def check_change(self, doc, mutation, expected=None):
        out = clone(doc)
        mutation(out)
        report = evidence(doc, out)
        reasons = gate(report)
        self.assertTrue(reasons, report)
        if expected:
            self.assertIn(expected, reasons)
        return report

    def test_identical_all_supported_classes_and_versions(self):
        for version in ("R2000", "R2004", "R2018"):
            with self.subTest(version=version):
                doc = line_doc(version=version)
                m = doc.modelspace()
                m.add_circle((1, 3), 4)
                m.add_arc((3, 4), 2, 30, 120)
                m.add_lwpolyline([(0, 0, 1, 2, -.5), (4, 0, 2, 1, .2)], format="xyseb", close=True)
                m.add_ellipse((0, 0), major_axis=(3, 2), ratio=.5)
                m.add_point((1, 2, 3))
                m.add_rational_spline([(0, 0), (1, 2), (2, 2), (3, 0)], [1, 2, 2, 1])
                b = doc.blocks.new("P", base_point=(1, 2))
                b.add_line((1, 2), (3, 4))
                m.add_blockref("P", (5, 6), dxfattribs={"rotation": 20, "xscale": 2})
                doc.layout().add_circle((1, 2), 1)
                doc = clone(doc)
                result = evidence(doc, clone(doc))
                self.assertEqual(gate(result), [], result["coverage"])
                self.assertEqual(len(result["checked_geometry_by_type"]), 8)

    def test_visibility_reviewer(self):
        result = self.check_change(line_doc(), lambda d: setattr(d.modelspace()[0].dxf, "invisible", 1),
                                   "geometry_mismatches")
        self.assertIn("0:LINE:common.invisible", result["coverage"]["spaces"]["model:Model"]["property_mismatches"])

    def test_large_coordinate_reviewer(self):
        result = self.check_change(line_doc(x=1e9),
                                   lambda d: setattr(d.modelspace()[0].dxf, "end", (1e9+10.5, 0, 0)),
                                   "geometry_mismatches")
        self.assertIn("0:LINE:end", result["coverage"]["spaces"]["model:Model"]["property_mismatches"])

    def test_physical_mm_and_inches(self):
        for units, delta, accepted in [(4, .5e-6, True), (4, 2e-6, False),
                                       (1, .5e-6/25.4, True), (1, 1e-6, False)]:
            with self.subTest(units=units, delta=delta):
                ref = line_doc(units=units)
                out = clone(ref)
                out.modelspace()[0].dxf.end = (10+delta, 0, 0)
                self.assertEqual(not gate(evidence(ref, out)), accepted)

    def test_unknown_mismatched_and_missing_units(self):
        for units in (0, 6):
            doc = line_doc(units=units)
            self.assertIn("unknown_or_unsupported:reference_units", gate(evidence(doc, clone(doc))))
        self.check_change(line_doc(), lambda d: setattr(d, "units", 1), "reference_units")
        doc = line_doc()
        out = clone(doc)
        del out.header["$INSUNITS"]
        self.assertIn("unknown_or_unsupported:output_units", gate(evidence(doc, out)))

    def test_renumbered_handles_ordered_equivalence(self):
        a = line_doc()
        b = clone(a)
        self.assertTrue(b.entitydb.reset_handle(b.modelspace()[0], "FFFF"))
        report = evidence(a, b)
        self.assertEqual(gate(report), [])
        self.assertEqual(report["coverage"]["spaces"]["model:Model"]["handle_renumbered"], 1)
        b.modelspace()[0].dxf.end = (12, 0, 0)
        self.assertIn("geometry_mismatches", gate(evidence(a, b)))

    def test_reordered_entities_not_asserted_equivalent(self):
        a = line_doc()
        a.modelspace().add_line((0, 2), (10, 2))
        b = line_doc()
        b.modelspace()[0].dxf.start = (0, 2, 0)
        b.modelspace()[0].dxf.end = (10, 2, 0)
        b.modelspace().add_line((0, 0), (10, 0))
        self.assertIn("geometry_mismatches", gate(evidence(clone(a), clone(b))))

    def test_common_properties(self):
        for field, value in [("color", 3), ("lineweight", 50), ("ltscale", 2.0),
                             ("true_color", 0xFF1122), ("transparency", 0x02000080),
                             ("linetype", "Continuous")]:
            with self.subTest(field=field):
                self.check_change(line_doc(version="R2010"),
                                  lambda d: setattr(d.modelspace()[0].dxf, field, value),
                                  "geometry_mismatches")

    def test_unsupported_entity_and_xdata(self):
        d = line_doc()
        d.modelspace().add_text("unchecked")
        d = clone(d)
        self.assertIn("unchecked_geometry_by_type", gate(evidence(d, clone(d))))
        d = line_doc()
        d.modelspace()[0].set_xdata("ACAD", [(1000, "opaque")])
        d = clone(d)
        self.assertIn("unchecked_geometry_by_type", gate(evidence(d, clone(d))))

    def test_bulge_width_and_closed_flags(self):
        doc = line_doc()
        doc.modelspace().add_lwpolyline([(0, 0, 1, 2, .5), (1, 1, 2, 1, -.5)], format="xyseb", close=True)
        doc = clone(doc)
        for field, value in ((2, 3), (3, 3), (4, -.5)):
            def mutate(out):
                p = out.modelspace().query("LWPOLYLINE")[0]
                points = [list(x) for x in p.get_points("xyseb")]
                points[0][field] = value
                p.set_points(points, format="xyseb")
            with self.subTest(field=field):
                self.check_change(doc, mutate, "geometry_mismatches")
        self.check_change(doc, lambda d: setattr(d.modelspace().query("LWPOLYLINE")[0], "closed", False),
                          "geometry_mismatches")

    def test_spline_control_knots_weights_fit(self):
        doc = line_doc()
        doc.modelspace().add_rational_spline([(0, 0), (1, 2), (2, 2), (3, 0)], [1, 2, 2, 1])
        doc.modelspace().add_spline([(0, 0), (1, 2), (2, 0)])
        doc = clone(doc)
        def mutate_control(d):
            s = d.modelspace().query("SPLINE")[0]
            points = list(s.control_points); points[1] = (1, 2.5, 0); s.control_points = points
        def mutate_weight(d):
            s = d.modelspace().query("SPLINE")[0]
            weights = list(s.weights); weights[1] = 3; s.weights = weights
        def mutate_knot(d):
            s = d.modelspace().query("SPLINE")[0]
            knots = list(s.knots); knots[-1] += .1; s.knots = knots
        def mutate_fit(d):
            s = d.modelspace().query("SPLINE")[1]
            points = list(s.fit_points); points[1] = (1, 2.1, 0); s.fit_points = points
        for mutation in (mutate_control, mutate_weight, mutate_knot, mutate_fit):
            with self.subTest(mutation=mutation.__name__):
                self.check_change(doc, mutation, "geometry_mismatches")

    def test_blocks_transforms_owner_and_cycle(self):
        doc = line_doc()
        b = doc.blocks.new("Inner", base_point=(1, 2))
        b.add_line((0, 0), (10, 0))
        outer = doc.blocks.new("Outer")
        outer.add_blockref("Inner", (0, 0), dxfattribs={"xscale": 1e8})
        doc.modelspace().add_blockref("Outer", (15, 20))
        doc = clone(doc)
        for field, value in (("rotation", 90), ("xscale", 2), ("extrusion", (0, 1, 0)),
                             ("row_count", 2), ("column_spacing", 5)):
            with self.subTest(field=field):
                self.check_change(doc, lambda d: setattr(d.modelspace().query("INSERT")[0].dxf, field, value),
                                  "geometry_mismatches")
        self.check_change(doc, lambda d: setattr(d.blocks.get("Inner").block.dxf, "base_point", (2, 2)),
                          "block_definition_mismatches")
        self.check_change(doc, lambda d: setattr(d.blocks.get("Inner")[0].dxf, "end", (10+1e-8, 0)),
                          "block_definition_mismatches")
        self.check_change(doc, lambda d: setattr(d.blocks.get("Inner")[0].dxf, "owner", d.modelspace().block_record_handle),
                          "unchecked_material")
        self.check_change(doc, lambda d: d.blocks.get("Inner").add_blockref("Outer", (0, 0)),
                          "unchecked_material")

    def test_block_renumbering_without_semantic_change(self):
        def make(offset):
            doc = line_doc()
            if offset:
                block = doc.blocks.new("dummy")
                block.add_line((0, 0), (1, 1))
                doc.blocks.delete_block("dummy")
            b = doc.blocks.new("P")
            b.add_line((0, 0), (1, 1))
            doc.modelspace().add_blockref("P", (2, 3))
            return clone(doc)
        a, b = make(False), make(True)
        report = evidence(a, b)
        self.assertEqual(gate(report), [], report["coverage"])
        self.assertGreater(report["coverage"]["spaces"]["block:P"]["handle_renumbered"], 0)

    def test_nonfinite_and_metadata(self):
        self.assertFalse(same(float("nan"), float("nan")))
        self.assertFalse(same(float("inf"), float("inf")))
        self.check_change(line_doc(), lambda d: setattr(d.layers.get("0").dxf, "color", 1),
                          "layer_semantic_mismatches")
        self.check_change(line_doc(), lambda d: d.header.__setitem__("$LTSCALE", 2.0), "metadata_mismatches")
        self.check_change(line_doc(), lambda d: setattr(d.layout().dxf_layout.dxf, "plot_rotation", 1),
                          "metadata_mismatches")
        self.check_change(line_doc(), lambda d: d.rootdict.add_new_dict("CUSTOM_Q01"), "unchecked_material")

    def test_missing_required_line_endpoint_even_if_both_missing(self):
        # ezdxf 1.4.4 accepts the incomplete LINE with a default endpoint and
        # reports zero audit errors/fixes. The comparator must not bless it.
        doc = line_doc()
        buffer = io.StringIO()
        doc.write(buffer)
        tags = buffer.getvalue().splitlines()
        start = next(i for i in range(0, len(tags), 2) if tags[i].strip()=="0" and tags[i+1]=="LINE")
        end = next(i for i in range(start+2, len(tags), 2) if tags[i].strip()=="0")
        tags = tags[:start] + [x for i in range(start,end,2)
                               if int(tags[i]) not in (11,21,31) for x in tags[i:i+2]] + tags[end:]
        malformed = ezdxf.read(io.StringIO("\n".join(tags)+"\n"))
        report = evidence(malformed, malformed)
        self.assertEqual(report["reference_audit"], {"errors":0,"fixes":0})
        self.assertIn("unchecked_geometry_by_type", gate(report))
        self.assertIn("0:LINE:missing_required.end", report["coverage"]["spaces"]["model:Model"]["unchecked_properties"])

    def test_empty_document_not_evidence(self):
        doc = ezdxf.new("R2000"); doc.units = 4; doc = clone(doc)
        self.assertIn("no_entity_evidence", gate(evidence(doc, clone(doc))))

    def test_cli_file_audit_and_gate(self):
        with tempfile.TemporaryDirectory(prefix="cad-q01-") as temp:
            a = Path(temp) / "reference.dxf"
            b = Path(temp) / "output.dxf"
            doc = line_doc(); doc.saveas(a); doc.saveas(b)
            for change in (False, True):
                if change:
                    doc.modelspace()[0].dxf.invisible = 1; doc.saveas(b)
                cmp = subprocess.run([sys.executable, str(CAD/"compare_paired.py"), str(a), str(b)],
                                     capture_output=True, text=True)
                self.assertEqual(cmp.returncode, 0, cmp.stderr)
                report = json.loads(cmp.stdout)
                self.assertEqual(report["reference_audit"], {"errors":0,"fixes":0})
                self.assertEqual(report["output_audit"], {"errors":0,"fixes":0})
                checked = subprocess.run([sys.executable, str(CAD/"release_gate.py")],
                                         input=cmp.stdout, capture_output=True, text=True)
                self.assertEqual(checked.returncode, 2 if change else 0, checked.stdout)
            b.write_text("not a DXF")
            cmp = subprocess.run([sys.executable, str(CAD/"compare_paired.py"), str(a), str(b)],
                                 capture_output=True, text=True)
            self.assertEqual(cmp.returncode, 2)
            self.assertTrue(gate(json.loads(cmp.stdout)))


class SchemaTests(unittest.TestCase):
    def setUp(self):
        doc = line_doc()
        self.report = evidence(doc, clone(doc))
        self.assertEqual(gate(self.report), [])

    def test_all_required_audits_and_malformed_types(self):
        for field in ("reference_audit", "output_audit"):
            for bad in ({}, None, [], {"errors":0}, {"fixes":0}, {"errors":False,"fixes":0},
                        {"errors":"0","fixes":0}, {"errors":-1,"fixes":0},
                        {"errors":0.0,"fixes":0}, {"errors":0,"fixes":0,"extra":0}):
                with self.subTest(field=field,bad=bad):
                    r = deepcopy(self.report); r[field] = bad
                    self.assertIn("schema:"+field, gate(r))
            r = deepcopy(self.report); del r[field]
            self.assertIn("schema:"+field, gate(r))

    def test_missing_and_inconsistent_evidence(self):
        for field in self.report:
            with self.subTest(field=field):
                r = deepcopy(self.report); del r[field]
                self.assertTrue(gate(r))
        for field in self.report["coverage"]:
            with self.subTest(coverage_field=field):
                r = deepcopy(self.report); del r["coverage"][field]
                self.assertTrue(gate(r))
        r = deepcopy(self.report); r["coverage"]["spaces"]["model:Model"]["checked_geometry_by_type"] = {}
        self.assertTrue(gate(r))
        r = deepcopy(self.report); r["coverage"]["spaces"]["model:Model"]["checked_geometry_by_type"] = {"LINE":True}
        self.assertTrue(gate(r))
        r = deepcopy(self.report); del r["coverage"]["spaces"]["paper:Layout1"]
        self.assertTrue(gate(r))
        r = deepcopy(self.report); r["coverage"]["absolute_mm"] = 1.0
        self.assertTrue(gate(r))
        r = deepcopy(self.report); r["status"] = "differences_require_review"
        self.assertIn("schema:status_conflict", gate(r))
        r = deepcopy(self.report); r["comparison_error"] = "error"
        self.assertTrue(gate(r))

    def test_malformed_json_cli(self):
        for raw in ("{", "null", "[]", '{"x": 1,"x": 2}', '{"x":NaN}'):
            with self.subTest(raw=raw):
                checked = subprocess.run([sys.executable, str(CAD/"release_gate.py")],
                                         input=raw, capture_output=True, text=True)
                self.assertEqual(checked.returncode, 2, checked.stderr)
                self.assertEqual(json.loads(checked.stdout)["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
