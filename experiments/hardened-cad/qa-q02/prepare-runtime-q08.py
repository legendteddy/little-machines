# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate one set of original reverse controls, then hash/copy exact bytes."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import ezdxf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUN = HERE / "local/q08-prepared"
Q05 = ROOT / "experiments/qa/cad-q05/reverse_qa.py"
REVERSE = ROOT / "experiments/hardened-cad/reverse-fixture.py"
PROFILES = ("geometry", "ocs", "blocks", "paper_objects")

def call(*args):
    subprocess.run([sys.executable, *map(str,args)], check=True)

def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    if ezdxf.__version__ != "1.4.4":
        raise RuntimeError("Expected ezdxf 1.4.4")
    if json.loads((RUN / "manifest.json").read_text())["state"] != "prepared-not-compiled":
        raise RuntimeError("Missing preparation manifest")
    manifest = RUN / "reverse-inputs.json"
    if manifest.exists():
        raise FileExistsError(manifest)
    paths = {}
    for name, version in (("reverse-source.dxf", "R2000"), ("reverse-r2013.dxf", "R2013")):
        source = RUN / "inputs" / name
        call(REVERSE, "generate", source, version)
        call(REVERSE, "check", source)
        paths[name] = identity(source)
        for label in ("control","diagnostic","candidate"):
            target = RUN / label / name
            with target.open("xb") as out:
                out.write(source.read_bytes())
            if identity(target) != paths[name]:
                raise ValueError("Copy identity mismatch")
    synthetic = RUN / "synthetic-q05"
    if not synthetic.exists():
        call(Q05, "generate", synthetic)
    for profile in PROFILES:
        source = synthetic / (profile + ".dxf")
        call(Q05, "check", profile, source)
        paths["synthetic-q05/" + source.name] = identity(source)
    with manifest.open("x", encoding="utf-8") as out:
        json.dump(paths, out, indent=2)
        out.write("\n")
    print(json.dumps(paths, indent=2))

if __name__ == "__main__":
    main()
