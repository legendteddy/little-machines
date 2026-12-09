"""Independent ezdxf audit and analytic geometry tests for the narrow SVG subset."""
import io,json,math,subprocess
import ezdxf
from ezdxf.math import bulge_to_arc

JS="import {svgToDxf} from './svg-dxf.mjs';import {readFileSync} from 'node:fs';try{console.log(JSON.stringify(svgToDxf(readFileSync(0))))}catch(e){console.log(JSON.stringify({error:e.message}))}"
def convert(s):
    return json.loads(subprocess.check_output(['node','--input-type=module','-e',JS],input=s.encode('ascii')))
def svg(body,width='100mm',height='80mm',vb='0 0 100 80',extra=''):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{vb}" {extra}><g fill="none" stroke="black" stroke-width="0.15">{body}</g></svg>'
def checked(convert,s):
    r=convert(s);assert 'error' not in r,r
    d=ezdxf.read(io.StringIO(r['dxf']));a=d.audit();assert not a.errors and not a.fixes,[(x.code,x.message) for x in a.errors+a.fixes]
    assert d.units==4 and d.dxfversion=='AC1015';return d

def approx(x,y):assert math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-7),(x,y)
def run_tests(convert):
    for w,h,scale in [('100mm','80mm',1),('100in','80in',25.4)]:
        d=checked(convert,svg('<line x1="10" y1="20" x2="30" y2="20"/><circle cx="50" cy="40" r="5"/><rect x="10" y="10" width="20" height="15"/><polygon points="10 30 20 30 20 40"/>',w,h))
        line,circle,rect,polygon=list(d.modelspace());assert line.dxftype()=='LINE' and circle.dxftype()=='CIRCLE'
        for x,y in zip(line.dxf.start,(10*scale,60*scale,0)):approx(x,y)
        for x,y in zip(line.dxf.end,(30*scale,60*scale,0)):approx(x,y)
        for x,y in zip(circle.dxf.center,(50*scale,40*scale,0)):approx(x,y)
        approx(circle.dxf.radius,5*scale);assert rect.closed and polygon.closed
        assert len(rect)==4 and len(polygon)==3
        assert all(math.isclose(a,b,abs_tol=1e-7) for p,q in zip(rect.get_points('xy'),[(10*scale,70*scale),(30*scale,70*scale),(30*scale,55*scale),(10*scale,55*scale)]) for a,b in zip(p,q))
        print('PASS physical units, line, circle, rectangle, polygon',w)
    for large,sweep,radius in [(0,0,12.5),(0,1,12.5),(0,0,10),(0,1,10),(1,0,12.5),(1,1,12.5)]:
        d=checked(convert,svg(f'<path d="M 30 40 A {radius} {radius} 0 {large} {sweep} 50 40"/>'))
        p,=d.modelspace();points=p.get_points('xyb');assert len(points)==2 and not p.closed
        a,b=points;approx(a[0],30);approx(a[1],40);approx(b[0],50);approx(b[1],40)
        expected=(1 if not sweep else -1)*(1 if radius==10 else 2 if large else .5)
        approx(a[2],expected);approx(b[2],0)
        center,start,end,r=bulge_to_arc(a[:2],b[:2],a[2]);approx(r,radius)
        print('PASS exact circular arc',large,sweep,radius)
    p,=checked(convert,svg('<path d="M 30 40 L 50 40 A 10 10 0 0 0 30 40 Z"/>')).modelspace()
    assert p.closed and len(p)==2;approx(p.get_points('b')[1][0],1);print('PASS closing arc topology')
    p,=checked(convert,svg('<polyline points="10 20 30 20 30 40"/>')).modelspace();assert not p.closed and len(p)==3;print('PASS open polyline')
    for body,err in [('<script/>','UNSUPPORTED_ELEMENT'),('<image href="https://example.test/a.png"/>','UNSUPPORTED_ELEMENT'),('<use href="#a"/>','UNSUPPORTED_ELEMENT'),('<path d="M 1 1 C 2 2 3 3 4 4"/>','PATH_COMMAND'),('<path d="M 1 1 A 2 3 0 0 0 2 2"/>','ARC_SUBSET'),('<path d="M 10 10 A 1 1 0 0 0 50 50"/>','ARC_RADIUS_RESCALE'),('<circle cx="50" cy="40" r="5" transform="scale(2)"/>','UNSUPPORTED_ATTRIBUTE'),('<circle cx="50" cy="40" r="5" fill="red"/>','CENTRELINE_STYLE'),('<circle cx="50" cy="40" r="5" onload="alert(1)"/>','UNSUPPORTED_ATTRIBUTE'),('<circle cx="0" cy="0" r="5"/>','VIEWPORT_CLIPPING'),('<path d="M 0 0 L 0 0"/>','DEGENERATE_SEGMENT'),('<circle cx="10" cx="20" cy="10" r="2"/>','ATTRIBUTE_SYNTAX')]:
        r=convert(svg(body));assert r=={'error':err},(body,r);print('PASS rejection',body[:55],r['error'])
    for s in [svg('<circle cx="50" cy="40" r="5"/>',width='100px'),svg('<circle cx="50" cy="40" r="5"/>',height='90mm'), '<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg>&x;</svg>', svg('<circle cx="50" cy="40" r="5"/>')[:-6],svg('<path d="M 0 0 L 1 1"/>',extra='style="display:none"'), ' '*2097153]:
        assert 'error' in convert(s);print('PASS malformed, unsafe, or ambiguous input rejection')
    # Analytic oracle: the source vertices differ, while 1e9 - y rounds both
    # mapped Y coordinates to the same double. Emitting this polyline loses a segment.
    collapsed = svg('<polyline points="50 0 50 0.00000001"/>',
                    width='1000000000mm', height='1000000000mm', vb='0 0 1000000000 1000000000')
    assert convert(collapsed) == {'error':'DEGENERATE_SEGMENT'}
    print('PASS mapped polyline collapse rejection')
    print('PASS ALL: 10 geometry cases, 20 rejection cases')

if __name__=="__main__": run_tests(convert)
