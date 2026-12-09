"""Independent dimensions and topology after the two limited converters; not lossless CAD."""
import io,json,subprocess,tempfile,math
from pathlib import Path
import ezdxf
from test import approx
with tempfile.TemporaryDirectory() as tmp:
    for units,scale in [(4,1),(1,25.4)]:
        p=Path(tmp)/'source.dxf'
        doc=ezdxf.new('R2013');doc.units=units
        m=doc.modelspace()
        m.add_lwpolyline([(0,0),(100,0),(100,80),(0,80)],close=True)
        m.add_circle((30,40),5)
        m.add_lwpolyline([(20,30,.5),(40,30,0)],format='xyb')
        doc.saveas(p)
        js="import {dxfToSvg} from '../dxf-svg/dxf-svg.mjs';import {svgToDxf} from './svg-dxf.mjs';import {readFileSync} from 'node:fs';console.log(JSON.stringify(svgToDxf(new TextEncoder().encode(dxfToSvg(readFileSync(process.argv[1])).svg))));"
        result=json.loads(subprocess.check_output(['node','--input-type=module','-e',js,str(p)],text=True))
        out=ezdxf.read(io.StringIO(result['dxf']));audit=out.audit()
        assert not audit.errors and not audit.fixes and out.units==4
        rect,circle,arc=list(out.modelspace());assert rect.closed and len(rect)==4 and not arc.closed
        for x,y in zip(rect.get_points('xy'),[(1,1),(100*scale+1,1),(100*scale+1,80*scale+1),(1,80*scale+1)]):
            approx(x[0],y[0]);approx(x[1],y[1])
        for x,y in zip(circle.dxf.center,(30*scale+1,40*scale+1,0)):approx(x,y)
        approx(circle.dxf.radius,5*scale)
        for v,expected in zip(arc.get_points('xyb'),[(20*scale+1,30*scale+1,.5),(40*scale+1,30*scale+1,0)]):
            for x,y in zip(v,expected):approx(x,y)
        print('PASS limited DXF SVG DXF physical geometry and documented translation',units)
