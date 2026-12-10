# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the actual assembled static site, not a separate UI prototype."""
import argparse
import time
import base64
import hashlib
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys
import ezdxf
from playwright.sync_api import sync_playwright,expect
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cad-reuse"))
from lab_server import CSP

LIVE_HEADERS={
    "User-Agent":"LittleMachines-Preview-Verification/1.0 (+https://github.com/legendteddy/little-machines)",
    "Accept-Encoding":"identity",
    "Cache-Control":"no-cache",
}

def require_exact_sweep(scan,pause=time.sleep):
    """Retry exact-asset availability/byte mismatches; require a whole clean sweep."""
    for attempt in range(1,4):
        mismatches=scan()
        if not mismatches:
            print("LIVE ASSET SWEEP PASSED "+str(attempt),flush=True)
            return
        if attempt==3:
            raise AssertionError(("Persistent live asset mismatch",mismatches))
        print("LIVE ASSET SWEEP RETRY "+str(attempt),flush=True)
        pause(8*attempt)

def open_expected_asset(path, request):
    """Only a missing expected path can represent an edge not yet updated."""
    try:
        return request()
    except HTTPError as error:
        ray=error.headers.get("CF-Ray")
        if error.code == 404:
            print("LIVE ASSET MISSING "+json.dumps({"path":path,"http":404,"cf_ray":ray}),flush=True)
            return None
        raise AssertionError((path,error.code,ray)) from error

def check_retry_policy():
    # Exercise transient mismatch recovery, persistent failure, and immediate security failure.
    results=iter([["/converter/"],["/licenses/"],[]])
    pauses=[]
    require_exact_sweep(lambda:next(results),pauses.append)
    assert pauses==[8,16]
    attempts=[]
    def persistent():
        attempts.append(True)
        return ["/converter/"]
    try:
        require_exact_sweep(persistent,lambda _:None)
    except AssertionError as error:
        assert error.args[0][0]=="Persistent live asset mismatch"
    else:
        raise AssertionError("Persistent mismatch was accepted")
    assert len(attempts)==3
    def security_failure():
        raise AssertionError("Policy mismatch")
    try:
        require_exact_sweep(security_failure,lambda _: (_ for _ in ()).throw(AssertionError("Unexpected retry")))
    except AssertionError as error:
        assert str(error)=="Policy mismatch"
    else:
        raise AssertionError("Security failure was accepted")
    def probe_asset_status(codes):
        from email.message import Message
        observed=[]
        waits=[]
        path="/converter/pdf-pages/contract.mjs"
        def request():
            code=next(codes)
            observed.append(code)
            if code != 200:
                raise HTTPError(path,code,"synthetic edge response",Message(),None)
            return object()
        require_exact_sweep(lambda: [path] if open_expected_asset(path,request) is None else [],waits.append)
        return observed,waits
    assert probe_asset_status(iter((404,404,200))) == ([404,404,200],[8,16])
    for codes,expected in (((404,404,404),"Persistent live asset mismatch"),((403,),403)):
        try:
            probe_asset_status(iter(codes))
        except AssertionError as error:
            assert expected in error.args[0],error
        else:
            raise AssertionError("Unexpected acceptance of missing or forbidden asset.")
    print("LIVE RETRY POLICY SELF-TEST PASSED",flush=True)

def main(root, screenshots=None, axe_path=None, live_url=None, matrix=None):
    check_retry_policy()
    requests=[]
    errors=[]
    tamper_asset=False
    rules={}
    for line in (root/"_headers").read_text(encoding="ascii").splitlines():
        if line.startswith("/"):
            assert line not in rules and "*" not in line,line
            rules[line]={}
            current=rules[line]
        else:
            key,value=line.strip().split(": ",1)
            assert key not in current
            current[key]=value
    expected_paths={"/","/converter/"}|({"/licenses/"} if (root/"licenses/index.html").is_file() else set())|{"/"+p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and p.name!="_headers"}
    if (root/"converter/pdf-pages/index.html").is_file():
        expected_paths.add("/converter/pdf-pages/")
    assert set(rules)==expected_paths
    for path,headers in rules.items():
        assert headers=={"Content-Security-Policy":CSP.replace("connect-src 'none'","connect-src 'self'") if path in ("/cad-reuse/asset-loader.worker.mjs","/converter/pdf-pages/prototype-assets.worker.js") else CSP,"X-Content-Type-Options":"nosniff"},path
    if live_url:
        # Check the public canonical paths, never a cache-busting alternate URL.
        # A deployment can propagate asynchronously; require an entire exact sweep.
        assert live_url=="https://little-machines-651.pages.dev",live_url
        def scan():
            mismatches=[]
            deadline=time.monotonic()+120
            for path,headers in rules.items():
                if path.endswith("/index.html") or path=="/404.html":continue
                rel=path.lstrip("/")
                if path.endswith("/"):rel+="index.html"
                target=root/rel
                expected=target.read_bytes()
                expected_hash=hashlib.sha256(expected).hexdigest()
                remaining=deadline-time.monotonic()
                assert remaining>0,"Live asset scan exceeded its deadline"
                req=Request(live_url+path,headers=LIVE_HEADERS)
                response=open_expected_asset(path,lambda: urlopen(req,timeout=min(30,remaining)))
                if response is None:
                    mismatches.append(path)
                    continue
                with response as res:
                    # Security policies, origin and MIME types always fail immediately.
                    assert res.status==200 and res.geturl()==live_url+path,(path,res.status,res.geturl())
                    for key,value in headers.items():
                        assert res.headers.get(key)==value,(path,key,res.headers.get(key))
                    if target.suffix in (".wasm",".mjs",".js",".css",".html"):
                        allowed={".wasm":("application/wasm",),".mjs":("text/javascript","application/javascript"),".js":("text/javascript","application/javascript"),".css":("text/css",),".html":("text/html",)}[target.suffix]
                        assert res.headers.get_content_type() in allowed,(path,res.headers.get_content_type())
                    data=res.read(len(expected)+1)
                    actual_hash=hashlib.sha256(data).hexdigest()
                    if data!=expected:
                        diagnostic={"path":path,"expected_bytes":len(expected),"observed_bytes_capped":len(data),
                            "expected_sha256":expected_hash,"observed_sha256_capped":actual_hash,
                            "headers":{key:res.headers.get(key) for key in ("ETag","CF-Cache-Status","Age","CF-Ray","Last-Modified","Content-Length","Content-Encoding")}}
                        mismatches.append(path)
                        print("LIVE ASSET MISMATCH "+json.dumps(diagnostic,sort_keys=True),flush=True)
                    else:
                        print("LIVE ASSET "+path+" "+str(len(data))+" "+actual_hash,flush=True)
            return mismatches
        require_exact_sweep(scan)
        # Prevent an SPA fallback from delivering HTML in place of missing executable assets.
        try:
            missing=Request(live_url+"/cad-reuse/dist/missing-lm-test.wasm",headers=LIVE_HEADERS)
            with urlopen(missing,timeout=15) as res:
                raise AssertionError(("missing asset unexpectedly served",res.status))
        except HTTPError as e:assert e.code==404,e.code
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path=urlsplit(self.path).path
            requests.append(path)
            rel=path.lstrip("/")
            if path.endswith("/"):rel+="index.html"
            target=(root/rel).resolve()
            if not target.is_relative_to(root) or not target.is_file() or target.name=="_headers":
                self.send_error(404);return
            mime={".html":"text/html",".mjs":"text/javascript",".js":"text/javascript",".css":"text/css",".wasm":"application/wasm",".txt":"text/plain",".json":"application/json",".zip":"application/zip"}.get(target.suffix)
            if not mime:self.send_error(404);return
            self.send_response(200)
            self.send_header("Content-Type",mime)
            for key,value in rules[path].items():self.send_header(key,value)
            self.send_header("Cache-Control","no-store")
            raw=target.read_bytes()
            if tamper_asset and path=="/cad-reuse/dist/craft_bg.wasm":
                raw=bytes([raw[0]^1])+raw[1:]
            self.end_headers()
            self.wfile.write(raw)
        def log_message(self,*args):pass
    server=None if live_url else ThreadingHTTPServer(("127.0.0.1",0),Handler)
    if server:Thread(target=server.serve_forever,daemon=True).start()
    try:
        if matrix is not None:
            import subprocess
            photo, evidence, browsers, table_only, include_json, workbook, skip_lo, workbook_import = matrix
            origin=live_url or f"http://127.0.0.1:{server.server_port}"
            failures=[]
            for name in browsers:
                args=([str(HERE/"delimited-matrix.py"),origin,name,str(evidence)] if table_only else
                      [str(HERE/"raster-matrix.py"),origin,name,str(photo),str(evidence)])
                if table_only and include_json:args.append("--include-json")
                if workbook_import:
                    args=[str(HERE/"xlsx-import-matrix.py"),origin,name,str(evidence)]
                    if name=="chromium" and not skip_lo:args.append("--libreoffice")
                if workbook:
                    args=[str(HERE/"workbook-matrix.py"),origin,name,str(evidence)]
                    if name=="chromium" and not skip_lo:args.append("--libreoffice")
                try:
                    run=subprocess.run([sys.executable,*args],timeout=160)
                    if run.returncode:failures.append(name)
                except subprocess.TimeoutExpired:
                    failures.append(name+" (timed out)")
            assert not failures,failures
            return
        with sync_playwright() as p,TemporaryDirectory() as temp:
            browser=p.chromium.launch()
            ctx=browser.new_context(accept_downloads=True,service_workers="block",viewport={"width":1280,"height":900})
            origin=live_url or f"http://127.0.0.1:{server.server_port}"
            blocked=[]
            def route(r):
                req=r.request
                if req.url.startswith(origin+"/") and req.method=="GET" and not req.post_data:
                    if live_url:
                        requests.append(urlsplit(req.url).path)
                        if tamper_asset and urlsplit(req.url).path=="/cad-reuse/dist/craft_bg.wasm":
                            res=r.fetch()
                            raw=res.body()
                            r.fulfill(response=res,body=bytes([raw[0]^1])+raw[1:])
                            return
                    r.continue_()
                elif req.url.startswith("blob:"+origin+"/"):r.continue_()
                else:blocked.append(req.url);r.abort()
            ctx.route("**/*",route)
            page=ctx.new_page()
            page.on("pageerror",lambda error:errors.append(str(error)))
            a11y={}
            timings={}
            def capture(name,reset=True):
                if screenshots is None:return
                view=page.viewport_size
                expected={"desktop":1280,"tablet":768,"mobile":390}
                for key,width in expected.items():
                    if key in name:
                        assert view["width"]==width,(name,view)
                assert page.evaluate("innerWidth")==view["width"],(name,view)
                if reset:page.evaluate("window.scrollTo(0,0)")
                screenshots.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(screenshots/(name+".png")),full_page=reset,animations="disabled")
                if name in ("desktop-result","mobile-review","desktop-empty"):
                    jpeg=page.screenshot(type="jpeg",quality=45,animations="disabled",scale="css",full_page=reset)
                    print("VISUAL_JPEG "+name+" "+base64.b64encode(jpeg).decode("ascii"),flush=True)
            def audit_accessibility(name):
                if axe_path is None:return
                if not page.evaluate("typeof axe !== 'undefined'"):
                    page.evaluate(axe_path.read_text(encoding="utf-8"))
                a11y[name]=page.evaluate("""async()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});return {passes:r.passes.length,violations:r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>n.target)})),incomplete:r.incomplete.map(v=>v.id)}}""")
                print("A11Y "+name+" "+json.dumps(a11y[name]),flush=True)
                assert not a11y[name]["violations"],a11y[name]
            page.goto(origin+"/")
            expect(page.get_by_role("link",name="Open File Converter")).to_be_visible()
            assert not any("wasm" in r or "acadrust" in r for r in requests)
            capture("homepage")
            start=time.perf_counter()
            page.get_by_role("link",name="Open File Converter").click()
            expect(page.get_by_role("heading",name="File Converter")).to_be_visible()
            expect(page.locator("html")).to_have_attribute("data-ready","true")
            expect(page.locator("#source")).to_be_enabled()
            timings["navigation_to_ready_ms"]=round((time.perf_counter()-start)*1000,1)
            capture("desktop-empty")
            audit_accessibility("desktop-empty")
            doc=ezdxf.new("R2000");doc.units=4
            m=doc.modelspace()
            m.add_lwpolyline([(0,0),(120,0),(120,62),(106,62),(106,80),(0,80)],close=True)
            m.add_circle((22,22),5)
            m.add_circle((90,22),5)
            m.add_circle((22,58),5)
            src=Path(temp)/"fixture.dxf";doc.saveas(src);raw=src.read_bytes()
            page.evaluate("""bytes=>{const dt=new DataTransfer();dt.items.add(new File([new Uint8Array(bytes)],'drawing.dxf'));document.querySelector('#drop-zone').dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));}""",list(raw))
            expect(page.locator(".job-status")).to_contain_text("DXF detected")
            expect(page.locator("#convert")).to_be_disabled()
            expect(page.locator("#source-label")).to_have_text("Replace file")
            # Native picker is still operable from the keyboard, not just via synthetic drop.
            page.locator("#source").focus()
            expect(page.locator("#source")).to_be_focused()
            with page.expect_file_chooser(timeout=5000) as picker:page.locator("#source").press("Enter")
            picker.value.set_files({"name":"drawing.dxf","mimeType":"application/dxf","buffer":raw})
            expect(page.locator(".job-status")).to_contain_text("DXF detected")
            assert page.locator(".job").count()==1
            page.get_by_label("Choose laboratory targets manually").check()
            page.locator(".target").select_option("dxf-svg")
            expect(page.locator("#loss")).to_be_visible()
            expect(page.locator("#route-scope")).to_have_attribute("open","")
            start=time.perf_counter()
            page.locator("#convert").click()
            expect(page.locator("#preview")).to_be_visible()
            page.locator("#preview").evaluate("(img)=>img.decode()")
            timings["planar_click_to_decoded_preview_ms"]=round((time.perf_counter()-start)*1000,1)
            assert page.locator("#download").bounding_box()["y"]<page.locator("#drawing").bounding_box()["y"]
            expect(page.locator("#output-name")).to_have_text("drawing-converted.svg")
            assert not any(r.endswith(".wasm") for r in requests),requests
            capture("desktop-result")
            audit_accessibility("desktop-result")
            for name,width,height in (("tablet",768,1024),("mobile",390,844)):
                page.set_viewport_size({"width":width,"height":height})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),name
                capture(name+"-result")
                audit_accessibility(name+"-result")
            page.locator("#view-result").click()
            expect(page.locator("#details-heading")).to_be_focused()
            assert page.locator("#download").is_in_viewport() if hasattr(page.locator("#download"),"is_in_viewport") else page.locator("#download").bounding_box()["y"]<844
            capture("mobile-review",reset=False)
            page.set_viewport_size({"width":1280,"height":900})
            page.locator("#zoom").select_option("200")
            expect(page.locator("#drawing")).to_have_attribute("data-zoom","200")
            expect(page.locator("#viewer-dimensions")).to_contain_text("120 × 80 mm")
            # Zoom, keyboard and pointer pan operate on the same generated image.
            vp=page.locator("#viewport")
            assert vp.evaluate("(el)=>el.scrollWidth>el.clientWidth&&el.scrollHeight>el.clientHeight")
            vp.evaluate("(el)=>el.scrollTo(0,0)")
            vp.focus()
            page.keyboard.press("ArrowRight")
            assert vp.evaluate("(el)=>el.scrollLeft")>0
            page.keyboard.press("0")
            expect(page.locator("#drawing")).to_have_attribute("data-zoom","fit")
            assert vp.evaluate("(el)=>el.scrollLeft===0&&el.scrollTop===0")
            page.get_by_role("button",name="Zoom in",exact=True).click()
            expect(page.locator("#drawing")).to_have_attribute("data-zoom","125")
            page.locator("#zoom").select_option("300")
            vp.evaluate("(el)=>el.scrollTo(0,0)")
            vp.scroll_into_view_if_needed()
            box=vp.bounding_box()
            page.mouse.move(box["x"]+box["width"]*.6,box["y"]+box["height"]*.5)
            page.mouse.down()
            page.mouse.move(box["x"]+box["width"]*.3,box["y"]+box["height"]*.3,steps=5)
            page.mouse.up()
            assert vp.evaluate("(el)=>el.scrollLeft>0&&el.scrollTop>0")
            page.get_by_role("button",name="Grid",exact=True).click()
            expect(page.locator("#drawing")).to_have_attribute("data-grid","false")
            expect(page.get_by_role("button",name="Grid",exact=True)).to_have_attribute("aria-pressed","false")
            page.get_by_role("button",name="Dark",exact=True).click()
            expect(page.locator("#drawing")).to_have_attribute("data-background","dark")
            # The download object URL must be unchanged by all view-only controls.
            original_url=page.locator("#download").get_attribute("href")
            page.get_by_role("button",name="Expand",exact=True).click()
            expect(page.get_by_role("dialog",name="Expanded drawing preview")).to_be_visible()
            expect(page.locator("#drawing")).to_have_attribute("data-zoom","300")
            expect(page.get_by_role("button",name="Close expanded view")).to_be_focused()
            capture("expanded-viewer",reset=False)
            audit_accessibility("expanded-viewer")
            page.keyboard.press("Escape")
            expect(page.get_by_role("dialog",name="Expanded drawing preview")).to_be_hidden()
            expect(page.get_by_role("button",name="Expand",exact=True)).to_be_focused()
            assert page.locator("#download").get_attribute("href")==original_url
            page.get_by_role("button",name="Grid",exact=True).click()
            page.get_by_role("button",name="Dark",exact=True).click()
            page.locator("#zoom").select_option("fit")
            expect(page.locator("#drawing")).to_have_attribute("data-zoom","fit")
            page.set_viewport_size({"width":390,"height":844})
            page.get_by_role("button",name="Expand",exact=True).click()
            page.locator("#zoom").select_option("200")
            assert vp.evaluate("(el)=>el.scrollWidth>el.clientWidth")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            capture("mobile-expanded-viewer",reset=False)
            page.get_by_role("button",name="Close expanded view").click()
            expect(page.get_by_role("dialog",name="Expanded drawing preview")).to_be_hidden()
            page.set_viewport_size({"width":1280,"height":900})
            page.locator(".target").select_option("dxf-binary")
            page.locator("#convert").click()
            expect(page.locator("#result-summary")).to_contain_text("Unverified fidelity",timeout=20000)
            with page.expect_download() as download:page.locator("#download").click()
            dest=Path(temp)/"output.dxf";download.value.save_as(dest)
            assert dest.read_bytes().startswith(b"AutoCAD Binary DXF")
            parsed=ezdxf.readfile(dest)
            audit=parsed.audit()
            assert not audit.errors and not audit.fixes and len(parsed.modelspace())==4
            assert [r for r in requests if r.endswith(".wasm")]==["/cad-reuse/dist/craft_bg.wasm"],requests
            assert not any("acadrust" in r or "-bytes.mjs" in r for r in requests),requests
            # The real page is network-denied, not merely offline in the test.
            assert page.evaluate("""async()=>{try{await fetch('/cad-reuse/dist/craft_bg.wasm');return false;}catch{return true;}}""")
            # Serve corrupted same-length bytes from the actual static asset path.
            # The worker must reject before file dispatch and allow a clean retry.
            tamper_asset=True
            page.locator(".target").select_option("dxf-ascii")
            page.locator("#convert").click()
            expect(page.locator("#status")).to_contain_text("Local pinned engine unavailable",timeout=20000)
            expect(page.locator("#result")).to_be_hidden()
            expect(page.locator("#failure-report")).to_be_visible()
            assert page.locator("#download").get_attribute("href") is None
            expect(page.locator("#selection-feedback")).to_contain_text("No input processed")
            capture("desktop-error")
            audit_accessibility("desktop-error")
            tamper_asset=False
            page.get_by_role("button",name="Retry drawing.dxf").click()
            expect(page.locator("#result")).to_be_visible(timeout=20000)
            capture("desktop-rewrite-result")
            # Binary envelope: offer only the independently exercised craft rewrite routes.
            page.locator("#source").set_input_files({"name":"binary.dxf","mimeType":"application/dxf","buffer":dest.read_bytes()})
            expect(page.locator(".job-status")).to_contain_text("Binary DXF detected")
            assert page.locator(".target option").evaluate_all("(nodes)=>nodes.map(n=>n.value)")==["","dxf-ascii","dxf-binary"]
            page.set_viewport_size({"width":360,"height":800})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.locator(".inspect").focus()
            page.keyboard.press("Tab");expect(page.locator(".target")).to_be_focused()
            # Try the synthetic sample without reading a user file or bypassing Lab consent.
            page.locator(".job .remove").click()
            page.get_by_label("Choose laboratory targets manually").uncheck()
            page.get_by_role("button",name="Try a sample drawing").click()
            expect(page.locator(".job-status")).to_contain_text("SVG detected")
            expect(page.locator("#sample")).to_be_hidden()
            expect(page.locator("#convert")).to_be_disabled()
            page.get_by_label("Choose laboratory targets manually").check()
            page.locator(".target").select_option("svg-dxf")
            expect(page.locator(".job-warning")).to_be_visible()
            page.locator("#convert").click()
            expect(page.locator("#preview")).to_be_visible()
            with page.expect_download() as sample_download:page.locator("#download").click()
            sample_path=Path(temp)/"sample-result.dxf"
            sample_download.value.save_as(sample_path)
            sample_doc=ezdxf.readfile(sample_path)
            sample_audit=sample_doc.audit()
            assert len(sample_doc.modelspace())==4 and not sample_audit.errors and not sample_audit.fixes
            # Batch warnings belong to every selected route, and each completed row
            # exposes its own download independently of the detail selection.
            page.locator(".job .remove").click()
            page.get_by_role("button",name="Batch workspace").click()
            page.get_by_role("button",name="Try a sample drawing").click()
            expect(page.locator(".job-status")).to_contain_text("SVG detected")
            page.locator("#source").set_input_files({"name":"second.dxf","mimeType":"application/dxf","buffer":raw})
            rows=page.locator(".job")
            expect(rows).to_have_count(2)
            expect(rows.nth(1).locator(".job-status")).to_contain_text("DXF detected")
            page.set_viewport_size({"width":390,"height":844})
            rows.nth(1).locator(".inspect").click()
            expect(page.locator("#details-heading")).to_be_focused()
            expect(page.locator("#selection-hint")).to_contain_text("JSON lists metadata")
            page.get_by_role("button",name="Back to selected file").click()
            expect(rows.nth(1).locator(".inspect")).to_be_focused()
            rows.nth(0).locator(".target").select_option("svg-dxf")
            rows.nth(1).locator(".target").select_option("dxf-svg")
            expect(rows.nth(0).locator(".job-warning")).to_be_visible()
            expect(rows.nth(1).locator(".job-warning")).to_be_visible()
            expect(page.locator("#queue-guide")).to_contain_text("2 ready")
            page.locator("#convert").click()
            expect(page.locator("#queue-count")).to_contain_text("2 complete")
            for i,suffix in ((0,".dxf"),(1,".svg")):
                link=rows.nth(i).locator(".job-download")
                expect(link).to_be_visible()
                with page.expect_download() as item:link.click()
                assert item.value.suggested_filename.endswith(suffix)
                path=Path(temp)/("batch-"+str(i)+suffix)
                item.value.save_as(path)
                assert path.stat().st_size>0
            assert not any(r.endswith("/zip.mjs") for r in requests)
            with page.expect_download() as archive:
                page.get_by_role("button", name="Download completed files (.zip)").click()
            archive_path=Path(temp)/"batch.zip"
            archive.value.save_as(archive_path)
            assert archive.value.suggested_filename=="little-machines-lab-outputs.zip"
            with ZipFile(archive_path) as zipfile:
                assert zipfile.testzip() is None
                assert zipfile.namelist()==["sample-panel-converted.dxf","second-converted.svg"]
                for i,name in enumerate(zipfile.namelist()):
                    assert zipfile.read(name)==(Path(temp)/("batch-"+str(i)+Path(name).suffix)).read_bytes()
            expect(page.locator("#zip-status")).to_contain_text("Fidelity remains unverified")
            assert any(r.endswith("/zip.mjs") for r in requests)
            # A changed target must revoke the old download and show a fresh warning.
            rows.nth(1).locator(".target").select_option("dxf-inspect")
            expect(rows.nth(1).locator(".job-download")).to_be_hidden()
            expect(page.locator("#download-zip")).to_be_hidden()
            assert rows.nth(1).locator(".job-download").get_attribute("href") is None
            expect(rows.nth(1).locator(".job-warning")).to_be_visible()
            capture("batch-ready")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            audit_accessibility("batch-ready")
            # Real raster fixtures: generated PNG RGBA and JPEG (then an EXIF-orientation fixture).
            import struct,zlib
            def png_fixture(width=8,height=4,header_width=None):
                def chunk(name,data):
                    return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data))
                raw=b"".join(b"\0"+bytes([0,0,0,0])*(width//2)+bytes([240,80,20,255])*(width-width//2) for _ in range(height))
                return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",header_width or width,height,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")
            pix=png_fixture()
            page.goto(origin+"/converter/")
            expect(page.locator("html")).to_have_attribute("data-ready","true")
            assert not any(r.endswith("/raster.mjs") for r in requests),requests
            page.locator("#source").set_input_files({"name":"transparent.txt","mimeType":"text/plain","buffer":pix})
            expect(page.locator(".job-status")).to_contain_text("PNG detected")
            expect(page.locator(".target")).to_have_value("image-webp")
            expect(page.locator("#allow-lab")).not_to_be_checked()
            page.locator("#raster-source").evaluate("(img)=>img.decode()")
            expect(page.locator("#raster-source-caption")).to_contain_text("8 × 4 px")
            page.locator(".target").select_option("image-jpeg")
            expect(page.locator("#loss")).to_contain_text("fills transparency")
            page.locator("#jpeg-background").select_option("black")
            page.locator("#raster-settings summary").click()
            page.locator("#raster-resize").check()
            page.locator("#raster-width").fill("16")
            page.locator("#raster-width").press("Tab")
            expect(page.locator("#raster-height")).to_have_value("8")
            jpeg=Path(temp)/"image.jpg"
            page.locator("#convert").click()
            expect(page.locator("#result-summary")).to_contain_text("Visual fidelity unverified")
            with page.expect_download() as jpeg_dl:page.locator("#download").click()
            jpeg_dl.value.save_as(jpeg)
            assert jpeg.read_bytes().startswith(b"\xff\xd8\xff")
            # The UI decoder is a different API than the worker decoder; sample pixels from its readback.
            read_img="""async img=>{await img.decode();const c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;const x=c.getContext('2d');x.drawImage(img,0,0);return [c.width,c.height,...x.getImageData(0,0,1,1).data]}"""
            px=page.locator("#raster-output").evaluate(read_img)
            assert px[:2]==[16,8] and max(px[2:5])<25 and px[5]==255,px
            at=time.perf_counter()
            page.locator(".target").select_option("image-webp")
            expect(page.locator("#result")).to_be_hidden()
            page.evaluate("""()=>{document.querySelector('#convert').click();document.querySelector('#cancel').click()}""")
            expect(page.locator(".job-status")).to_contain_text("cancelled",ignore_case=True)
            expect(page.locator("#result")).to_be_hidden()
            page.locator(".job .retry").click()
            expect(page.locator("#raster-output")).to_be_visible()
            timings["raster_cancel_retry_to_preview_ms"]=round((time.perf_counter()-at)*1000,1)
            webp=Path(temp)/"image.webp"
            with page.expect_download() as webp_dl:page.locator("#download").click()
            webp_dl.value.save_as(webp)
            wb=webp.read_bytes()
            assert wb[:4]==b"RIFF" and wb[8:12]==b"WEBP"
            px=page.locator("#raster-output").evaluate(read_img)
            assert px[:2]==[16,8] and px[5]==0,px
            page.set_viewport_size({"width":1280,"height":900})
            capture("raster-desktop")
            audit_accessibility("raster-desktop")
            for name,w,h in [("tablet",768,1024),("mobile",390,844)]:
                page.set_viewport_size({"width":w,"height":h})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                capture("raster-"+name)
                audit_accessibility("raster-"+name)
            page.set_viewport_size({"width":1280,"height":900})
            page.get_by_role("button",name="Batch workspace").click()
            page.locator("#source").set_input_files([
                {"name":"next.webp","mimeType":"application/octet-stream","buffer":wb},
                {"name":"mixed.dxf","mimeType":"application/octet-stream","buffer":raw}
            ])
            expect(page.locator(".job")).to_have_count(3)
            expect(page.locator(".job").nth(1).locator(".target")).to_have_value("image-png")
            expect(page.locator(".job").nth(2).locator(".target")).to_be_disabled()
            page.get_by_label("Choose laboratory targets manually").check()
            page.locator(".job").nth(2).locator(".target").select_option("dxf-svg")
            page.locator("#convert").click()
            expect(page.locator("#queue-count")).to_contain_text("3 complete")
            with page.expect_download() as mixed_dl:page.locator("#download-zip").click()
            mixed_zip=Path(temp)/"mixed.zip";mixed_dl.value.save_as(mixed_zip)
            with ZipFile(mixed_zip) as z:
                assert z.testzip() is None
                assert z.namelist()==["transparent-converted.webp","next-converted.png","mixed-converted.svg"]
                assert z.read(z.namelist()[0])==wb
                rgb=z.read(z.namelist()[1])
                assert rgb.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",rgb[16:24])==(16,8)
                assert b"<svg" in z.read(z.namelist()[2])
            # JPEG main-frame orientation: EXIF 6 should rotate the synthetic landscape into portrait.
            tiff=b"II"+struct.pack("<HIH",42,8,1)+struct.pack("<HHIHHI",274,3,1,6,0,0)
            exif=b"Exif\0\0"+tiff
            jb=jpeg.read_bytes(); oriented=jb[:2]+b"\xff\xe1"+struct.pack(">H",len(exif)+2)+exif+jb[2:]
            page.goto(origin+"/converter/")
            page.locator("#source").set_input_files({"name":"oriented.jpg","mimeType":"image/jpeg","buffer":oriented})
            expect(page.locator("#raster-source-caption")).to_contain_text("8 × 16 px")
            page.locator(".target").select_option("image-png")
            page.locator("#convert").click()
            expect(page.locator("#raster-output")).to_be_visible()
            assert page.locator("#raster-output").evaluate(read_img)[:2]==[8,16]
            page.locator("#source").set_input_files({"name":"oversize.png","mimeType":"image/png","buffer":png_fixture(header_width=16384)})
            expect(page.locator(".job-status")).to_contain_text("13 megapixels")
            expect(page.locator("#convert")).to_be_disabled()
            expect(page.locator("#raster-options")).to_be_hidden()
            page.locator("#source").set_input_files({"name":"truncated.png","mimeType":"image/png","buffer":pix[:-7]})
            expect(page.locator(".job-status")).to_contain_text("malformed")
            expect(page.locator("#convert")).to_be_disabled()
            # Long real drawing: both ends must remain within the fit hitbox and no scrollbars in Fit.
            page.locator("#source").set_input_files({"name":"wide.dxf","mimeType":"application/dxf","buffer":raw})
            expect(page.locator(".job-status")).to_contain_text("DXF detected")
            page.get_by_label("Choose laboratory targets manually").check()
            page.locator(".target").select_option("dxf-svg")
            page.locator("#convert").click()
            expect(page.locator("#preview")).to_be_visible()
            page.evaluate("""()=>{const d=document.querySelector('#preview'), b=URL.createObjectURL(new Blob(['<svg xmlns="http://www.w3.org/2000/svg" width="6000mm" height="30mm" viewBox="0 0 6000 30"><path d="M0 15H6000" stroke="black"/></svg>'],{type:'image/svg+xml'}));d.addEventListener('load',()=>URL.revokeObjectURL(b),{once:true});d.src=b;}""")
            page.locator("#preview").evaluate("(img)=>img.decode()")
            for width in (1280,768,390,360):
                page.set_viewport_size({"width":width,"height":840})
                assert page.locator("#viewport").evaluate("""v=>{const i=v.querySelector('img').getBoundingClientRect(),b=v.getBoundingClientRect();return v.scrollWidth===v.clientWidth&&v.scrollHeight===v.clientHeight&&i.left>=b.left&&i.right<=b.right&&i.top>=b.top&&i.bottom<=b.bottom}""")
            print("RASTER_BROWSER_PASS all three formats, EXIF rotation, alpha/flattening, bounds, malformed input, cancellation/retry, mixed native ZIP and CAD Fit",flush=True)
            assert not blocked and not errors,(blocked,errors)
            print(json.dumps({"status":"pass","browser":browser.version,"viewport":[1280,768,390,360],"timings_ms":timings,"a11y":a11y,"raw_wasm_requests":[r for r in requests if r.endswith(".wasm")],"base64_requests":0,"external_requests":0,"checks":["navigation","drag-drop","native keyboard picker","manual gate and preflight warning","real preview","output first","zoom","independent binary readback","binary route filtering","lazy engine delivery","exact response headers","document CSP","tampered engine rejection and retry","desktop tablet mobile reflow","mobile output jump","keyboard and scoped axe audit","synthetic sample reconstruction","per-file batch warnings","direct batch downloads and stale link removal","viewer dimensions and fit-relative zoom","keyboard and pointer pan","grid and dark canvas controls","expanded view and focus restoration","mobile expanded view and unchanged output URL","mobile queue review focus round trip and format guidance","lazy bounded ZIP and exact contents"]}))
            browser.close()
    except Exception:
        print(json.dumps({"requests":requests,"page_errors":errors}),flush=True)
        raise
    finally:
        if server:server.shutdown();server.server_close()
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("site",type=Path)
    p.add_argument("--screenshots",type=Path)
    p.add_argument("--axe",type=Path)
    p.add_argument("--live-url")
    p.add_argument("--matrix",nargs="+",choices=["chromium","chrome","edge","firefox","webkit"])
    p.add_argument("--photo",type=Path)
    p.add_argument("--evidence",type=Path)
    p.add_argument("--table-matrix",action="store_true")
    p.add_argument("--include-json",action="store_true")
    p.add_argument("--workbook-matrix",action="store_true")
    p.add_argument("--xlsx-import-matrix",action="store_true")
    p.add_argument("--skip-libreoffice",action="store_true")
    a=p.parse_args()
    if a.matrix and (a.evidence is None or (not (a.table_matrix or a.workbook_matrix or a.xlsx_import_matrix) and a.photo is None)):p.error("--matrix requires --evidence and (for raster) --photo")
    main(a.site.resolve(),a.screenshots,a.axe,a.live_url.rstrip("/") if a.live_url else None,
         (a.photo,a.evidence,a.matrix,a.table_matrix,a.include_json,a.workbook_matrix,a.skip_libreoffice,a.xlsx_import_matrix) if a.matrix else None)
