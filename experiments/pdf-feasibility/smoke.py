# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic QPDF feasibility measurements; not a release gate or user entry point."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tempfile
from threading import Event, Thread
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

import fitz
from PIL import Image, ImageDraw
from playwright.sync_api import expect, sync_playwright
from fontTools import subset
from fontTools.ttLib import TTFont
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.colors import Color

PROBE = {
    "qpdf-core.js": "8feb5a82110e531b736869491471ac634a0016961077c9105048a88b6e7d94e0",
    "qpdf-core.wasm": "9d44c99cc46f95f8f6aac5d5a370123218ad534f9ad4d656aae87e679785b40d",
}
CAPPED = {
    "qpdf-core.js": "8d9642cbfea29e0c25aa3864b028fc9198f6af644352cf39b610ebcbc0a1f1b4",
    "qpdf-core.wasm": "9c69abbe63bf8cb8d257220e0ca43cfe38537806f839ddc71714f986fef31bfb",
}
RENDERER = {
    "pdf.min.mjs": "522ad2c83bc8a0010e7f0cc60d0892b77c8d2bf2c9702dc12288311d94270f42",
    "pdf.worker.min.mjs": "b4c8353ded0d88d2e2009574a29eb4e0c3ff7e942ecdf51ef5f71566a9667f31",
}
BROWSERS = {"chromium": ("chromium", None), "chrome": ("chromium", "chrome"),
            "edge": ("chromium", "msedge"), "firefox": ("firefox", None),
            "webkit": ("webkit", None)}
POLICY = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; img-src blob:; style-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"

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

def check_prototype(browser, base, root, engine_gate, screenshot_dir=None, route="prototype.html", axe=None):
    page = browser.new_page(accept_downloads=True, viewport={"width": 1280, "height": 800})
    requested = []
    page.on("request", lambda request: requested.append((request.method, request.url)))
    page.goto(base + "/" + route)
    assert page.locator("body").evaluate("(el) => getComputedStyle(el).marginTop") == "0px"
    chooser, banner = page.locator("#files"), page.get_by_role("status")
    chooser.set_input_files(root / "mupdf.pdf")
    expect(banner).to_have_text("PDF review ready.", timeout=13000)
    page.locator("#pages").fill("2,1,3")
    expect(page.locator("#page-count")).to_have_text("3 pages in output")
    page.get_by_role("button",name="Preview first output page").click()
    expect(banner).to_have_text("Page preview ready.", timeout=13000)
    thumb = page.get_by_alt_text("First output page preview")
    expect(thumb).to_be_visible()
    assert thumb.evaluate("(img) => [img.naturalWidth,img.naturalHeight]") == [227,360]
    pixels = Image.open(io.BytesIO(thumb.screenshot())).convert("RGB")
    assert any(g > 125 and b < 90 for _,g,b in pixels.getdata()), "Missing colored vector in preview"
    page.get_by_role("button",name="Create PDF").click()
    expect(banner).to_have_text("PDF ready to download.", timeout=13000)
    with page.expect_download() as down:
        page.get_by_role("link", name="Download PDF").click()
    extraction = assert_result(root, down.value.path().read_bytes(),
                               [("mupdf.pdf", i) for i in [1, 0, 2]])
    chooser.set_input_files([root / "mupdf.pdf", root / "reportlab.pdf"])
    expect(banner).to_have_text("PDF review ready.", timeout=13000)
    page.get_by_role("button", name="Move up: reportlab.pdf").press("Enter")
    expect(page.locator("#documents > li").first).to_contain_text("reportlab.pdf")
    expect(page.locator("#page-count")).to_have_text("5 pages in output")
    page.get_by_role("button",name="Create PDF").click()
    expect(banner).to_have_text("PDF ready to download.", timeout=13000)
    with page.expect_download() as down:
        page.get_by_role("link", name="Download PDF").click()
    merge = assert_result(root, down.value.path().read_bytes(),
                          [("reportlab.pdf", i) for i in [0, 1]] + [("mupdf.pdf", i) for i in [0, 1, 2]])
    if screenshot_dir:
        page.get_by_role("button",name="Preview first output page").click()
        expect(banner).to_have_text("Page preview ready.", timeout=13000)
        page.get_by_alt_text("First output page preview").wait_for()
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        page.get_by_text("Page size and rotation").click()
        for label, width in (("desktop", 1280), ("tablet", 768), ("mobile", 390)):
            page.set_viewport_size({"width": width, "height": 800})
            assert page.evaluate("window.innerWidth") == width
            assert page.evaluate("document.documentElement.scrollWidth") == width
            page.screenshot(path=screenshot_dir / ("pdf-prototype-" + label + ".png"), full_page=True)
            if axe:
                if not page.evaluate("typeof axe !== 'undefined'"):
                    page.evaluate(axe.read_text(encoding="utf-8"))
                result = page.evaluate("""async()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});return {passes:r.passes.length,violations:r.violations.map(v=>[v.id,v.nodes.map(n=>n.target)]),incomplete:r.incomplete.map(v=>v.id)}}""")
                assert not result["violations"], result
                (screenshot_dir / ("accessibility-" + label + ".json")).write_text(json.dumps(result,indent=2)+"\n")
    for name, expected in (("annotated.pdf", "unsupported"), ("encrypted.pdf", "encrypted"),
                           ("bad.pdf", "damaged"), ("too-many-pages.pdf", "page count"),
                           ("large-index.pdf", "limit")):
        chooser.set_input_files(root / name)
        expect(banner).to_contain_text(expected, timeout=13000, ignore_case=True)
        expect(page.get_by_role("link",name="Download PDF")).to_be_hidden()
    chooser.set_input_files({"name": "oversized.pdf", "mimeType": "application/pdf", "buffer": b"0" * (4 * 1024 * 1024 + 1)})
    expect(banner).to_contain_text("size and file limits")
    expect(page.get_by_role("link", name="Download PDF")).to_be_hidden()
    # Hold the asset request, then cancel the actual job and retry from a fresh selection.
    if engine_gate is not None:
        engine_gate.clear()
        try:
            chooser.set_input_files(root / "reportlab.pdf")
            page.get_by_role("button",name="Cancel").click()
            expect(banner).to_have_text("Cancelled. The original files were not changed.")
        finally:
            engine_gate.set()
        chooser.set_input_files(root / "reportlab.pdf")
        expect(banner).to_have_text("PDF review ready.", timeout=13000)
    static = [route, "prototype.css", "prototype.mjs", "contract.mjs",
              "prototype-assets.worker.js", "qpdf-core.wasm", "engine.worker.js", "qpdf-core.js",
              "thumbnail.worker.mjs", *RENDERER]
    assert all(method == "GET" and url in {base + "/" + name for name in static}
               for method, url in requested if not url.startswith("blob:")), requested
    page.close()
    return {"extract": len(extraction), "merge": len(merge), "annotationRejected": True, "assetOnlyRequests": True, "cancelAndRetry": engine_gate is not None, "inputLimitRejected": True, "structuralIndexLimitRejected": True, "offscreenThumbnail": True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine", type=Path)
    p.add_argument("--matrix", nargs="+", choices=BROWSERS, default=["chromium"])
    p.add_argument("--renderer", type=Path, required=True)
    p.add_argument("--executable")
    p.add_argument("--vendor-probe", action="store_true", help="Local-only comparison with the 512 MiB first feasibility build")
    p.add_argument("--evidence", type=Path)
    p.add_argument("--screenshots", type=Path)
    args = p.parse_args()
    evidence = {}
    with tempfile.TemporaryDirectory() as d, sync_playwright() as playwright:
        root = Path(d)
        for n, sha in (PROBE if args.vendor_probe else CAPPED).items():
            data = (args.engine / n).read_bytes()
            assert hashlib.sha256(data).hexdigest() == sha, n
            (root / n).write_bytes(data)
        for n, sha in RENDERER.items():
            data = (args.renderer / n).read_bytes()
            assert hashlib.sha256(data).hexdigest() == sha, n
            (root / n).write_bytes(data)
        fixture(root)
        with fitz.open(root / "mupdf.pdf") as annotated:
            annotated[0].add_text_annot((100, 100), "Synthetic review note")
            annotated.save(root / "annotated.pdf")
        encrypted = PdfWriter(clone_from=root / "mupdf.pdf")
        encrypted.encrypt("test fixture")
        encrypted.write(root / "encrypted.pdf")
        (root / "bad.pdf").write_bytes(b"%PDF-1.7\nThis synthetic file has no PDF structure.\n")
        page_count = PdfWriter()
        for _ in range(101):
            page_count.add_blank_page(12, 12)
        page_count.write(root / "too-many-pages.pdf")
        large_index = PdfWriter()
        large_index.add_blank_page(12, 12)
        large_index.add_metadata({"/Title": '"' * (2 * 1024 * 1024 + 100)})
        large_index.write(root / "large-index.pdf")
        for name in ("smoke.html", "smoke.mjs", "smoke.worker.js", "prototype.html", "prototype.css",
                     "prototype.mjs", "prototype-assets.worker.js", "engine.worker.js", "contract.mjs", "thumbnail.worker.mjs"):
            (root / name).write_bytes(Path(__file__).with_name(name).read_bytes())
        engine_gate = Event()
        engine_gate.set()
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=root, **kw)
            def do_GET(self):
                if self.path == "/qpdf-core.wasm":
                    engine_gate.wait(5)
                try:
                    super().do_GET()
                except (BrokenPipeError, ConnectionResetError):
                    pass
            def end_headers(self):
                # Only the synthetic fixture loader can fetch; the QPDF worker never can.
                policy = POLICY.replace("connect-src 'none'", "connect-src 'self'") if self.path in ("/smoke.html", "/prototype-assets.worker.js") else POLICY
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
                        observations["prototype"] = check_prototype(browser, f"http://127.0.0.1:{server.server_port}", root, engine_gate, args.screenshots if target == "chromium" else None)
                        evidence[target] = observations
                        print(target, json.dumps(observations, ensure_ascii=False), flush=True)
            finally:
                server.shutdown()
    if args.evidence:
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
