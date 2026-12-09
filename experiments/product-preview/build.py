# SPDX-License-Identifier: GPL-3.0-or-later
"""Assemble only the real converter and its selected local assets; no publication."""
from pathlib import Path
import argparse
import shutil
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cad-reuse"))
from lab_server import PATHS, CSP

def build(dest):
    dest.mkdir(parents=True,exist_ok=False)
    for route,(source,_) in PATHS.items():
        if route.startswith("/cad-reuse/") or route.startswith("/dxf-svg/") or route.startswith("/svg-dxf/"):
            relative=route.lstrip("/")
        else:
            relative="converter/"+("index.html" if route=="/" else route.lstrip("/"))
        out=dest/relative
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,out)
    shutil.copyfile(HERE/"index.html",dest/"index.html")
    # Exact, nonoverlapping rules: a wildcard CSP plus a loader exception
    # can be combined by static hosts into two intersecting policies.
    paths={"/","/converter/"}
    paths.update("/"+p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
    rules=[]
    for path in sorted(paths):
        policy=CSP.replace("connect-src 'none'","connect-src 'self'") if path=="/cad-reuse/asset-loader.worker.mjs" else CSP
        rules.append(f"{path}\n  Content-Security-Policy: {policy}\n  X-Content-Type-Options: nosniff\n")
    (dest/"_headers").write_text("".join(rules),encoding="ascii")
    assert not list(dest.rglob("*-bytes.mjs"))
    print("Static preview files:",len([p for p in dest.rglob("*") if p.is_file()]))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path)
    build(p.parse_args().destination.resolve())
