# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage the exact redistribution source; no publication."""
import hashlib
import html
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = {
    "qpdf": ("https://github.com/qpdf/qpdf/releases/download/v12.4.3/qpdf-12.4.3.tar.gz",
             "c65364f01a47bdbbe3347288fcb47974138192b780827ef815fc677429733563", 19734871,
             "Apache-2.0", ["LICENSE.txt", "NOTICE.md"]),
    "zlib": ("https://github.com/madler/zlib/archive/refs/tags/v1.3.2.tar.gz",
             "b99a0b86c0ba9360ec7e78c4f1e43b1cbdf1e6936c8fa0f6835c0cd694a495a1", 1566911,
             "Zlib", ["LICENSE"]),
    "jpeg": ("https://storage.googleapis.com/webassembly/emscripten-ports/jpegsrc.v9f.tar.gz",
             "04705c110cb2469caa79fb71fba3d7bf834914706e9641a4589485c1f832565b", 1081470,
             "IJG", ["README"]),
    "pdfjs": ("https://codeload.github.com/mozilla/pdf.js/tar.gz/0a4153349dc473ba950fc17941c5ca7eda43c1de",
              "07510cf80f1c6ebaddb59d332e885213cadadc7d0bf10531138904be115d8e6f", 133676238,
              "Apache-2.0", ["LICENSE", "AUTHORS"]),
    "corejs": ("https://registry.npmjs.org/core-js/-/core-js-3.51.0.tgz",
               "2a7abc3121a44b75acdf02b9bdd7408e22633f70f422fc0bd5b9e00abb17bb31", 317056,
               "MIT", ["LICENSE"]),
    "emscripten": ("https://codeload.github.com/emscripten-core/emscripten/tar.gz/aeb67926e7de656da38bc807d83050af93578758",
                   "0ce9586eb7c02a47921bf2a5395f151eed0bf9430c28f84864fac75a7a878dff", 32863764,
                   "MIT and bundled system-library terms", ["LICENSE", "AUTHORS", "system/lib/compiler-rt/LICENSE.TXT",
                   "system/lib/libcxx/LICENSE.TXT", "system/lib/libcxxabi/LICENSE.TXT", "system/lib/libc/musl/COPYRIGHT"]),
}
PART = 20 * 1024 * 1024
PROJECT = "pdf-integration-source.zip"
INDEX = "pdf-source-inventory.json"
NOTICE = "PDF-THIRD-PARTY-NOTICES.txt"
OVERRIDE = "pdf-release-manifest.json"
APP_FILES = {
    "index.html","prototype.css","prototype.mjs","prototype-assets.worker.js","engine.worker.js",
    "contract.mjs","thumbnail.worker.mjs","qpdf-core.js","qpdf-core.wasm","pdf.min.mjs","pdf.worker.min.mjs",
}

def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def file_identity(path):
    return {"bytes":path.stat().st_size, "sha256":digest(path)}

def get_sources(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, sha, size, _, _) in SOURCES.items():
        f = cache / (name + ".tar.gz")
        if not f.exists():
            tmp = f.with_suffix(".part")
            subprocess.run(["curl","-fsSL","--retry","2","--max-time","180","--max-filesize",str(size),url,"-o",str(tmp)],check=True)
            if tmp.stat().st_size != size or digest(tmp) != sha:
                raise ValueError(f"Source identity differs: {name}")
            tmp.rename(f)
        if f.stat().st_size != size or digest(f) != sha:
            raise ValueError(f"Source identity differs: {name}")

def source_notices(source, expected):
    with tarfile.open(source, "r:gz") as t:
        files = {m.name.partition("/")[2]:m for m in t if m.isfile()}
        parts = set(expected)
        if source.name == "pdfjs.tar.gz":
            parts.update(n for n in files if n.startswith("external/") and "/LICENSE" in n)
        for name in sorted(parts):
            m = files[name]
            if m.size > 1024 * 1024:
                raise ValueError("Unexpected licence size")
            with t.extractfile(m) as f:
                yield name, f.read().decode("utf-8", errors="replace")

PDFJS_SOURCE_ROOTS = frozenset("src external web l10n gulpfile.mjs package.json package-lock.json pdfjs.config tsconfig.json LICENSE AUTHORS README.md".split())
PDFJS_PUBLISHED_SHA = "e6d2196ccbb330217f142f4602cb7748e607261e6c46c9556c5cf3575bb09269"

def pdfjs_source(original, destination):
    # Keep preferred-form build/runtime source, not the unrelated PDF test corpus,
    # examples, or browser-extension binaries.
    with tarfile.open(original, "r:gz") as upstream, tarfile.open(destination, "w",format=tarfile.PAX_FORMAT) as selected:
        for m in upstream:
            path = m.name.split("/")
            if len(path) < 2 or path[1] not in PDFJS_SOURCE_ROOTS or not m.isfile():
                continue
            if m.name.lower().endswith(".pdf"):
                continue
            if ".." in path:
                raise ValueError("Unexpected runtime source entry")
            entry = tarfile.TarInfo("/".join(path[1:]))
            entry.mode = 0o644
            entry.size = m.size
            with upstream.extractfile(m) as stream:
                selected.addfile(entry,stream)


def pack(site, cache):
    get_sources(cache)
    dest = site / "licenses"
    commit = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True).strip()
    paths = ["LICENSE", "experiments/pdf-feasibility", "experiments/product-preview/build.py",
             "experiments/product-preview/release_sources.py", "experiments/product-preview/deploy.py",
             ".github/workflows/product-preview.yml",".github/workflows/cloudflare-preview.yml"]
    subprocess.run(["git","archive","--format=zip","--output="+str(dest / PROJECT),commit,*paths], cwd=ROOT,check=True)
    with tarfile.open(cache/"pdfjs.tar.gz","r:gz") as upstream:
        lock_name=next(n for n in upstream.getnames() if n.count("/")==1 and n.endswith("/package-lock.json"))
        with upstream.extractfile(lock_name) as stream:
            locked=json.load(stream)["packages"]["node_modules/core-js"]
    with (cache/"corejs.tar.gz").open("rb") as stream:
        corejs_sha=hashlib.file_digest(stream,"sha512").digest()
    import base64
    if (locked["version"] != "3.51.0" or locked["resolved"] != SOURCES["corejs"][0] or
        locked["integrity"] != "sha512-"+base64.b64encode(corejs_sha).decode("ascii")):
        raise ValueError("Bundled core-js source does not match the renderer lockfile")
    inventory = {}
    notices = []
    for label, (url, sha, size, license, files) in SOURCES.items():
        source = cache / (label + ".tar.gz")
        original = source
        notices += [(label + " / " + name, txt) for name, txt in source_notices(source, files)]
        if label == "pdfjs":
            source = cache / "pdfjs-build-source.tar"
            pdfjs_source(original, source)
            if digest(source) != PDFJS_PUBLISHED_SHA:
                raise ValueError("PDF.js corresponding source selection differed.")
        part_bytes = source.stat().st_size
        parts = []
        with source.open("rb") as stream:
            for index in range((part_bytes+PART-1)//PART):
                payload = stream.read(PART)
                part_name = f"pdf-{label}-source-{index+1:02}.zip"
                entry = zipfile.ZipInfo(f"{label}{'.tar' if label == 'pdfjs' else '.tar.gz'}.part{index+1:02}",date_time=(1980,1,1,0,0,0))
                with zipfile.ZipFile(dest / part_name,"w",compression=zipfile.ZIP_STORED) as archive:
                    archive.writestr(entry,payload)
                parts.append({"name":part_name,"entry":entry.filename,**file_identity(dest / part_name)})
        inventory[label] = {"upstream":url,"upstream_sha256":sha,"upstream_bytes":size,"licence":license,
                            "sha256":digest(source),"bytes":part_bytes,"parts":parts}
    (dest / NOTICE).write_text("Little Machines PDF third-party notices\n\n" + "\n\n".join(
        "===== "+name+" =====\n"+txt for name,txt in notices),encoding="utf-8")
    (dest / INDEX).write_text(json.dumps(inventory,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    source_names = sorted([PROJECT,INDEX,NOTICE,*[p["name"] for v in inventory.values() for p in v["parts"]]])
    assets = site/"converter/pdf-pages"
    if {p.name for p in assets.iterdir()} != APP_FILES:
        raise ValueError("Unexpected PDF runtime asset set")
    manifest = {"schema":1,"candidate":commit,"assets":{p.name:file_identity(p) for p in sorted(assets.iterdir())},
                "source":{n:file_identity(dest/n) for n in source_names}}
    (dest/OVERRIDE).write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    links = "\n".join(f'<li><a href="{html.escape(n)}">{html.escape(n)}</a></li>' for n in [OVERRIDE,*source_names])
    index = dest/"index.html"
    index.write_text(index.read_text().replace("<footer>","<section class=\"panel\"><h2>PDF utilities source</h2>"
        "<p>Unzip the numbered source parts and concatenate each component’s parts in numerical order. "
        "The inventory records exact upstream hashes and URLs.</p><ul>"+links+"</ul></section><footer>"),encoding="utf-8")
    with (dest/"BUILD-SOURCE.txt").open("a",encoding="utf-8") as out:
        out.write("\nPDF utilities: see pdf-release-manifest.json, pdf-source-inventory.json, PDF-THIRD-PARTY-NOTICES.txt "
                  "and pdf-integration-source.zip. The QPDF build uses the pinned container and build-capped.sh; "
                  "the exact PDF.js distribution assets are pulled by the SHA-256-pinned workflow.\n")
