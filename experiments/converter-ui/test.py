"""Actual browser file input/download integration; no production hosting."""
import hashlib, io, json, tempfile
from pathlib import Path
from threading import Thread
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import ezdxf
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent.parent
paths={ '/':('converter-ui/index.html','text/html'),'/style.css':('converter-ui/style.css','text/css'),'/app.mjs':('converter-ui/app.mjs','text/javascript'),'/worker.mjs':('converter-ui/worker.mjs','text/javascript'),'/dxf-svg/dxf-svg.mjs':('dxf-svg/dxf-svg.mjs','text/javascript'),'/svg-dxf/svg-dxf.mjs':('svg-dxf/svg-dxf.mjs','text/javascript')}
requests=[]
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        requests.append(self.path)
        if self.path not in paths:self.send_error(404);return
        path,mime=paths[self.path]
        self.send_response(200);self.send_header('Content-Type',mime)
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; worker-src 'self'; img-src blob:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers();self.wfile.write((ROOT/path).read_bytes())
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
Thread(target=server.serve_forever,daemon=True).start()
try:
    with tempfile.TemporaryDirectory() as td,sync_playwright() as p:
        browser=p.chromium.launch()
        context=browser.new_context(accept_downloads=True,service_workers='block')
        origin=f'http://127.0.0.1:{server.server_port}'
        external=[]
        def route(r):
            if r.request.url.startswith(origin+'/'):r.continue_()
            else:external.append(r.request.url);r.abort()
        context.route('**/*',route)
        page=context.new_page();page.goto(origin)
        assert page.locator('#convert').is_disabled()
        doc=ezdxf.new('R2013');doc.units=4;doc.modelspace().add_circle((25,30),5)
        path=Path(td)/'in.dxf';doc.saveas(path)
        page.select_option('#operation','dxf-svg');page.locator('#source').set_input_files(str(path))
        page.click('#convert');page.wait_for_selector('#result',state='visible')
        assert page.locator('#preview').is_visible()
        def download(selector,name):
            with page.expect_download() as info:page.click(selector)
            target=Path(td)/name;info.value.save_as(target);return target.read_bytes()
        svg=download('#download','out.svg');record=json.loads(download('#report','report.json'))
        assert b'<circle cx="25" cy="-30" r="5"/>' in svg
        assert record['validation']['status']=='unverified'
        assert record['input']['sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
        assert record['output']['sha256']==hashlib.sha256(svg).hexdigest()
        print('PASS actual DXF to SVG download and processing record')
        page.select_option('#operation','svg-dxf');assert page.locator('#result').is_hidden()
        page.locator('#source').set_input_files({'name':'out.svg','mimeType':'image/svg+xml','buffer':svg})
        page.click('#convert');page.wait_for_selector('#result',state='visible')
        result=download('#download','out.dxf');d=ezdxf.read(io.StringIO(result.decode()))
        audit=d.audit();assert not audit.errors and not audit.fixes
        circle,=d.modelspace();assert circle.dxf.radius==5 and d.units==4
        print('PASS SVG to DXF actual download and independent audit')
        page.locator('#source').set_input_files({'name':'bad.svg','mimeType':'image/svg+xml','buffer':b'<script/>'})
        page.click('#convert');page.wait_for_function("document.querySelector('#status').textContent.startsWith('Rejected:')")
        assert page.locator('#result').is_hidden() and not page.locator('#download').get_attribute('href')
        print('PASS invalid input and stale output removal')
        page.locator('#source').set_input_files({'name':'ok.svg','mimeType':'image/svg+xml','buffer':svg})
        page.evaluate("()=>{document.querySelector('#convert').click();document.querySelector('#cancel').click();}")
        assert 'Cancelled' in page.locator('#status').inner_text()
        assert page.locator('#result').is_hidden()
        page.click('#convert');page.wait_for_selector('#result',state='visible')
        print('PASS immediate cancellation and recovery')
        assert not external,external
        assert all(x in paths or x=='/favicon.ico' for x in requests),requests
        print('PASS restricted asset requests, no observed external network',browser.version)
        browser.close()
finally:server.shutdown();server.server_close()
