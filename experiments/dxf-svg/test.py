"""Independent fixture generation and Chromium geometry checks, no network service."""
import json
import math
import subprocess
import tempfile
from pathlib import Path
import ezdxf
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent

def convert(path):
    script="import {dxfToSvg} from './dxf-svg.mjs';import {readFileSync} from 'node:fs';try{console.log(JSON.stringify(dxfToSvg(readFileSync(process.argv[1]))));}catch(e){console.log(JSON.stringify({error:e.message}));}"
    return json.loads(subprocess.check_output(['node','--input-type=module','-e',script,str(path)],cwd=HERE,text=True))

def fixture(path,units=4,case='valid'):
    doc=ezdxf.new('R2013');doc.units=units
    m=doc.modelspace()
    m.add_lwpolyline([(0,0),(600,0),(600,400),(0,400)],close=True)
    m.add_circle((32,37),2.5)
    m.add_line((18,100),(582,100))
    m.add_arc((300,200),50,350,280)
    if case=='text':m.add_text('untrusted text <script>alert(1)</script>')
    if case=='width':m.add_lwpolyline([(0,0,2,2),(20,20,0,0)],format='xyse')
    if case=='3d':m.add_line((0,0,1),(10,10,1))
    if case=='hidden':m.add_line((0,0),(10,10),dxfattribs={'invisible':1})
    if case=='paper':doc.layout().add_line((0,0),(10,10))
    if case=='offlayer':
        layer=doc.layers.new('HIDDEN');layer.off();m.add_line((0,0),(10,10),dxfattribs={'layer':'HIDDEN'})
    if case=='insert':
        block=doc.blocks.new('NESTED_PROFILE')
        block.add_line((0,0),(20,20))
        m.add_blockref('NESTED_PROFILE',(30,35),dxfattribs={'rotation':90,'xscale':2,'yscale':0.5})
    if case=='spline':m.add_spline([(0,0),(10,10),(20,0)])
    if case=='ellipse':m.add_ellipse((25,25),major_axis=(20,4),ratio=0.5)
    if case=='tilted':m.add_circle((2,3),4,dxfattribs={'extrusion':(0,1,0)})
    doc.saveas(path)

def approx(a,b,tol=1e-6):assert abs(a-b)<=tol,(a,b)

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    root=Path(tmp)
    browser=pw.chromium.launch()
    page=browser.new_page()
    page.route('**/*',lambda route:route.abort())
    for units,scale in [(4,1),(1,25.4)]:
        path=root/'reference.dxf';fixture(path,units)
        result=convert(path);assert 'error' not in result,result
        assert result['report']['status']=='unverified'
        assert result['report']['entityCounts']=={'LINE':1,'CIRCLE':1,'ARC':1,'LWPOLYLINE':1}
        page.set_content(result['svg'])
        actual=page.evaluate('''() => {const svg=document.querySelector('svg');const el=[...svg.querySelectorAll('path,circle')];const a=el[3];return {width:svg.getAttribute('width'),height:svg.getAttribute('height'),viewBox:svg.getAttribute('viewBox'),lengths:el.map(x=>x.getTotalLength()),arcPoints:[0,.25,.5,.75,1].map(f=>{const p=a.getPointAtLength(f*a.getTotalLength());return [p.x,p.y]}),circle:[el[1].cx.baseVal.value,el[1].cy.baseVal.value,el[1].r.baseVal.value],count:el.length}}''')
        assert actual['count']==4
        approx(float(actual['width'][:-2]),600*scale+2)
        approx(float(actual['height'][:-2]),400*scale+2)
        approx(actual['lengths'][0],2000);approx(actual['lengths'][2],564)
        assert actual['circle']==[32,-37,2.5]
        approx(actual['lengths'][3],50*math.radians(290),.15)
        for f,(x,y) in zip([0,.25,.5,.75,1],actual['arcPoints']):
            a=math.radians(350+290*f)
            approx(x,300+50*math.cos(a),.15);approx(y,-(200+50*math.sin(a)),.15)
        print('PASS scale and geometry',units,actual['lengths'])
    for case,err in [('text','UNSUPPORTED_ENTITY:TEXT'),('width','POLYLINE_WIDTH_OR_ELEVATION'),('3d','NONPLANAR_ENTITY'),('hidden','LAYER_VISIBILITY_UNSUPPORTED'),('paper','PAPER_SPACE'),('offlayer','LAYER_VISIBILITY_UNSUPPORTED'),('insert','UNSUPPORTED_ENTITY:INSERT'),('spline','UNSUPPORTED_ENTITY:SPLINE'),('ellipse','UNSUPPORTED_ENTITY:ELLIPSE'),('tilted','NONPLANAR_ENTITY')]:
        path=root/'negative.dxf';fixture(path,case=case);assert convert(path)=={'error':err},(case,convert(path));print('PASS rejection',case)
    path=root/'negative.dxf';fixture(path,units=0);assert convert(path)=={'error':'UNITS_UNSUPPORTED'}
    path.write_bytes(b'0\nSECTION\n2\nENTITIES\n');assert 'error' in convert(path)
    path.write_bytes(b'AutoCAD Binary DXF\x00');assert convert(path)=={'error':'ASCII_ONLY'}
    path.write_bytes(b' '*2097153);assert convert(path)=={'error':'INPUT_SIZE'}
    print('PASS unitless, truncated, binary and oversized rejection')
    browser.close()
