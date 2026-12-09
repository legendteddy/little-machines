# SPDX-License-Identifier: GPL-3.0-or-later
"""Inspect actual locked dependency sources; produce a reviewable inventory, not a release waiver."""
import json
import subprocess
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "experiments/cad-reuse"
NOTICE = re.compile(r"^(licen[cs]e|copying|copyright|notice|attribution|third[-_ ]?party|unlicense|authors|patents)",re.I)
def metadata(engine):
    return json.loads(subprocess.check_output(["cargo","+1.100.0","metadata","--locked","--format-version","1","--filter-platform","wasm32-unknown-unknown","--manifest-path",str(BASE/engine/"Cargo.toml")],text=True))
def notices(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and NOTICE.match(p.name) and not any(x in p.relative_to(root).parts for x in (".git","target","tests","test","fixtures","examples","benches")))
def main():
    entries={}
    for engine in ("craft","acadrust"):
        md=metadata(engine)
        for pkg in md["packages"]:
            if not pkg["source"]:continue
            key=(pkg["name"],pkg["version"],pkg["source"])
            if key in entries:
                entries[key]["engines"].append(engine)
                continue
            root=Path(pkg["manifest_path"]).parent
            files=notices(root)
            if pkg.get("license_file") and pkg["license_file"] not in files:
                p=root/pkg["license_file"]
                if p.is_file():files.append(pkg["license_file"])
            entries[key]={"name":pkg["name"],"version":pkg["version"],"source":pkg["source"],"license":pkg["license"],"license_file":pkg.get("license_file"),"notices":files,"engines":[engine]}
            # Git workspace root notices may be outside an individual crate.
            if pkg["source"].startswith("git+"):
                for parent in root.parents:
                    if (parent/".git").exists():
                        upstream=sorted(p.name for p in parent.iterdir() if p.is_file() and NOTICE.match(p.name))
                        entries[key]["workspace_notices"]=upstream
                        break
    for key,row in sorted(entries.items()):
        print("LICENCE "+json.dumps(row,sort_keys=True),flush=True)
    print("LICENCE_COUNT "+str(len(entries)),flush=True)
if __name__=="__main__":main()
