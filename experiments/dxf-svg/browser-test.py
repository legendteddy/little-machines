"""Real browser conversion, independent ezdxf bulge geometry and strict CSP."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import math
import tempfile
import ezdxf
from ezdxf.math import bulge_to_arc
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
CSP="default-src 'none'; script-src 'self'; worker-src 'self'; connect-src 'none'; base-uri 'none'; object-src 'none'; form-action 'none'"
requests=[]
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        requests.append(self.path)
        if self.path=='/':
            body=b'<!doctype html><input type="file" id="source">'
            mime='text/html'
        elif self.path in ('/browser-worker.mjs','/dxf-svg.mjs'):
            body=(HERE/self.path[1:]).read_bytes();mime='text/javascript'
        else:
            self.send_error(404);return
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Security-Policy',CSP)
        self.end_headers();self.wfile.write(body)
    def log_message(self,*args):pass

server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
Thread(target=server.serve_forever,daemon=True).start()
try:
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        browser=pw.chromium.launch()
        context=browser.new_context(service_workers='block')
        origin=f'http://127.0.0.1:{server.server_port}'
        external=[]
        def route(r):
            if r.request.url.startswith(origin+'/'):r.continue_()
            else:external.append(r.request.url);r.abort()
        context.route('**/*',route)
        page=context.new_page();page.goto(origin)
        page.evaluate('''()=>new Promise((ok,fail)=>{const w=window.worker=new Worker('/browser-worker.mjs',{type:'module'});const t=setTimeout(()=>fail(Error('init timeout')),5000);w.onmessage=({data})=>{clearTimeout(t);data.ready?ok():fail(Error('not ready'));};w.onerror=e=>{clearTimeout(t);fail(Error(e.message));};})''')
        context.set_offline(True)
        initial=len(requests)
        def convert(path):
            page.locator('#source').set_input_files(str(path))
            return page.evaluate('''async()=>{const b=await document.querySelector('#source').files[0].arrayBuffer();return new Promise((ok,fail)=>{const w=window.worker;const t=setTimeout(()=>fail(Error('conversion timeout')),5000);w.onmessage=({data})=>{clearTimeout(t);ok(data);};w.postMessage(b,[b]);});}''')
        path=Path(tmp)/'input.dxf'
        for bulge in (0.5,-0.5,1,-1,2,-2):
            doc=ezdxf.new('R2013');doc.units=4
            doc.modelspace().add_lwpolyline([(0,0,bulge),(20,0,0)],format='xyb')
            doc.saveas(path);result=convert(path)
            assert 'error' not in result,result
            center,start,end,radius=bulge_to_arc((0,0),(20,0),bulge)
            sweep=(end-start)%(2*math.pi)
            actual=page.evaluate('''svg=>{const doc=new DOMParser().parseFromString(svg,'image/svg+xml');const p=document.importNode(doc.documentElement,true);document.body.append(p);const e=p.querySelector('path');const n=e.getTotalLength();const samples=[0,.25,.5,.75,1].map(f=>{const p=e.getPointAtLength(f*n);return [p.x,p.y]});p.remove();return {n,samples};}''',result['svg'])
            assert abs(actual['n']-radius*sweep)<.05,(bulge,actual)
            for f,(x,y) in zip((0,.25,.5,.75,1),actual['samples']):
                angle=start+sweep*(f if bulge>0 else 1-f)
                expected=(center.x+radius*math.cos(angle),-center.y-radius*math.sin(angle))
                assert math.dist((x,y),expected)<.05,(bulge,f,(x,y),expected)
            angles=[start,end]+[a for a in (0,math.pi/2,math.pi,3*math.pi/2) if (a-start)%(2*math.pi)<=sweep]
            xs=[center.x+radius*math.cos(a) for a in angles];ys=[center.y+radius*math.sin(a) for a in angles]
            assert all(abs(a-b)<1e-7 for a,b in zip(result['report']['bounds'],[min(xs),min(ys),max(xs),max(ys)])),(bulge,result['report'])
            print('PASS browser bulge',bulge)
        doc=ezdxf.new('R2013');doc.units=4
        doc.modelspace().add_lwpolyline([(0,0,0),(20,0,1)],format='xyb',close=True);doc.saveas(path)
        result=convert(path);assert 'error' not in result,result
        assert all(abs(a-b)<1e-7 for a,b in zip(result['report']['bounds'],[0,0,20,10])),result
        assert ' Z"' in result['svg'];print('PASS closed final-segment arc')
        doc=ezdxf.new('R2013');doc.units=4
        doc.modelspace().add_lwpolyline([(0,0),(0,0)],format='xy');doc.saveas(path)
        assert convert(path)=={'error':'DEGENERATE_POLYLINE'}
        path.write_bytes(b'bad');assert 'error' in convert(path)
        print('PASS malformed and degenerate rejection')
        assert len(requests)==initial and not external,(requests,external)
        print('PASS offline worker, zero observed network requests',browser.version)
        page.evaluate('()=>window.worker.terminate()');browser.close()
finally:
    server.shutdown();server.server_close()
