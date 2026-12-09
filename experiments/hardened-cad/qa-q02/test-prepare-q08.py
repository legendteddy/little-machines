# SPDX-License-Identifier: GPL-3.0-or-later
"""Recipe and textual trace verification; requires completed local preparation."""
import importlib.util
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent

def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

prep = load("prep", "prepare-q08.py")
trace = load("extended_trace", "trace-q08.py")
run = prep.LOCAL / "q08-prepared"

class PreparationTests(unittest.TestCase):
    def test_control_byte_exact(self):
        for filename in prep.SCRIPTS:
            self.assertEqual((run / "control" / filename).read_bytes(), prep.baseline(filename))
        for filename in prep.SCRIPTS:
            if filename != "build.sh":
                self.assertEqual((run / "candidate" / filename).read_bytes(), prep.baseline(filename))

    def test_recipe_pins_and_manifest(self):
        manifest = json.loads((run / "manifest.json").read_text())
        self.assertEqual(manifest["state"], "prepared-not-compiled")
        for label in ("control","diagnostic","candidate"):
            raw = (run / label / "build.sh").read_bytes()
            self.assertEqual(raw, prep.recipe(label,prep.baseline("build.sh")))
            self.assertIn(prep.SDK.encode(),raw)
            self.assertIn((prep.CANDIDATE if label=="candidate" else prep.PIN).encode(),raw)
            self.assertNotIn((prep.PIN if label=="candidate" else prep.CANDIDATE).encode(),raw)
            for filename, sha in manifest["recipes"][label].items():
                self.assertEqual(prep.digest((run/label/filename).read_bytes()),sha)
        with self.assertRaises(ValueError):
            prep.recipe("unapproved",prep.baseline("build.sh"))

    def test_fixture_identity(self):
        for name, (size,blob,sha) in prep.FIXTURES.items():
            file = Path(name).name
            original = (run/"inputs"/file).read_bytes()
            self.assertEqual((len(original),prep.trace.blob(original),prep.digest(original)),(size,blob,sha))
            for label in ("control","diagnostic","candidate"):
                self.assertEqual((run/label/("source.dwg" if file=="Line.dwg" else "pairs/"+file)).read_bytes(),original)
        reverse = json.loads((run/"reverse-inputs.json").read_text())
        for name in ("reverse-source.dxf","reverse-r2013.dxf"):
            for label in ("control","diagnostic","candidate"):
                self.assertEqual(prep.digest((run/label/name).read_bytes()),reverse[name]["sha256"])

    def test_extended_trace_does_not_change_thresholds(self):
        source=prep.LOCAL/"q08-source-inspection/control/src"
        decoder=(source/"decode.c").read_bytes()
        writer=(source/"out_dxf.c").read_bytes()
        d,w=trace.decoder(decoder),trace.writer(writer)
        self.assertEqual(d.count(b"event=declared-class"),1)
        self.assertEqual(d.count(b"event=decode-return"),1)
        self.assertEqual(d.count(b"return realloced ? -1 : error"),1)
        self.assertEqual(w.count(b"lm_q08_section_status ("),8)
        self.assertEqual(w.count(b">= DWG_ERR_CRITICAL"),writer.count(b">= DWG_ERR_CRITICAL"))
        for fn,data in ((trace.decoder,d),(trace.writer,w)):
            with self.assertRaises(ValueError): fn(data)

if __name__=="__main__":
    unittest.main()
