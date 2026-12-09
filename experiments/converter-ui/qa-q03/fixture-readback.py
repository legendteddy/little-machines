import json
import math
import subprocess
import io
from pathlib import Path
from xml.etree import ElementTree as ET

import ezdxf

UI = Path(__file__).resolve().parent.parent
NODE = """
import {readFileSync} from 'node:fs';
import {runOperation,validateResult,SCHEMA_VERSION} from './operations.mjs';
const bytes=Uint8Array.from(readFileSync(0)).buffer;
const req={schemaVersion:SCHEMA_VERSION,operation:process.argv[1],bytes,includeLab:true,checksum:false};
const r=await runOperation(req,'node');validateResult(r,req,bytes.byteLength,'node');
console.log(JSON.stringify({output:new TextDecoder().decode(r.output),record:r.record,bounds:r.bounds}));
"""
def run(op, data):
    return json.loads(subprocess.check_output(
        ['node', '--input-type=module', '-e', NODE, op], cwd=UI, input=data.encode('ascii')))
def eq(actual, expected):
    assert math.isclose(actual, expected, rel_tol=0, abs_tol=1e-8), (actual, expected)
def seq(actual, expected):
    assert len(actual) == len(expected)
    for a,b in zip(actual,expected):
        eq(float(a),b)

# Original synthetic fixtures. Analytic expectations independent of both converters.
for unit, scale in [(4,1), (1,25.4)]:
    doc = ezdxf.new('R2013')
    doc.units = unit
    m=doc.modelspace()
    m.add_line((10,20),(30,20))
    m.add_circle((50,40),5)
    m.add_arc((70,30),10,0,90)
    m.add_lwpolyline([(10,10,.5),(30,10,0),(30,20,0)],format='xyb')
    stream=io.StringIO()
    doc.write(stream)
    source=stream.getvalue()
    result=run('dxf-svg',source)
    root=ET.fromstring(result['output'])
    ns='{http://www.w3.org/2000/svg}'
    assert root.tag==ns+'svg'
    line,circle,arc,poly=list(root[0])
    assert line.tag==arc.tag==poly.tag==ns+'path' and circle.tag==ns+'circle'
    assert line.attrib['d']=='M 10 -20 L 30 -20'
    seq([circle.attrib[k] for k in ('cx','cy','r')],[50,-40,5])
    tokens=arc.attrib['d'].split()
    assert tokens[0]=='M' and tokens[3]=='A'
    seq(tokens[1:3],[80,-30]);seq(tokens[4:],[10,10,0,0,0,70,-40])
    assert poly.attrib['d']=='M 10 -10 A 12.5 12.5 0 0 0 30 -10 L 30 -20'
    seq(result['bounds'],[10,5,80,45])
    eq(float(root.attrib['width'][:-2]),70*scale+2)
    eq(float(root.attrib['height'][:-2]),40*scale+2)
    meta=json.loads(run('dxf-inspect',source)['output'])
    assert meta['version']=='AC1027' and meta['unitCode']==unit
    assert meta['entityCounts']=={'LINE':1,'CIRCLE':1,'ARC':1,'LWPOLYLINE':1}
    print('PASS actual forward operation, XML/analytic geometry, independent metadata oracle',unit)

for units,scale in [('mm',1),('in',25.4)]:
    source=(f'<svg xmlns="http://www.w3.org/2000/svg" width="100{units}" height="80{units}" '
            'viewBox="0 0 100 80" fill="none" stroke="black">'
            '<line x1="10" y1="20" x2="30" y2="20"/>'
            '<circle cx="50" cy="40" r="5"/>'
            '<path d="M 30 40 A 12.5 12.5 0 0 0 50 40"/>'
            '<path d="M 30 40 L 50 40 A 10 10 0 0 1 30 40 Z"/></svg>')
    result=run('svg-dxf',source)
    doc=ezdxf.read(io.StringIO(result['output']))
    audit=doc.audit()
    assert not audit.errors and not audit.fixes
    assert doc.dxfversion=='AC1015' and doc.units==4
    line,circle,arc,closed=list(doc.modelspace())
    assert [e.dxftype() for e in (line,circle,arc,closed)]==['LINE','CIRCLE','LWPOLYLINE','LWPOLYLINE']
    seq(line.dxf.start,[10*scale,60*scale,0])
    seq(line.dxf.end,[30*scale,60*scale,0])
    seq(circle.dxf.center,[50*scale,40*scale,0]);eq(circle.dxf.radius,5*scale)
    assert not arc.closed and closed.closed and len(arc)==len(closed)==2
    a,b=arc.get_points('xyb');seq(a,[30*scale,40*scale,.5]);seq(b,[50*scale,40*scale,0])
    a,b=closed.get_points('xyb');seq(a,[30*scale,40*scale,0]);seq(b,[50*scale,40*scale,-1])
    print('PASS actual reverse operation, independent ezdxf read/audit and analytic geometry',units)

print('PASS 4 synthetic operation fixtures; no full-document or manufacturing fidelity claim')
