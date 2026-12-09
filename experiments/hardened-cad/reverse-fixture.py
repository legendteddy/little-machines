"""Generate original R2000 fixtures; validate round-trip against analytic source geometry."""
import sys,json
import ezdxf
from pathlib import Path
def generate(path, version='R2000'):
    assert not Path(path).exists()
    d=ezdxf.new(version);d.units=4
    d.layers.new('PROFILE');d.layers.new('DRILL')
    m=d.modelspace()
    m.add_line((0,0),(100,50),dxfattribs={'layer':'PROFILE'})
    m.add_circle((20,30),5,dxfattribs={'layer':'DRILL'})
    m.add_lwpolyline([(0,0),(120,0),(120,80),(0,80)],close=True,dxfattribs={'layer':'PROFILE'})
    m.add_arc((60,40),10,20,180,dxfattribs={'layer':'PROFILE'})
    d.saveas(path)
def check(path, oracle='same-engine-decoder-only'):
    d=ezdxf.readfile(path);audit=d.audit()
    assert not audit.errors and not audit.fixes,('audit',len(audit.errors),len(audit.fixes))
    assert d.units==4,('units',d.units)
    m=d.modelspace();assert len(m)==4
    l,=m.query('LINE');assert l.dxf.layer=='PROFILE' and tuple(l.dxf.start)==(0,0,0) and tuple(l.dxf.end)==(100,50,0)
    c,=m.query('CIRCLE');assert c.dxf.layer=='DRILL' and tuple(c.dxf.center)==(20,30,0) and c.dxf.radius==5
    p,=m.query('LWPOLYLINE');assert p.closed and p.dxf.layer=='PROFILE' and list(p.get_points('xy'))==[(0,0),(120,0),(120,80),(0,80)]
    a,=m.query('ARC');assert a.dxf.layer=='PROFILE' and tuple(a.dxf.center)==(60,40,0) and a.dxf.radius==10 and a.dxf.start_angle==20 and a.dxf.end_angle==180
    print(json.dumps({'status':'limited-roundtrip-geometry-pass','units':'mm','entities':4,'audit_errors':0,'audit_fixes':0,'dwg_source_oracle':oracle}))
if __name__=='__main__':
    (generate if sys.argv[1]=='generate' else check)(*sys.argv[2:])
