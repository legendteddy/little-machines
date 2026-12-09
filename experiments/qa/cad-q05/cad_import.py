"""Independent local AutoCAD import/readback and exact fixture gate orchestration."""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from reverse_qa import CASES, PIN, check, independent_decode, require, sha

def acad_readback(source, exe, output, log):
    """Open exact input in a separate Core Console process, export ASCII R2000.
    Only invoke with authorised synthetic files and a locally installed CAD app.
    No save of input, no UI automation of an existing session.
    """
    source, exe, output, log = (p.resolve() for p in (source, exe, output, log))
    require(source.is_file() and 0 < source.stat().st_size <= 16 * 1024 * 1024, "input size")
    require(source != output and not output.exists() and not log.exists(), "refuse overwrite")
    require(output.suffix.lower() == ".dxf" and all(c not in str(output) for c in '"\r\n'),
            "invalid output path")
    before = sha(source)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        script = Path(tmp) / "readback.scr"
        script.write_text('(setvar "FILEDIA" 0)\n'
                          '(command "_DXFOUT" "' + output.as_posix() +
                          '" "_Version" "2000" "16")\n'
                          '(princ "\\nQA_DONE\\n")\n', encoding="ascii")
        result = subprocess.run([str(exe), "/i", str(source), "/s", str(script), "/l", "en-US"],
                                cwd=tmp, capture_output=True, timeout=60, check=False)
        log.write_bytes(result.stdout + b"\n" + result.stderr)
        # Core Console may emit UTF-16LE even when the console display looks like text.
        raw = result.stdout + result.stderr
        decoded = raw.replace(b"\x00", b"").decode("utf-8", errors="replace")
        require(result.returncode == 0, "CAD application exit " + str(result.returncode))
        require("AutoCAD Core Engine Console" in decoded and "QA_DONE" in decoded,
                "missing CAD application completion evidence")
        require(output.is_file() and 0 < output.stat().st_size <= 16 * 1024 * 1024,
                "missing CAD application readback")
        require(sha(source) == before, "CAD application modified source")
        version = next((line.strip() for line in decoded.splitlines()
                        if "Version Number:" in line), None)
        require(version, "missing CAD application version")
        return {"input_sha256": before, "readback_sha256": sha(output),
                "application_sha256": sha(exe), "application_version": version,
                "application_exit": result.returncode, "log_sha256": sha(log)}

def mandatory(case, source, dwg, decoder, decoder_sha, pin, exe, work):
    """Both separate decoding and actual CAD import must succeed for this fixture.
    This is a fixture QA gate, never a complete security/fidelity/release gate.
    """
    require(work.is_dir(), "missing isolated output directory")
    identity = sha(dwg)
    decoded = independent_decode(case, source, dwg, decoder, decoder_sha, pin, work)
    cad_output, cad_log = work / (case + "-acad.dxf"), work / (case + "-acad.log")
    cad = acad_readback(dwg, exe, cad_output, cad_log)
    verified = check(case, cad_output)
    require(decoded["dwg_sha256"] == identity == cad["input_sha256"] == sha(dwg),
            "DWG identity mismatch")
    return {"status": "both-fixture-readbacks-match", "case": case, "dwg_sha256": identity,
            "decoder": decoded, "cad_application": {**cad, **verified},
            "release": "blocked-until-all-other-gates-and-provenance-reviewed"}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("readback")
    for name in ("source", "exe", "output", "log"):
        r.add_argument(name, type=Path)
    m = sub.add_parser("mandatory")
    m.add_argument("case", choices=CASES)
    for name in ("source", "dwg", "decoder", "exe", "work"):
        m.add_argument(name, type=Path)
    m.add_argument("--decoder-sha", required=True)
    m.add_argument("--build-pin", required=True)
    a = p.parse_args()
    if a.mode == "readback":
        print(json.dumps(acad_readback(a.source, a.exe, a.output, a.log)))
    else:
        print(json.dumps(mandatory(a.case, a.source, a.dwg, a.decoder, a.decoder_sha,
                                   a.build_pin, a.exe, a.work)))

if __name__ == "__main__":
    main()
