"""Fail-closed harness tests; simulated process failures are not native decode evidence."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
import ezdxf
from reverse_qa import CASES, PIN, check, generate, independent_decode, sha
from cad_import import mandatory, acad_readback

class QA(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.dxf"
        generate("geometry").saveas(self.source)
        self.dwg = self.root / "fake.dwg"
        self.dwg.write_bytes(b"AC1015not a real drawing")
        self.exe = self.root / "mock-only.exe"
        self.exe.write_bytes(b"test only")

    def tearDown(self):
        self.tmp.cleanup()

    def mutate(self, case, fn):
        path = self.root / "mutated.dxf"
        d = generate(case)
        fn(d)
        d.saveas(path)
        with self.assertRaises(ValueError):
            check(case, path)

    def decode(self, **overrides):
        args = dict(case="geometry", source=self.source, dwg=self.dwg, decoder=self.exe,
                    decoder_sha=sha(self.exe), build_pin=PIN, output_dir=self.root)
        return independent_decode(**(args | overrides))

    def test_positive_profiles(self):
        for case in CASES:
            with self.subTest(case=case):
                p = self.root / (case + ".dxf")
                generate(case).saveas(p)
                self.assertEqual(check(case, p)["status"], "fixture-fields-match")

    def test_analytic_expectations(self):
        d = ezdxf.readfile(self.source)
        p, q = d.modelspace().query("LWPOLYLINE")
        self.assertEqual(p.get_points("xyseb"),
                         [(0, 0, 1, 2, .5), (16, 0, 2, 1, -1), (16, 16, 0, 0, .25)])
        self.assertEqual(q.dxf.const_width, 2)
        d = generate("ocs")
        c, = d.modelspace().query("CIRCLE")
        self.assertEqual(tuple(c.ocs().to_wcs(c.dxf.center)), (-4, 2, 8))

    def test_geometry_changes(self):
        def vertex(d, index, value):
            p = d.modelspace().query("LWPOLYLINE")[0]
            points = p.get_points("xyseb")
            row = list(points[0]); row[index] = value; points[0] = tuple(row)
            p.set_points(points, "xyseb")
        for name, fn in [
            ("endpoint", lambda d: setattr(d.modelspace().query("LINE")[0].dxf, "end", (32.5, 16))),
            ("bulge", lambda d: vertex(d, 4, -.5)),
            ("width", lambda d: vertex(d, 2, 0)),
            ("constant width", lambda d: setattr(d.modelspace().query("LWPOLYLINE")[1].dxf, "const_width", 0)),
            ("closure", lambda d: setattr(d.modelspace().query("LWPOLYLINE")[0], "closed", False)),
            ("visibility", lambda d: setattr(d.modelspace().query("LINE")[0].dxf, "invisible", 1)),
            ("units", lambda d: setattr(d, "units", 1)),
            ("extra entity", lambda d: d.modelspace().add_point((0, 0))),
        ]:
            with self.subTest(name=name): self.mutate("geometry", fn)

    def test_ocs_changes(self):
        for prop, value in [("extrusion", (0, 0, 1)), ("thickness", 0)]:
            with self.subTest(prop=prop):
                self.mutate("ocs", lambda d: setattr(d.modelspace().query("CIRCLE")[0].dxf, prop, value))

    def test_block_changes(self):
        for name, fn in [
            ("rotation", lambda d: setattr(d.modelspace().query("INSERT")[0].dxf, "rotation", 0)),
            ("scale", lambda d: setattr(d.modelspace().query("INSERT")[0].dxf, "yscale", 1)),
            ("attribute", lambda d: setattr(d.modelspace().query("INSERT")[1].attribs[0].dxf, "text", "WRONG")),
            ("block base", lambda d: setattr(d.blocks["QA_CHILD"].block.dxf, "base_point", (0, 0))),
        ]:
            with self.subTest(name=name): self.mutate("blocks", fn)

    def test_paper_object_changes(self):
        def payload(d):
            line = d.modelspace().query("LINE")[0]
            line.get_extension_dict()["QA_RECORD"].reset([(1, "WRONG"), (90, 17)])
        self.mutate("paper_objects", payload)
        self.mutate("paper_objects", lambda d: d.layouts.get("QA_SHEET").delete_all_entities())
        self.mutate("paper_objects", lambda d: d.modelspace().query("LINE")[0].discard_extension_dict())

    def test_decoder_failures(self):
        for name, args in [
            ("wrong pin", {"build_pin": "bad"}),
            ("wrong binary hash", {"decoder_sha": "0"*64}),
            ("missing source", {"source": self.root / "missing.dxf"}),
            ("missing dwg", {"dwg": self.root / "missing.dwg"}),
        ]:
            with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                self.decode(**args)
        for result in [subprocess.CompletedProcess([], 1, b"", b"oracle failed"),
                       subprocess.CompletedProcess([], 0, b"", b"")]:
            with patch("reverse_qa.subprocess.run", return_value=result), self.assertRaises(ValueError):
                self.decode()
        with patch("reverse_qa.subprocess.run", side_effect=subprocess.TimeoutExpired("mock", 45)):
            with self.assertRaises(subprocess.TimeoutExpired): self.decode()
        def wrong_geometry(cmd, **kwargs):
            d = generate("geometry")
            d.modelspace().query("LINE")[0].dxf.end = (32.5, 16)
            d.saveas(cmd[-1])
            return subprocess.CompletedProcess(cmd, 0, b"", b"")
        with patch("reverse_qa.subprocess.run", side_effect=wrong_geometry), self.assertRaises(ValueError):
            self.decode()
        self.dwg.write_bytes(b"AC1027")
        with self.assertRaises(ValueError): self.decode()

    def test_mandatory_missing_oracle(self):
        with patch("cad_import.independent_decode", side_effect=ValueError("oracle failed")):
            with patch("cad_import.acad_readback") as cad:
                with self.assertRaises(ValueError):
                    mandatory("geometry", self.source, self.dwg, self.exe, sha(self.exe),
                              PIN, self.exe, self.root)
                cad.assert_not_called()

    def test_mandatory_cad_failure(self):
        with patch("cad_import.independent_decode", return_value={"dwg_sha256": sha(self.dwg)}):
            with patch("cad_import.acad_readback", side_effect=ValueError("CAD rejected")):
                with self.assertRaises(ValueError):
                    mandatory("geometry", self.source, self.dwg, self.exe, sha(self.exe),
                              PIN, self.exe, self.root)

    def test_cad_missing_completion(self):
        with patch("cad_import.subprocess.run", return_value=subprocess.CompletedProcess([], 0,b"",b"")):
            with self.assertRaises(ValueError):
                acad_readback(self.source, self.exe, self.root/"readback.dxf", self.root/"cad.log")

if __name__ == "__main__":
    unittest.main(verbosity=2)
