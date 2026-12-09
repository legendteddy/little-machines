"""Synthetic, non-confidential CAD fixture and baseline check (ezdxf 1.4.4)."""
import argparse
import json
from pathlib import Path
import ezdxf
from ezdxf import units


def generate(path):
    doc = ezdxf.new('R2013')
    doc.units = units.MM
    for name in ('PROFILE', 'DRILL', 'GROOVE', 'REFERENCE'):
        doc.layers.new(name)
    m = doc.modelspace()
    m.add_lwpolyline([(0, 0), (600, 0), (600, 400), (0, 400)], close=True, dxfattribs={'layer': 'PROFILE'})
    m.add_circle((32, 37), 2.5, dxfattribs={'layer': 'DRILL'})
    m.add_circle((568, 37), 2.5, dxfattribs={'layer': 'DRILL'})
    m.add_line((18, 100), (582, 100), dxfattribs={'layer': 'GROOVE'})
    m.add_arc((300, 200), 50, 0, 90, dxfattribs={'layer': 'REFERENCE'})
    doc.saveas(path)


def inspect(path):
    doc = ezdxf.readfile(path)
    audit = doc.audit()
    m = doc.modelspace()
    entities = list(m)
    assert not audit.errors and not audit.fixes, 'DXF audit found errors or repairs'
    assert doc.units == units.MM, 'Expected millimetres'
    assert len(entities) == 5, 'Unexpected entity count'
    profile, = m.query('LWPOLYLINE[layer=="PROFILE"]')
    assert profile.closed and list(profile.get_points('xy')) == [(0, 0), (600, 0), (600, 400), (0, 400)], 'Profile differs'
    circles = sorted((tuple(e.dxf.center), e.dxf.radius) for e in m.query('CIRCLE[layer=="DRILL"]'))
    assert circles == [((32.0,37.0,0.0),2.5),((568.0,37.0,0.0),2.5)], 'Drilling geometry differs'
    line, = m.query('LINE[layer=="GROOVE"]')
    assert {tuple(line.dxf.start),tuple(line.dxf.end)} == {(18.0,100.0,0.0),(582.0,100.0,0.0)}, 'Groove differs'
    arc, = m.query('ARC[layer=="REFERENCE"]')
    assert tuple(arc.dxf.center) == (300.0,200.0,0.0) and arc.dxf.radius == 50 and arc.dxf.start_angle == 0 and arc.dxf.end_angle == 90, 'Arc differs'
    return {'status':'pass','validator':'ezdxf '+ezdxf.__version__,'version':doc.dxfversion,'units':'mm','entities':len(entities),'profile_mm':[600,400],'audit_errors':len(audit.errors),'audit_fixes':len(audit.fixes)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('path', type=Path)
    parser.add_argument('--generate', action='store_true')
    args = parser.parse_args()
    if args.generate:
        if args.path.exists():
            parser.error('Refusing to overwrite an existing file')
        generate(args.path)
    print(json.dumps(inspect(args.path), indent=2))
