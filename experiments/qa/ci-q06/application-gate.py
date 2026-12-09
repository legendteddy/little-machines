# SPDX-License-Identifier: GPL-3.0-or-later
"""Mandatory local Q05/Q07 actual CAD gate; evidence is not a hosted attestation."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
Q05 = ROOT / "experiments/qa/cad-q05/planar_qa.py"
Q07 = ROOT / "experiments/qa/cad-q07/planar_regressions.py"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()

def clean_at(commit):
    return git("rev-parse", "HEAD") == commit and not git("status", "--porcelain")

def execute(harness, work, acad, required):
    command = [sys.executable, str(harness), str(work), "--acad", str(acad)]
    try:
        result = subprocess.run(command, capture_output=True, timeout=180, cwd=ROOT)
        stdout, stderr, code = result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, code = exc.stdout or b"", exc.stderr or b"", 124
    stdout_path = work.parent / (work.name + "-stdout.log")
    stderr_path = work.parent / (work.name + "-stderr.log")
    stdout_path.write_bytes(stdout)
    stderr_path.write_bytes(stderr)
    print(stdout.decode(errors="replace"))
    print(stderr.decode(errors="replace"))
    files = {f.name: {"sha256": sha(f), "bytes": f.stat().st_size}
             for f in work.iterdir() if f.is_file()} if work.is_dir() else {}
    missing = sorted(name for name in required if name not in files or not files[name]["bytes"])
    return {"harness": str(harness.relative_to(ROOT)), "harness_sha256": sha(harness),
            "exit": code, "files": files, "missing": missing,
            "stdout_sha256": sha(stdout_path), "stderr_sha256": sha(stderr_path),
            "status": "pass" if code == 0 and not missing else "failed"}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--acad", type=Path, required=True)
    p.add_argument("--commit", required=True)
    a = p.parse_args()
    if not clean_at(a.commit):
        raise SystemExit("Exact committed, clean tree required")
    acad = a.acad.resolve()
    if not acad.is_file():
        raise SystemExit("BLOCKED: actual AutoCAD Core Console executable unavailable")
    work = a.work.resolve()
    if work.exists():
        raise SystemExit("Refuse reuse of evidence directory")
    # Evidence must remain outside the repository or in an ignored directory.
    if work.is_relative_to(ROOT):
        relative = str(work.relative_to(ROOT))
        if subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", relative + "/"]).returncode:
            raise SystemExit("Evidence directory must be outside the tracked tree")
    work.mkdir(parents=True, exist_ok=False)
    executable_sha = sha(acad)
    tree = git("rev-parse", "HEAD^{tree}")
    q05 = execute(Q05, work/"q05", acad, {"planar.dxf", "planar-acad.dxf", "planar-acad.log"})
    q07 = execute(Q07, work/"q07", acad,
                  {f"{unit}{suffix}" for unit in ("mm", "in")
                   for suffix in (".dxf", "-acad.dxf", "-acad.log")})
    unchanged = clean_at(a.commit) and sha(acad) == executable_sha
    passed = unchanged and q05["status"] == q07["status"] == "pass"
    evidence = {"schema": "cad-application-evidence-v2", "commit": a.commit,
                "tree": tree, "application_sha256": executable_sha,
                "q05": q05, "q07": q07, "identities_unchanged": unchanged,
                "status": "pass" if passed else "failed",
                "attestation": "local execution only; not authenticated hosted evidence"}
    manifest = work/"evidence.json"
    manifest.write_text(json.dumps(evidence, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(evidence), flush=True)
    print("Manifest SHA256:", sha(manifest), flush=True)
    if not passed:
        raise SystemExit("Mandatory actual application compatibility failed")

if __name__ == "__main__":
    main()
