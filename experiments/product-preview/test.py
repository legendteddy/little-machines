# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the actual assembled static site, not a separate UI prototype."""
import argparse
import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
from tempfile import TemporaryDirectory
import sys
import ezdxf
from playwright.sync_api import sync_playwright,expect
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cad-reuse"))
from lab_server import CSP

def main(root, screenshots=None, visual_only=False):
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
    expected_paths={"/","/converter/"}|{"/"+p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and p.name!="_headers"}
    assert set(rules)==expected_paths
    for path,headers in rules.items():
        assert headers=={"Content-Security-Policy":CSP.replace("connect-src 'none'","connect-src 'self'") if path=="/cad-reuse/asset-loader.worker.mjs" else CSP,"X-Content-Type-Options":"nosniff"},path
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path=urlsplit(self.path).path
            requests.append(path)
            rel=path.lstrip("/")
            if path.endswith("/"):rel+="index.html"
            target=(root/rel).resolve()
            if not target.is_relative_to(root) or not target.is_file() or target.name=="_headers":
                self.send_error(404);return
            mime={".html":"text/html",".mjs":"text/javascript",".js":"text/javascript",".css":"text/css",".wasm":"application/wasm"}.get(target.suffix)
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
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p,TemporaryDirectory() as temp:
            browser=p.chromium.launch()
            ctx=browser.new_context(accept_downloads=True,service_workers="block",viewport={"width":1280,"height":900})
            origin=f"http://127.0.0.1:{server.server_port}"
            blocked=[]
            def route(r):
                req=r.request
                if (req.url.startswith(origin+"/") and req.method=="GET" and not req.post_data) or req.url.startswith("blob:"+origin+"/"):r.continue_()
                else:blocked.append(req.url);r.abort()
            ctx.route("**/*",route)
            page=ctx.new_page()
            page.on("pageerror",lambda error:errors.append(str(error)))
            def capture(name):
                if screenshots is None:return
                screenshots.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(screenshots/(name+".png")),full_page=True,animations="disabled")
                if name in ("desktop-result","mobile-result","desktop-empty"):
                    jpeg=page.screenshot(type="jpeg",quality=45,animations="disabled",scale="css")
                    print("VISUAL_JPEG "+name+" "+base64.b64encode(jpeg).decode("ascii"),flush=True)
            page.goto(origin+"/")
            expect(page.get_by_role("link",name="Open CAD Converter")).to_be_visible()
            assert not any("wasm" in r or "acadrust" in r for r in requests)
            page.get_by_role("link",name="Open CAD Converter").click()
            expect(page.get_by_role("heading",name="CAD Converter")).to_be_visible()
            expect(page.locator("html")).to_have_attribute("data-ready","true")
            expect(page.locator("#source")).to_be_enabled()
            capture("desktop-empty")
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
            page.get_by_label("Choose laboratory targets manually").check()
            page.locator(".target").select_option("dxf-svg")
            page.locator("#convert").click()
            expect(page.locator("#preview")).to_be_visible()
            page.locator("#preview").evaluate("(img)=>img.decode()")
            assert not any(r.endswith(".wasm") for r in requests),requests
            capture("desktop-result")
            for name,width,height in (("tablet",768,1024),("mobile",390,844)):
                page.set_viewport_size({"width":width,"height":height})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),name
                capture(name+"-result")
            page.set_viewport_size({"width":1280,"height":900})
            if visual_only:
                assert not blocked and not errors,(blocked,errors)
                print("VISUAL baseline: desktop, tablet and mobile actual planar result")
                browser.close()
                return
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
            tamper_asset=False
            page.get_by_role("button",name="Retry drawing.dxf").click()
            expect(page.locator("#result")).to_be_visible(timeout=20000)
            page.set_viewport_size({"width":360,"height":800})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.locator(".inspect").focus()
            page.keyboard.press("Tab");expect(page.locator(".target")).to_be_focused()
            assert not blocked and not errors,(blocked,errors)
            print(json.dumps({"status":"pass","browser":browser.version,"viewport":[1280,360],"raw_wasm_requests":[r for r in requests if r.endswith(".wasm")],"base64_requests":0,"external_requests":0,"checks":["navigation","drag-drop","manual gate","real preview","zoom","independent binary readback","lazy engine delivery","exact response headers","document CSP","tampered engine rejection and retry","mobile reflow","keyboard"]}))
            browser.close()
    except Exception:
        print(json.dumps({"requests":requests,"page_errors":errors}),flush=True)
        raise
    finally:server.shutdown();server.server_close()
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("site",type=Path)
    p.add_argument("--screenshots",type=Path)
    p.add_argument("--visual-only",action="store_true")
    a=p.parse_args();main(a.site.resolve(),a.screenshots,a.visual_only)
