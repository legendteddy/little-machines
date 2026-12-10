# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify the opt-in PDF entry point using the real built converter HTML."""
import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import subprocess
from pathlib import Path
import tempfile
from threading import Thread, Event
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from pypdf import PdfWriter
import fitz
from smoke import check_prototype, fixture, PROBE
from wasm_memory import limits as wasm_limits

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("preview", HERE / "local-preview.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
policy_spec = importlib.util.spec_from_file_location("verify_assets", HERE / "verify-assets.py")
verify_assets = importlib.util.module_from_spec(policy_spec)
policy_spec.loader.exec_module(verify_assets)

def make_fixtures(sources):
    fixture(sources)
    with fitz.open(sources / "mupdf.pdf") as annotated:
        annotated[0].add_text_annot((100,100),"Synthetic review note")
        annotated.save(sources / "annotated.pdf")
    encrypted = PdfWriter(clone_from=sources / "mupdf.pdf")
    encrypted.encrypt("test fixture")
    encrypted.write(sources / "encrypted.pdf")
    (sources / "bad.pdf").write_bytes(b"%PDF-1.7\nTest without PDF structure\n")
    over = PdfWriter()
    for _ in range(101):
        over.add_blank_page(12,12)
    over.write(sources / "too-many-pages.pdf")
    large = PdfWriter()
    large.add_blank_page(12,12)
    large.add_metadata({"/Title": '"' * (2*1024*1024+100)})
    large.write(sources / "large-index.pdf")

def test(engine, renderer, executable, screens, probe=False, site_override=None, axe=None):
    if probe:
        preview.HASHES.update(PROBE)
    with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
        root = Path(d)
        site, sources = site_override or root / "site", root / "fixtures"
        sources.mkdir()
        make_fixtures(sources)
        if not site_override:
            preview.assemble(site, engine, renderer)
        policies = {}
        route = None
        for line in (site / "_headers").read_text(encoding="ascii").splitlines():
            if line.startswith("/"):
                route = line
            elif line.strip().startswith("Content-Security-Policy:"):
                policies[route] = line.split(":",1)[1].strip()
        engine_gate = Event()
        engine_gate.set()
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=site, **kw)
            def do_GET(self):
                self.route = urlsplit(self.path).path
                if self.route not in policies:
                    return self.send_error(404)
                if self.route.endswith("/qpdf-core.wasm"):
                    engine_gate.wait(5)
                try:
                    super().do_GET()
                except (BrokenPipeError, ConnectionResetError):
                    pass
            def end_headers(self):
                if self.route in policies:
                    self.send_header("Content-Security-Policy", policies[self.route])
                    self.send_header("X-Content-Type-Options","nosniff")
                super().end_headers()
            def log_message(self,*_):
                pass
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=HERE,text=True).strip() if site_override else None
                verify_assets.compare(base, site, loopback=True, revision=revision)
                with pw.chromium.launch(executable_path=executable) as browser:
                    page = browser.new_page()
                    requested = []
                    page.on("request",lambda req: requested.append(req.url))
                    page.goto(base + "/converter/")
                    assert all("/pdf-pages/" not in u for u in requested)
                    page.get_by_role("link", name="PDF pages").click()
                    expect(page.get_by_role("heading", name="PDF pages")).to_be_visible()
                    assert page.url == base + "/converter/pdf-pages/"
                    expect(page.get_by_role("link", name="File Converter")).to_have_attribute("href","../")
                    print("Integrated converter route:", check_prototype(browser, page.url.rstrip("/"),
                            sources, engine_gate, screens, route="", axe=axe))
                    from stress import qualify
                    measurements=qualify(browser,base+"/converter/pdf-pages/",sources,wasm_limits(site/"converter/pdf-pages/qpdf-core.wasm")[1]//(1024*1024))
                    print("PDF resource evidence:",json.dumps(measurements))
                    if screens:
                        (screens/"resource.json").write_text(json.dumps(measurements,indent=2)+"\n")
            finally:
                server.shutdown()

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", type=Path, required=True)
    p.add_argument("--renderer", type=Path, required=True)
    p.add_argument("--executable")
    p.add_argument("--vendor-probe", action="store_true")
    p.add_argument("--screenshots",type=Path)
    p.add_argument("--site",type=Path)
    p.add_argument("--axe",type=Path)
    a=p.parse_args()
    test(a.engine,a.renderer,a.executable,a.screenshots,a.vendor_probe,a.site,a.axe)
