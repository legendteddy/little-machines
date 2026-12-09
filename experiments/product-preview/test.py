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
import re
from tempfile import TemporaryDirectory
import sys
import ezdxf
from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright, expect
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cad-reuse"))
from lab_server import CSP

LIVE_URL="https://little-machines-651.pages.dev"
LIVE_HEADERS={
    "User-Agent":"LittleMachines-Preview-Verification/1.0 (+https://github.com/legendteddy/little-machines)",
    "Accept-Encoding":"identity",
    "Cache-Control":"no-cache",
}

def choose_fixture(page, raw):
    payload={"name":"drawing.dxf","mimeType":"application/dxf","buffer":raw}
    source=page.locator("#source")
    source.focus()
    expect(source).to_be_focused()
    for key in ("Enter","Space"):
        try:
            with page.expect_file_chooser(timeout=4000) as picker:
                source.press(key)
        except PlaywrightTimeout:
            continue
        picker.value.set_files(payload)
        return "keyboard "+key
    try:
        with page.expect_file_chooser(timeout=4000) as picker:
            page.locator("#source-label").click()
    except PlaywrightTimeout:
        source.set_input_files(payload)
        return "fixture injection after native chooser timeouts"
    picker.value.set_files(payload)
    return "pointer after keyboard timeouts"

def additional_live_downloads(page, origin, directory, fixture):
    def convert(filename, data, detected, route, output):
        page.goto(origin+"/converter/?hybrid=1")
        expect(page.locator("html")).to_have_attribute("data-ready","true")
        page.locator("#source").set_input_files({"name":filename,"mimeType":"application/octet-stream","buffer":data})
        expect(page.locator(".job-status")).to_contain_text(detected+" detected")
        page.get_by_label("Choose laboratory targets manually").check()
        page.locator(".target").select_option(route)
        page.locator("#convert").click()
        expect(page.locator("#result:not([hidden]), #failure-report:not([hidden])")).to_be_visible(timeout=20000)
        if page.locator("#failure-report").is_visible():
            with page.expect_download() as failure:
                page.locator("#failure-report").click()
            record=json.loads(failure.value.path().read_bytes())
            raise AssertionError(f"{route} failed for the synthetic {detected} fixture: {record['error']}")
        path=directory/output
        with page.expect_download() as download:
            page.locator("#download").click()
        download.value.save_as(path)
        return path

    svg=convert("fixture.dxf",fixture,"DXF","dxf-svg","drawing.svg").read_bytes()
    assert b'<circle cx="22" cy="-22" r="5"/>' in svg
    inspected=convert("fixture.dxf",fixture,"DXF","dxf-inspect","inspection.json")
    inspection=json.loads(inspected.read_bytes())
    assert inspection["units"]=="mm" and inspection["entityCounts"]=={"LWPOLYLINE":1,"CIRCLE":3},inspection

    circle_svg=(b'<svg xmlns="http://www.w3.org/2000/svg" width="40mm" height="30mm" viewBox="0 0 40 30" '
                b'fill="none" stroke="black" stroke-width="0.15"><circle cx="12" cy="8" r="3"/></svg>')
    decoded=ezdxf.readfile(convert("circle.svg",circle_svg,"SVG","svg-dxf","circle.dxf"))
    audit=decoded.audit()
    circle,=decoded.modelspace()
    assert not audit.errors and not audit.fixes and decoded.units==4
    assert circle.dxftype()=="CIRCLE" and circle.dxf.radius==3 and tuple(circle.dxf.center)==(12,22,0)

    sys.path.insert(0,str(HERE.parent/"qa/cad-q05"))
    from reverse_qa import check, generate
    reference=directory/"dwg-reference.dxf"
    generate("geometry").saveas(reference)
    dwg=convert(reference.name,reference.read_bytes(),"DXF","dxf-dwg-experimental","synthetic.dwg")
    assert dwg.read_bytes().startswith(b"AC1015")
    drawing=convert(dwg.name,dwg.read_bytes(),"DWG","dwg-dxf-experimental","readback.dxf")
    check("geometry",drawing)
    print("LIVE DOWNLOADS PASS planar SVG, DXF inspection, reconstructed DXF and experimental DWG round trip",flush=True)

def site_rules(root):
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
    assert set(rules)==expected_paths
    for path,headers in rules.items():
        assert headers=={"Content-Security-Policy":CSP.replace("connect-src 'none'","connect-src 'self'") if path=="/cad-reuse/asset-loader.worker.mjs" else CSP,"X-Content-Type-Options":"nosniff"},path
    return rules

def main(root, screenshots=None, axe_path=None, live_url=None, browser_name="chromium", deployed_revision=None):
    requests=[]
    errors=[]
    tamper_asset=False
    rules=site_rules(root) if root else {}
    if live_url:
        # Verify exact served bytes and response policies against the locally tested candidate.
        assert live_url==LIVE_URL,live_url
        if deployed_revision:
            url=live_url+"/licenses/BUILD-SOURCE.txt"
            with urlopen(Request(url,headers=LIVE_HEADERS),timeout=20) as response:
                assert response.status==200 and response.geturl()==url
                assert "Exact source commit: "+deployed_revision in response.read(65536).decode("utf-8").splitlines()
            print("LIVE BROWSER REVISION "+deployed_revision,flush=True)
        for path,headers in rules.items():
            canonical=path[:-10] if path.endswith("/index.html") else (path[:-5] if path=="/404.html" else path)
            rel=path.lstrip("/")
            if path.endswith("/"):rel+="index.html"
            target=root/rel
            if path.endswith("/index.html") or path=="/404.html":continue # canonical routes checked separately
            req=Request(live_url+canonical,headers=LIVE_HEADERS)
            with urlopen(req,timeout=30) as res:
                assert res.status==200 and res.geturl()==live_url+canonical,(path,res.status,res.geturl())
                for key,value in headers.items():assert res.headers.get(key)==value,(path,key,res.headers.get(key))
                if target.suffix in (".wasm",".mjs",".js",".css",".html"):
                    allowed={".wasm":("application/wasm",),".mjs":("text/javascript","application/javascript"),".js":("text/javascript","application/javascript"),".css":("text/css",),".html":("text/html",)}[target.suffix]
                    assert res.headers.get_content_type() in allowed,(path,res.headers.get_content_type())
                data=res.read(target.stat().st_size+1)
                assert hashlib.sha256(data).digest()==hashlib.sha256(target.read_bytes()).digest(),path
                print("LIVE ASSET "+path+" "+str(len(data))+" "+hashlib.sha256(data).hexdigest(),flush=True)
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
        with sync_playwright() as p,TemporaryDirectory() as temp:
            engine=getattr(p,browser_name) if browser_name in ("firefox","webkit") else p.chromium
            channel={"channel":browser_name} if browser_name in ("chrome","msedge") else {}
            browser=engine.launch(**channel)
            print("LIVE BROWSER "+browser_name+" "+browser.version,flush=True)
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
            expect(page.get_by_role("link",name="Open CAD Converter")).to_be_visible()
            assert not any("wasm" in r or "acadrust" in r for r in requests)
            capture("homepage")
            start=time.perf_counter()
            page.get_by_role("link",name="Open CAD Converter").click()
            expect(page.get_by_role("heading",name="CAD Converter")).to_be_visible()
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
            if deployed_revision:
                chooser_mode=choose_fixture(page,raw)
            else:
                page.locator("#source").focus()
                with page.expect_file_chooser() as picker:page.keyboard.press("Enter")
                picker.value.set_files({"name":"drawing.dxf","mimeType":"application/dxf","buffer":raw})
                chooser_mode="keyboard Enter"
            print("FILE CHOOSER "+chooser_mode,flush=True)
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
            if deployed_revision:
                additional_live_downloads(page,origin,Path(temp),raw)
                assert requests.count("/cad-reuse/dist/acadrust_bg.wasm")==2,requests
            assert not blocked and not errors,(blocked,errors)
            checks=["navigation","drag-drop","manual gate and preflight warning",
                    "real preview","output first","zoom","independent binary readback","binary route filtering",
                    "lazy engine delivery","document CSP","tampered engine rejection and retry",
                    "desktop tablet mobile reflow","mobile output jump","keyboard"]
            if rules:checks.append("exact response headers")
            if axe_path:checks.append("scoped axe audit")
            if chooser_mode.startswith("keyboard"):checks.append("native keyboard picker")
            if deployed_revision:checks.append("additional live downloads and decoder readback")
            print(json.dumps({"status":"pass","browser_name":browser_name,"browser":browser.version,"file_chooser":chooser_mode,"viewport":[1280,768,390,360],"timings_ms":timings,"a11y":a11y,"raw_wasm_requests":[r for r in requests if r.endswith(".wasm")],"base64_requests":0,"external_requests":0,"checks":checks}))
            browser.close()
    except Exception:
        print(json.dumps({"requests":requests,"page_errors":errors}),flush=True)
        raise
    finally:
        if server:server.shutdown();server.server_close()
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("site",type=Path,nargs="?")
    p.add_argument("--screenshots",type=Path)
    p.add_argument("--axe",type=Path)
    p.add_argument("--live-url")
    p.add_argument("--browser",choices=["chromium","chrome","msedge","firefox","webkit"],default="chromium")
    p.add_argument("--deployed-revision")
    a=p.parse_args()
    if a.deployed_revision:
        if a.site or a.live_url!=LIVE_URL or not re.fullmatch("[0-9a-f]{40}",a.deployed_revision):
            p.error("--deployed-revision requires the approved live URL and a full revision")
    elif a.site is None:
        p.error("the assembled site is required for static asset comparison")
    main(a.site.resolve() if a.site else None,a.screenshots,a.axe,a.live_url.rstrip("/") if a.live_url else None,a.browser,a.deployed_revision)
