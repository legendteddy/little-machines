# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the opt-in PDF candidate without deploying it."""
import argparse
import hashlib
import runpy
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "product-preview"))
from build import build, CSP

HASHES = {
    "qpdf-core.js": "8d9642cbfea29e0c25aa3864b028fc9198f6af644352cf39b610ebcbc0a1f1b4",
    "qpdf-core.wasm": "9c69abbe63bf8cb8d257220e0ca43cfe38537806f839ddc71714f986fef31bfb",
    "pdf.min.mjs": "522ad2c83bc8a0010e7f0cc60d0892b77c8d2bf2c9702dc12288311d94270f42",
    "pdf.worker.min.mjs": "b4c8353ded0d88d2e2009574a29eb4e0c3ff7e942ecdf51ef5f71566a9667f31",
}

def assemble(parent, engine, renderer, source_cache=None):
    sources = {}
    for name, sha in HASHES.items():
        f = (engine if name.startswith("qpdf-") else renderer) / name
        if hashlib.sha256(f.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Unreviewed asset: {name}")
        sources[name] = f
    build(parent, with_source=source_cache is not None)
    root = parent / "converter" / "pdf-pages"
    root.mkdir()
    for name, f in sources.items():
        shutil.copyfile(f, root / name)
    for name in ("prototype.css", "prototype.mjs", "prototype-assets.worker.js", "engine.worker.js",
                 "contract.mjs", "thumbnail.worker.mjs"):
        shutil.copyfile(HERE / name, root / name)
    standalone = (HERE / "prototype.html").read_text(encoding="utf-8")
    integrated = standalone.replace('<header><p>Little Machines · Unpublished engineering prototype</p><h1>PDF pages</h1>',
        '<header><p><a href="../">File Converter</a> / PDF pages</p><h1>PDF pages</h1>')
    (root / "index.html").write_text(integrated, encoding="utf-8")
    home = parent / "converter" / "index.html"
    text = home.read_text(encoding="utf-8")
    marker = '<div class="modes" role="group" aria-label="Conversion workspace">'
    if text.count(marker) != 1:
        raise ValueError("Converter mode entry point changed; review integration.")
    home.write_text(text.replace(marker, '<p class="note"><a href="./pdf-pages/">PDF pages</a> · extract and merge</p>\n    ' + marker), encoding="utf-8")
    if source_cache is not None:
        runpy.run_path(str(HERE/"pdf-sources.py"))["pack"](parent, source_cache)
    # The test server must apply these exact policy rules, including the
    # asset-only loader exception. Never serve with plain http.server.
    with (parent / "_headers").open("a", encoding="ascii") as rules:
        routes = [("/converter/pdf-pages/", root / "index.html")]
        routes += [("/converter/pdf-pages/" + f.name, f) for f in sorted(root.iterdir())]
        if source_cache is not None:
            inventory = runpy.run_path(str(HERE/"pdf-sources.py"))
            manifest = inventory["OVERRIDE"]
            import json
            source_paths = json.loads((parent/"licenses"/manifest).read_text())["source"]
            routes += [("/licenses/" + name, parent/"licenses"/name) for name in [manifest,*source_paths]]
        else:
            marker = parent / "NOT-FOR-DEPLOYMENT.txt"
            marker.write_text("Opt-in integration lab without corresponding source. Do not upload.\n", encoding="utf-8")
            routes.append(("/"+marker.name, marker))
        for route, f in routes:
            policy = CSP.replace("connect-src 'none'", "connect-src 'self'") if f.name == "prototype-assets.worker.js" else CSP
            rules.write(f"{route}\n  Content-Security-Policy: {policy}\n  X-Content-Type-Options: nosniff\n")
    if sum(line.startswith("/") for line in (parent/"_headers").read_text().splitlines()) > 100:
        raise ValueError("Too many Cloudflare header rules.")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("--engine", type=Path, required=True)
    p.add_argument("--renderer", type=Path, required=True)
    p.add_argument("--source-cache", type=Path)
    a = p.parse_args()
    assemble(a.destination, a.engine, a.renderer, a.source_cache)
