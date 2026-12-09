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
    # Deployment contract, not deployment configuration. A future static host
    # must attach these response headers to the actual worker scripts.
    (dest/"_headers").write_text("/*\n  Content-Security-Policy: "+CSP+"\n  X-Content-Type-Options: nosniff\n/cad-reuse/asset-loader.worker.mjs\n  Content-Security-Policy: "+CSP.replace("connect-src 'none'","connect-src 'self'")+"\n",encoding="ascii")
    assert not list(dest.rglob("*-bytes.mjs"))
    print("Static preview files:",len([p for p in dest.rglob("*") if p.is_file()]))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path)
    build(p.parse_args().destination.resolve())
