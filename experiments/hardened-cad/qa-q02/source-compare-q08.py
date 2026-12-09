# SPDX-License-Identifier: GPL-3.0-or-later
"""Record exact source blobs and bridge declaration excerpts; no compilation."""
import importlib.util
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("prep", HERE / "prepare-q08.py")
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)
PATHS = ("include/dwg.h", "src/bits.h", "src/out_dxf.h", "src/dwg.c",
         "src/decode.c", "src/classes.inc", "src/out_dxf.c", "src/geom.c",
         "src/dwg.spec", "configure.ac", "COPYING", ".gitmodules")
PATTERNS = re.compile(r"\b(?:dwg_read_file|dxf_read_file|dwg_write_file|dwg_free|dwg_write_dxf|DWG_ERR_UNHANDLEDCLASS|DWG_ERR_NOTYETSUPPORTED|DWG_ERR_IOERROR|R_2000|Bit_Chain|from_version)\b")
API_HEADERS = ("include/dwg.h", "src/bits.h", "src/out_dxf.h")

def main():
    dest = prep.LOCAL / "q08-source-inspection"
    dest.mkdir()
    evidence = {}
    for label, repo, pin in (("control", prep.FORK, prep.PIN),
                            ("candidate", prep.UPSTREAM, prep.CANDIDATE)):
        directory = dest / label
        directory.mkdir()
        files = {}
        for path in PATHS:
            raw = prep.fetch(repo, pin, path, 4 * 1024 * 1024)
            target = directory / path
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(raw)
            item = {"sha256": prep.digest(raw), "git_blob": prep.trace.blob(raw), "bytes": len(raw)}
            if path in API_HEADERS:
                lines = raw.decode("utf-8", errors="replace").splitlines()
                item["declaration_leads"] = [
                    {"line": i + 1, "text": line.strip()}
                    for i, line in enumerate(lines) if PATTERNS.search(line)
                ]
            files[path] = item
        evidence[label] = {"repo": repo, "pin": pin, "files": files}
    (dest / "source-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    for path in PATHS:
        a, b = (evidence[label]["files"][path] for label in ("control", "candidate"))
        print(path, a["git_blob"], b["git_blob"], "identical" if a["git_blob"] == b["git_blob"] else "different")
    for label in evidence:
        print(label)
        for path in API_HEADERS:
            for item in evidence[label]["files"][path]["declaration_leads"]:
                if re.search(r"\b(?:dwg_read_file|dxf_read_file|dwg_write_file|dwg_free|dwg_write_dxf|DWG_ERR_UNHANDLEDCLASS|DWG_ERR_NOTYETSUPPORTED|DWG_ERR_IOERROR)\b", item["text"]):
                    print(path, item["line"], item["text"])

if __name__ == "__main__":
    main()
