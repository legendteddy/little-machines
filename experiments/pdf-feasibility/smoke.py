# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic QPDF feasibility measurements; not a release gate or user entry point."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tempfile
from threading import Thread
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

import fitz
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from fontTools import subset
from fontTools.ttLib import TTFont
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from reportlab.lib.colors import Color

EXPECTED = {
    "qpdf-core.js": "8feb5a82110e531b736869491471ac634a0016961077c9105048a88b6e7d94e0",
    "qpdf-core.wasm": "9d44c99cc46f95f8f6aac5d5a370123218ad534f9ad4d656aae87e679785b40d",
}
BROWSERS = {"chromium": ("chromium", None), "chrome": ("chromium", "chrome"),
            "edge": ("chromium", "msedge"), "firefox": ("firefox", None),
            "webkit": ("webkit", None)}
POLICY = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"

def fixture(root):
    # PyMuPDF, with compressed objects, embedded CJK font, scan-like bitmap,
    # and a deliberately rotated CropBox smaller than its MediaBox.
    font = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if font.is_file():
        selected = TTFont(font, fontNumber=2)
        shrink = subset.Subsetter()
        shrink.populate(text="中文頁面")
        shrink.subset(selected)
        font = root / "cjk-test.otf"
        selected.save(font)
    doc = fitz.open()
    for i, (w, h) in enumerate([(300, 400), (480, 300), (250, 250)], 1):
        p = doc.new_page(width=w, height=h)
        if i != 3:
            p.insert_text((36, 55), f"MuPDF original page {i}")
            p.draw_rect(fitz.Rect(40, 100, 190, 180), color=(.1, .6, .3), fill=(.8, .9, .2))
        if i == 1:
            if font.is_file():
                p.insert_font(fontname="CJK", fontfile=str(font))
                p.insert_text((36, 85), "中文頁面", fontname="CJK")
            else:
                p.insert_text((36, 85), "中文頁面", fontname="china-t")
        if i == 2:
            p.set_cropbox(fitz.Rect(20, 10, 450, 280))
            p.set_rotation(90)
        if i == 3:
            canvas_img = Image.new("RGB", (180, 120), "white")
            ImageDraw.Draw(canvas_img).text((15, 15), "Scan-like bitmap", fill="black")
            encoded = io.BytesIO()
            canvas_img.save(encoded, format="PNG")
            p.insert_image(fitz.Rect(20, 20, 230, 160), stream=encoded.getvalue())
    doc.save(root / "mupdf.pdf", garbage=4, deflate=True, use_objstms=1)
    doc.close()
    c = canvas.Canvas(str(root / "reportlab.pdf"), pagesize=(380, 240), invariant=1)
    c.drawString(36, 36, "ReportLab first page")
    c.setFillColor(Color(.3, .3, .85, alpha=.5))
    c.rect(40, 40, 100, 100, fill=1)
    c.showPage()
    c.setPageSize((300, 500))
    c.drawString(40, 40, "ReportLab second page")
    c.save()

def assert_result(root, data, selection):
    reread = PdfReader(io.BytesIO(data), strict=True)
    assert len(reread.pages) == len(selection)
    evidence = []
    with fitz.open(stream=data, filetype="pdf") as out:
        for i, (name, index) in enumerate(selection):
            with fitz.open(root / name) as source:
                a, b = out[i], source[index]
                assert tuple(a.mediabox) == tuple(b.mediabox)
                assert tuple(a.cropbox) == tuple(b.cropbox)
                assert a.rotation == b.rotation
                assert a.get_text() == b.get_text()
                assert len(a.get_fonts()) == len(b.get_fonts())
                assert len(a.get_images()) == len(b.get_images())
                px, py = a.get_pixmap(alpha=True), b.get_pixmap(alpha=True)
                assert (px.width, px.height, px.samples) == (py.width, py.height, py.samples)
                evidence.append({"source": f"{name}:{index + 1}", "rotation": a.rotation,
                                 "text": a.get_text().strip(), "fonts": len(a.get_fonts()),
                                 "images": len(a.get_images()), "rgba_sha256": hashlib.sha256(px.samples).hexdigest()})
    return evidence

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine", type=Path)
    p.add_argument("--matrix", nargs="+", choices=BROWSERS, default=["chromium"])
    p.add_argument("--executable")
    p.add_argument("--evidence", type=Path)
    args = p.parse_args()
    evidence = {}
    with tempfile.TemporaryDirectory() as d, sync_playwright() as playwright:
        root = Path(d)
        for n, sha in EXPECTED.items():
            data = (args.engine / n).read_bytes()
            assert hashlib.sha256(data).hexdigest() == sha, n
            (root / n).write_bytes(data)
        fixture(root)
        for name in ("smoke.html", "smoke.mjs", "smoke.worker.js"):
            (root / name).write_bytes(Path(__file__).with_name(name).read_bytes())
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=root, **kw)
            def end_headers(self):
                # Only the synthetic fixture loader can fetch; the QPDF worker never can.
                policy = POLICY.replace("connect-src 'none'", "connect-src 'self'") if self.path == "/smoke.html" else POLICY
                self.send_header("Content-Security-Policy", policy)
                self.send_header("X-Content-Type-Options", "nosniff")
                super().end_headers()
            def log_message(self, *_):
                pass
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                for target in args.matrix:
                    engine, channel = BROWSERS[target]
                    with getattr(playwright, engine).launch(channel=channel, executable_path=args.executable) as browser:
                        page = browser.new_page(accept_downloads=True)
                        page.on("console", lambda line: print(line.text, flush=True))
                        page.on("pageerror", lambda error: print(error, flush=True))
                        page.goto(f"http://127.0.0.1:{server.server_port}/smoke.html")
                        observations = {"browser": browser.version, "operations": {}}
                        for operation, selection in {
                            "extract": [("mupdf.pdf", 1), ("mupdf.pdf", 0), ("mupdf.pdf", 2)],
                            "merge": [("reportlab.pdf", 0), ("reportlab.pdf", 1), ("mupdf.pdf", 0), ("mupdf.pdf", 1), ("mupdf.pdf", 2)]
                        }.items():
                            page.locator("#operation").select_option(operation)
                            with page.expect_download(timeout=20000) as pending:
                                page.get_by_role("button", name="Run feasibility check").click()
                                page.locator("#result:not(:empty)").wait_for(timeout=11000)
                                line = page.locator("#result").inner_text()
                                assert line.startswith("{"), line
                            download = pending.value
                            data = download.path().read_bytes()
                            timings = json.loads(page.locator("#result").inner_text())
                            assert timings["blockedWorkerFetch"] is True
                            observations["operations"][operation] = {"bytes": len(data), **timings, "pages": assert_result(root, data, selection)}
                        evidence[target] = observations
                        print(target, json.dumps(observations, ensure_ascii=False), flush=True)
            finally:
                server.shutdown()
    if args.evidence:
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
