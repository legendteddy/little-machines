"""Actual Lab UI test: paper-space rejection with no stale/downloadable result."""
import importlib.util
import json
from pathlib import Path
from http.server import ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from planar_regressions import fixture, serialize, ROOT

spec = importlib.util.spec_from_file_location("ui_test", ROOT/"experiments/converter-ui/test.py")
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)

def main():
    server=ThreadingHTTPServer(("127.0.0.1",0),ui.Handler)
    server.requests=[]
    Thread(target=server.serve_forever,daemon=True).start()
    origin=f"http://127.0.0.1:{server.server_port}"
    external=[];errors=[]
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            context=browser.new_context(accept_downloads=True,service_workers="block")
            def route(r):
                req=r.request
                if req.url.startswith("blob:"+origin+"/") or (req.url.startswith(origin+"/") and req.method=="GET" and not req.post_data):
                    r.continue_()
                else:
                    external.append(req.url);r.abort()
            context.route("**/*",route)
            page=context.new_page()
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(origin)
            page.get_by_label("Choose laboratory targets manually").check()
            def convert(doc,name):
                page.locator("#source").set_input_files(ui.upload(name,serialize(doc).encode("ascii")))
                page.get_by_role("combobox").select_option("dxf-svg")
                page.locator("#convert").click()
            convert(fixture(),"control.dxf")
            expect(page.locator("#result")).to_be_visible()
            assert page.locator("#download").get_attribute("href")
            for name in ("Layout1","QA_NAMED"):
                doc=fixture()
                doc.layout(name).add_line((0,0),(3,4))
                convert(doc,name+".dxf")
                expect(page.locator("#failure-report")).to_be_visible()
                expect(page.locator("#status")).to_contain_text("PAPER_SPACE")
                expect(page.locator("#result")).to_be_hidden()
                assert page.locator("#download").get_attribute("href") is None
                with page.expect_download() as info:
                    page.locator("#failure-report").click()
                record=json.loads(info.value.path().read_bytes())
                assert record["outcome"]=="failure" and record["output"] is None
                assert record["error"]["code"]=="PAPER_SPACE"
                print("PASS actual UI paper-space rejection, no output:",name)
            assert not external and not errors,(external,errors)
            assert all(p in ui.PATHS or p=="/favicon.ico" for p in server.requests)
            print("PASS strict CSP and no observed file egress",browser.version)
            browser.close()
    finally:
        server.shutdown();server.server_close()

if __name__=="__main__":
    main()
