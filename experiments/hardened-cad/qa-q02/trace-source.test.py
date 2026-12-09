# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks textual patch preparation, not C compilation or native behavior."""
import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("prepare_trace", HERE / "prepare-trace.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class TraceTests(unittest.TestCase):
    def test_exact_decoder(self):
        original = (HERE / "local" / "decode.c").read_bytes()
        self.assertEqual(mod.blob(original), mod.DECODER_BLOB)
        patched = mod.trace_decoder(original)
        self.assertIn(b"event=decode-variable-fallback", patched)
        self.assertIn(b"event=decode-object-status", patched)
        self.assertEqual(patched.count(b"return realloced ? -1 : error"), 1)
        with self.assertRaises(ValueError):
            mod.trace_decoder(patched)

    def test_bridge_keeps_rejection(self):
        original = mod.baseline_file("convert.c")
        patched = mod.trace_bridge(original)
        self.assertIn(b"event=read-status", patched)
        self.assertIn(b"event=write-status", patched)
        for check in [b"if (read_error != 0)", b"return read_error;",
                      b'if (error != 0) unlink("/output.dxf");',
                      b'if (error != 0) unlink("/output.dwg");']:
            self.assertEqual(original.count(check), 1)
            self.assertEqual(patched.count(check), 1)

    def test_anchor_ambiguity(self):
        with self.assertRaises(ValueError):
            mod.replace_once(b"xx", b"x", b"y")

if __name__ == "__main__":
    unittest.main()
