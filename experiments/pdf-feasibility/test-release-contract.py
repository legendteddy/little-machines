# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

D = Path(__file__).resolve().parent
S = importlib.util.spec_from_file_location("verify_assets", D / "verify-assets.py")
M = importlib.util.module_from_spec(S)
S.loader.exec_module(M)

class OriginPolicy(unittest.TestCase):
    def test_production_and_explicit_loopback_never_mix(self):
        live = "https://little-machines-651.pages.dev"
        self.assertEqual(M.origin_policy(live, False), live)
        self.assertEqual(M.origin_policy("http://127.0.0.1:8123", True), "http://127.0.0.1:8123")
        for url, local in (
            (live, True), (live.replace("https:", "http:"), True),
            (live.replace("https:", "http:"), False), (live + ":443", False),
            (live + "?x=", False), (live + "/route", False),
            ("https://other.pages.dev", False), ("http://127.0.0.1:8123", False),
            ("http://localhost:8123", True), ("http://other@127.0.0.1:8123", True),
            ("http://127.0.0.1:8123#x", True),
        ):
            with self.subTest(url=url, local=local), self.assertRaises(ValueError):
                M.origin_policy(url, local)

    def test_redirect_is_rejected_by_handler(self):
        with self.assertRaises(RuntimeError):
            M.NoRedirect().redirect_request()

if __name__ == "__main__":
    unittest.main()
