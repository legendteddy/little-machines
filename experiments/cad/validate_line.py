"""Check output against upstream AutoCAD Line.txt rounded coordinates."""
import json
import sys
import math
import ezdxf

doc = ezdxf.readfile(sys.argv[1])
audit = doc.audit()
assert not audit.errors and not audit.fixes, 'DXF audit errors or fixes'
entities = list(doc.modelspace())
assert len(entities) == 1 and entities[0].dxftype() == 'LINE'
line = entities[0]
assert line.dxf.layer == '0'
# AutoCAD listing is rounded to 4-5 decimals, not a CNC tolerance.
expected = ((21.6078, 2.81192, 0), (11.0307, 16.6375, 0))
actual = (tuple(line.dxf.start), tuple(line.dxf.end))
deviation = max(abs(a-b) for p,q in zip(actual, expected) for a,b in zip(p,q))
assert math.isfinite(deviation) and deviation <= 0.0001, f'Line coordinates differ: {actual}'
print(json.dumps({'status':'pass','validator':ezdxf.__version__,'entity':'LINE','layer':line.dxf.layer,'max_coordinate_deviation_drawing_units':deviation,'units':doc.units,'reference':'upstream rounded AutoCAD listing','audit_errors':len(audit.errors),'audit_fixes':len(audit.fixes)}))
