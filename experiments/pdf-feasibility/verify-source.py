# SPDX-License-Identifier: GPL-3.0-or-later
"""Independently walk the release packages and verify exact source completeness."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import runpy
import subprocess
import tarfile
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PIN = runpy.run_path(str(HERE/"pdf-sources.py"))
REPO = HERE.parents[1]

def identity(path):
    with path.open("rb") as s:
        return {"bytes":path.stat().st_size,"sha256":hashlib.file_digest(s,"sha256").hexdigest()}

def verify(site, expected):
    directory = site/"licenses"
    asset_dir = site/"converter/pdf-pages"
    manifest = json.loads((directory/PIN["OVERRIDE"]).read_text())
    if manifest["schema"] != 1 or manifest["candidate"] != expected:
        raise ValueError("Candidate identity mismatch")
    if f"Exact source commit: {expected}" not in (directory/"BUILD-SOURCE.txt").read_text().splitlines():
        raise ValueError("Mismatch in overall corresponding-source commit")
    if set(manifest["assets"]) != PIN["APP_FILES"] or set(manifest["assets"]) != {p.name for p in asset_dir.iterdir()}:
        raise ValueError("Incomplete or unexpected PDF asset manifest")
    if {name:identity(asset_dir/name) for name in manifest["assets"]} != manifest["assets"]:
        raise ValueError("PDF asset bytes differ")
    inv = json.loads((directory/PIN["INDEX"]).read_text())
    if inv.keys() != PIN["SOURCES"].keys():
        raise ValueError("Incomplete upstream source inventory")
    source = {PIN["PROJECT"],PIN["INDEX"],PIN["NOTICE"]}
    for component, row in inv.items():
        url,pinned,size,license,_ = PIN["SOURCES"][component]
        if (row["upstream"],row["upstream_sha256"],row["upstream_bytes"],row["licence"]) != (url,pinned,size,license):
            raise ValueError("Unreviewed upstream identity")
        expected_hash = PIN["PDFJS_PUBLISHED_SHA"] if component == "pdfjs" else pinned
        digest = hashlib.sha256()
        length = 0
        with tempfile.TemporaryFile() as assembled:
            part_count = (row["bytes"] + PIN["PART"] - 1) // PIN["PART"]
            if len(row["parts"]) != part_count or not 1 <= part_count <= 8:
                raise ValueError("Missing or excessive source archive parts")
            for index, part in enumerate(row["parts"],1):
                name = f"pdf-{component}-source-{index:02}.zip"
                entry = f"{component}{'.tar' if component == 'pdfjs' else '.tar.gz'}.part{index:02}"
                if (part["name"],part["entry"]) != (name,entry):
                    raise ValueError("Unexpected source archive part")
                f = directory/name
                source.add(name)
                if identity(f) != {"bytes":part["bytes"],"sha256":part["sha256"]} or f.stat().st_size >= 24*1024*1024:
                    raise ValueError("Bad archive identity or host size limit")
                with ZipFile(f) as z:
                    if z.namelist() != [entry] or z.testzip() is not None:
                        raise ValueError("Unexpected source archive contents")
                    payload=z.read(entry)
                    length += len(payload)
                    digest.update(payload)
                    assembled.write(payload)
            if length != row["bytes"] or digest.hexdigest() != expected_hash or row["sha256"] != expected_hash:
                raise ValueError("Reassembled source differs")
            if component == "pdfjs":
                assembled.seek(0)
                with tarfile.open(fileobj=assembled,mode="r:") as t:
                    names = set(t.getnames())
                    if not {"LICENSE","gulpfile.mjs","package-lock.json","src/display/api.js","src/core/worker.js"} <= names:
                        raise ValueError("Missing PDF.js preferred form")
                    if any(n.lower().endswith(".pdf") for n in names):
                        raise ValueError("PDF fixture included in corresponding source")
    if set(manifest["source"]) != source or {name:identity(directory/name) for name in source} != manifest["source"]:
        raise ValueError("Incomplete corresponding-source manifest")
    original = subprocess.check_output(["git","ls-tree","-r","--name-only",expected,"experiments/pdf-feasibility"],cwd=REPO,text=True)
    originals = set(original.splitlines()) | {"LICENSE","experiments/product-preview/build.py",
        "experiments/product-preview/release_sources.py","experiments/product-preview/deploy.py",
        ".github/workflows/product-preview.yml",".github/workflows/cloudflare-preview.yml"}
    with ZipFile(directory/PIN["PROJECT"]) as z:
        files = {n for n in z.namelist() if not n.endswith("/")}
        if files != originals or z.testzip() is not None:
            raise ValueError("Missing in-house preferred form")
        for name in files:
            if ".." in PurePosixPath(name).parts:
                raise ValueError("Unexpected source path")
            if z.read(name) != subprocess.check_output(["git","show",expected+":"+name],cwd=REPO):
                raise ValueError(f"Source file does not match exact candidate: {name}")
    notice=(directory/PIN["NOTICE"]).read_text()
    if any("===== "+name+" / " not in notice for name in inv):
        raise ValueError("Incomplete notice groups")
    print(f"Verified PDF corresponding source, exact commit {expected}, {len(source)} manifest entries.")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("site",type=Path)
    p.add_argument("candidate")
    a=p.parse_args()
    verify(a.site,a.candidate)
