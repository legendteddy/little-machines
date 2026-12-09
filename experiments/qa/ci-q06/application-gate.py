# SPDX-License-Identifier: GPL-3.0-or-later
"""Mandatory local planar application gate; absent or failed actual import is failure."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--acad", type=Path, required=True)
    p.add_argument("--commit", required=True)
    a = p.parse_args()
    head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    if head != a.commit or subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"], text=True).strip():
        raise SystemExit("Exact committed, clean tracked tree required")
    if not a.acad.is_file():
        raise SystemExit("BLOCKED: actual AutoCAD Core Console executable unavailable")
    work = a.work.resolve()
    if work.exists():
        raise SystemExit("Refuse reuse of evidence directory")
    result = subprocess.run([sys.executable, str(ROOT / "experiments/qa/cad-q05/planar_qa.py"),
                             str(work), "--acad", str(a.acad.resolve())],
                            capture_output=True, timeout=120)
    print(result.stdout.decode(errors="replace"))
    print(result.stderr.decode(errors="replace"))
    evidence = {"commit": head, "application_sha256": sha(a.acad), "exit": result.returncode,
                "files": {f.name: {"sha256": sha(f), "bytes": f.stat().st_size}
                          for f in work.iterdir() if f.is_file()} if work.is_dir() else {},
                "status": "pass" if result.returncode == 0 else "failed"}
    print(json.dumps(evidence), flush=True)
    if result.returncode:
        raise SystemExit("Mandatory application compatibility failed")
    if not {"planar.dxf", "planar-acad.dxf", "planar-acad.log"} <= evidence["files"].keys():
        raise SystemExit("Missing mandatory actual readback evidence")

if __name__ == "__main__":
    main()
