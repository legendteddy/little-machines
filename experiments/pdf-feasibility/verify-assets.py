# SPDX-License-Identifier: GPL-3.0-or-later
"""Draft for the protected PDF gate. Read-only: does not deploy anything."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError("Verification requires the canonical URL, not a redirect.")

def compare(origin, candidate, source_map, loopback=False):
    url = urlsplit(origin)
    if url.netloc != "little-machines-651.pages.dev" and not (
        loopback and url.hostname == "127.0.0.1" and url.port and url.scheme == "http"
    ):
        raise ValueError("Not a reviewed verification origin.")
    if (url.scheme != "https" and not loopback) or url.path not in ("","/") or url.query or url.fragment:
        raise ValueError("Supply the canonical HTTPS origin with no path, query or fragment.")
    origin = origin.rstrip("/")
    assets = candidate / "converter" / "pdf-pages"
    for name in ("qpdf-core.wasm","pdf.min.mjs","pdf.worker.min.mjs","engine.worker.js","thumbnail.worker.mjs"):
        if not (assets / name).is_file():
            raise ValueError(f"Missing required local artifact: {name}")
    opener = build_opener(NoRedirect())
    for f in sorted(assets.iterdir()):
        private_loader = f.name == "prototype-assets.worker.js"
        local = f.read_bytes()
        target = origin + "/converter/pdf-pages/" + ("" if f.name == "index.html" else f.name)
        request = Request(target, headers={"Accept-Encoding":"identity","Cache-Control":"no-cache"})
        with opener.open(request, timeout=20) as result:
            if result.status != 200 or result.headers.get("X-Content-Type-Options","").lower() != "nosniff":
                raise ValueError(f"Invalid HTTPS policy: {target}")
            if f.suffix == ".wasm" and result.headers.get_content_type() != "application/wasm":
                raise ValueError("Wrong Wasm MIME")
            if len(result.headers.get_all("Content-Security-Policy") or []) != 1:
                raise ValueError("Expected exactly one content security policy.")
            directives = {}
            for part in result.headers.get("Content-Security-Policy","").split(";"):
                tokens = part.split()
                if tokens:
                    if tokens[0] in directives:
                        raise ValueError("Ambiguous duplicate content policy")
                    directives[tokens[0]] = set(tokens[1:])
            connection = {"'self'"} if private_loader else {"'none'"}
            if (directives.get("connect-src") != connection or directives.get("object-src") != {"'none'"} or
                directives.get("worker-src") != {"'self'"} or directives.get("default-src") != {"'none'"} or
                directives.get("script-src") != {"'self'", "'wasm-unsafe-eval'"} or
                directives.get("style-src") != {"'self'"} or directives.get("img-src") != {"blob:"} or
                directives.get("base-uri") != {"'none'"} or directives.get("form-action") != {"'none'"}):
                raise ValueError(f"Weakened PDF asset policy: {f.name}")
            actual = result.read(len(local)+1)
        if local != actual:
            raise ValueError(f"Deployed bytes differ: {f.name}")
        print(f"PDF asset {f.name} {len(local)} {sha256(local).hexdigest()}")

    # Source entries are specified by the build review rather than guessed by filename.
    # Compare actual source package bytes and require valid CRCs for all of its entries.
    if source_map:
        for relative in source_map:
            f = candidate / relative
            if f.suffix != ".zip" or relative.startswith("/") or ".." in Path(relative).parts:
                raise ValueError("Invalid source archive path")
            with ZipFile(f) as archive:
                if archive.testzip() is not None:
                    raise ValueError(f"Failed source-package integrity: {relative}")
            expected = f.read_bytes()
            with opener.open(Request(origin + "/" + relative,headers={"Accept-Encoding":"identity"}),timeout=20) as response:
                if response.read(len(expected)+1) != expected:
                    raise ValueError(f"Corresponding source differs: {relative}")
    elif not loopback:
        raise ValueError("No reviewed corresponding-source downloads supplied; fail closed.")

if __name__ == "__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("origin")
    p.add_argument("candidate",type=Path)
    p.add_argument("--source", action="append", default=[])
    p.add_argument("--loopback", action="store_true")
    a=p.parse_args()
    compare(a.origin,a.candidate,a.source,a.loopback)
