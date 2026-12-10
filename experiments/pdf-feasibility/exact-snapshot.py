# SPDX-License-Identifier: GPL-3.0-or-later
"""Match live bytes to immutable protected-run and exact rebuild evidence.
Hashes for the nondeterministic legacy registry ZIP and its licence page come
from upload run 48547135974; remaining exact paths were checked under the
same immutable release SHA by run 48548967684.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import re
import runpy
import sys
import tomllib
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile
origin = "https://little-machines-651.pages.dev"
root = Path(sys.argv[1])
manifest = json.loads(Path(sys.argv[2]).read_text())
assert len(manifest)==57
base = Path.cwd()
namespace=runpy.run_path(str(base/"experiments/cad-reuse/lab_server.py"))
csp=namespace["CSP"]
loader_paths={"/cad-reuse/asset-loader.worker.mjs","/converter/pdf-pages/prototype-assets.worker.js"}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*_): raise ValueError("Unexpected redirect")
def fetch(item):
    path, identity = item
    assert re.fullmatch(r"/(?:[a-zA-Z0-9_.-]+/)*[a-zA-Z0-9_.-]*",path) and ".." not in path.split("/")
    assert 0 < identity["bytes"] < 24*1024*1024
    with build_opener(NoRedirect()).open(Request(origin+path,headers={"Accept-Encoding":"identity","Cache-Control":"no-cache","User-Agent":"LittleMachines-Preview-Verification/1.0 (+https://github.com/legendteddy/little-machines)"}),timeout=45) as response:
        assert response.status==200 and response.geturl()==origin+path
        policy=csp.replace("connect-src 'none'","connect-src 'self'") if path in loader_paths else csp
        assert response.headers.get_all("Content-Security-Policy")==[policy],path
        assert response.headers.get_all("X-Content-Type-Options")==["nosniff"],path
        data=response.read(identity["bytes"]+1)
    assert len(data)==identity["bytes"] and sha256(data).hexdigest()==identity["sha256"],(path,len(data),sha256(data).hexdigest())
    f=root/(path[1:]+("index.html" if path.endswith("/") else "")); f.parent.mkdir(parents=True,exist_ok=True); f.write_bytes(data)
    return f
with ThreadPoolExecutor(max_workers=4) as pool:
    paths=list(pool.map(fetch, manifest.items()))
header_paths=set(manifest)|{"/"+p.relative_to(root).as_posix() for p in paths}
with (root/"_headers").open("w",encoding="ascii") as headers:
    for p in sorted(header_paths):
        policy=csp.replace("connect-src 'none'","connect-src 'self'") if p in loader_paths else csp
        headers.write(f"{p}\n  Content-Security-Policy: {policy}\n  X-Content-Type-Options: nosniff\n")
licenses=root/"licenses"
assert "Exact source commit: 636f5018e489853c610cef2c6ec7ea227b55ffe8" in (licenses/"BUILD-SOURCE.txt").read_text().splitlines()
on_disk_crates={}
for p in sorted(licenses.glob("*.zip")):
    with ZipFile(p) as z:
        assert z.testzip() is None,p.name
        if p.name.startswith("registry-source-"):
            for n in z.namelist():
                assert n not in on_disk_crates,n
                on_disk_crates[n]=sha256(z.read(n)).hexdigest()
locks={}
for name in ("craft","acadrust"):
    with (base/"experiments/cad-reuse"/name/"Cargo.lock").open("rb") as file:
        for p in tomllib.load(file)["package"]:
            if "checksum" in p:
                key=f"{p['name']}-{p['version']}.crate"
                assert key not in locks or locks[key]==p["checksum"]
                locks[key]=p["checksum"]
inventory=json.loads((licenses/"dependency-inventory.json").read_text())
included={p["archive"]:p["sha256"] for p in inventory["packages"] if "archive" in p}
assert len(included)==57 and on_disk_crates==included
assert all(locks[k]==v for k,v in included.items())
assert manifest["/licenses/registry-source-01.zip"]["sha256"] in (licenses/"index.html").read_text()
print("Verified 57 exact live paths, archive CRCs, and 57 registry crate hashes against Cargo.lock.")
