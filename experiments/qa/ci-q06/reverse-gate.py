# SPDX-License-Identifier: GPL-3.0-or-later
"""Require real distinct-decoder evidence for every Q05 synthetic profile."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cad-q05"))
from reverse_qa import CASES, PIN, independent_decode, check, generate, sha

def main():
    p = argparse.ArgumentParser()
    p.add_argument("engine", type=Path)
    p.add_argument("decoder", type=Path)
    p.add_argument("decoder_source", type=Path)
    p.add_argument("work", type=Path)
    a = p.parse_args()
    engine, decoder, work = (x.resolve() for x in (a.engine, a.decoder, a.work))
    actual_pin = subprocess.check_output(["git", "-C", str(a.decoder_source), "rev-parse", "HEAD"], text=True).strip()
    if actual_pin != PIN:
        raise SystemExit("Wrong distinct decoder source pin")
    decoder_sha = sha(decoder)
    print(json.dumps({"decoder_pin": actual_pin, "decoder_sha256": decoder_sha,
                      "engine_mjs_sha256": sha(engine), "engine_wasm_sha256": sha(engine.with_suffix(".wasm"))}), flush=True)
    work.mkdir(parents=True, exist_ok=False)
    failures = []
    for case in CASES:
        source, dwg = work / (case + ".dxf"), work / (case + ".dwg")
        try:
            generate(case).saveas(source)
            check(case, source)
            subprocess.run(["node", str(HERE / "encode-reverse.mjs"), str(engine), str(source), str(dwg)],
                           timeout=60, check=True)
            evidence = independent_decode(case, source, dwg, decoder, decoder_sha, actual_pin, work)
            print(json.dumps(evidence), flush=True)
        except Exception as exc:
            print(json.dumps({"case":case,"failure":str(exc),"source_sha256":sha(source) if source.is_file() else None,
                              "dwg_sha256":sha(dwg) if dwg.is_file() else None}), flush=True)
            failures.append(case)
    if failures:
        raise SystemExit(f"Mandatory independent reverse fixture gate failed: {failures}")
    print("Independent decoder fixtures matched; actual CAD application gate remains separately mandatory.")

if __name__ == "__main__":
    main()
