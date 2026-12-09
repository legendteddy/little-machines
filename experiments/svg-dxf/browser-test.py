"""Run the independent geometry suite against actual offline browser conversion."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
from test import run_tests

HERE=Path(__file__).resolve().parent
requests=[]
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        requests.append(self.path)
        if self.path=='/':body=b'<!doctype html><input type="file" id="source">';mime='text/html'
        elif self.path in ('/worker.mjs','/svg-dxf.mjs'):body=(HERE/self.path[1:]).read_bytes();mime='text/javascript'
        else:self.send_error(404);return
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; worker-src 'self'; connect-src 'none'; base-uri 'none'; object-src 'none'; form-action 'none'")
        self.end_headers();self.wfile.write(body)
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        context=browser.new_context(service_workers='block')
        origin=f'http://127.0.0.1:{server.server_port}'
        external=[]
        def route(r):
            if r.request.url.startswith(origin+'/'):r.continue_()
            else:external.append(r.request.url);r.abort()
        context.route('**/*',route)
        page=context.new_page();page.goto(origin)
        page.evaluate('''()=>new Promise((ok,fail)=>{const w=window.worker=new Worker('/worker.mjs',{type:'module'});const t=setTimeout(()=>fail(Error('init timeout')),5000);w.onmessage=({data})=>{clearTimeout(t);data.ready?ok():fail(Error('not ready'));};w.onerror=e=>{clearTimeout(t);fail(Error(e.message));};})''')
        context.set_offline(True);initial=len(requests)
        def convert(s):
            page.locator('#source').set_input_files({'name':'reference.svg','mimeType':'image/svg+xml','buffer':s.encode('ascii')})
            return page.evaluate('''async()=>{const b=await document.querySelector('#source').files[0].arrayBuffer();return new Promise((ok,fail)=>{const w=window.worker;const t=setTimeout(()=>{w.terminate();fail(Error('conversion timeout'));},5000);w.onmessage=({data})=>{clearTimeout(t);ok(data);};w.postMessage(b,[b]);});}''')
        run_tests(convert)
        assert len(requests)==initial and not external
        print('PASS offline worker, zero observed network requests',browser.version)
        page.evaluate('()=>window.worker.terminate()');browser.close()
finally:
    server.shutdown();server.server_close()
