# SPDX-License-Identifier: GPL-3.0-or-later
"""Future protected post-upload verification. This file cannot deploy anything."""
import argparse
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from smoke import check_prototype

HERE = Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("test_integration", HERE/"test-integration.py")
integration=importlib.util.module_from_spec(spec)
spec.loader.exec_module(integration)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("origin")
    p.add_argument("candidate_site",type=Path)
    p.add_argument("exact_commit")
    p.add_argument("--screenshots",type=Path)
    args=p.parse_args()
    origin=integration.verify_assets.origin_policy(args.origin)
    integration.verify_assets.compare(origin,args.candidate_site,revision=args.exact_commit)
    with TemporaryDirectory() as d,sync_playwright() as pw:
        root=Path(d)
        integration.make_fixtures(root)
        with pw.chromium.launch() as browser:
            result=check_prototype(browser,origin+"/converter/pdf-pages",root,None,args.screenshots,route="")
    print("Verified exact PDF deployment candidate and independent downloads:",result)
