"""Independent analytic checks of exact planar converter outputs and CAD import."""
import argparse
import json
import math
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
import ezdxf
from reverse_qa import generate, CASES, require, sha
from cad_import import acad_readback

def check_dxf(path):
    d = ezdxf.readfile(path)
    a = d.audit()
    require(not a.errors and not a.fixes, "audit errors/fixes")
    require(d.units == 4 and d.dxfversion == "AC1015", "version/units")
    m = d.modelspace()
    require(len(m) == 3, "entity count")
    l, = m.query("LINE")
    c, = m.query("CIRCLE")
    p, = m.query("LWPOLYLINE")
    require(tuple(l.dxf.start) == (10, 60, 0) and tuple(l.dxf.end) == (30, 60, 0), "line")
    require(tuple(c.dxf.center) == (50, 40, 0) and c.dxf.radius == 5, "circle")
    pts = p.get_points("xyb")
    require(not p.closed and len(pts) == 2 and
            tuple(pts[0][:2]) == (30, 40) and tuple(pts[1][:2]) == (50, 40)
            and math.isclose(pts[0][2], .5, rel_tol=0, abs_tol=1e-12) and pts[1][2] == 0,
            "arc geometry")
    return {"sha256": sha(path), "audit_errors": 0, "audit_fixes": 0, "entity_count": 3}

def check_svg(path):
    root = ET.parse(path).getroot()
    ns = "{http://www.w3.org/2000/svg}"
    require(root.tag == ns+"svg" and set(root.attrib) == {"width", "height", "viewBox"}, "root")
    require(root.attrib == {"width": "34mm", "height": "18mm", "viewBox": "-1 -17 34 18"}, "viewport")
    require(len(root) == 1 and root[0].tag == ns+"g", "group")
    group = root[0]
    require(group.attrib == {"fill": "none", "stroke": "black", "stroke-width": "0.15"}, "style")
    require(len(group) == 2, "shape count")
    require(group[0].tag == ns+"path" and group[0].attrib == {"d": "M 0 0 L 32 -16"}, "line")
    require(group[1].tag == ns+"circle" and group[1].attrib == {"cx": "8", "cy": "-8", "r": "4"}, "circle")
    require(not any(len(e) or (e.text or "").strip() for e in group), "unexpected content")
    return {"sha256": sha(path), "independent_xml": True, "shape_count": 2}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--acad", type=Path)
    a = p.parse_args()
    root = a.directory.resolve()
    root.mkdir(parents=True, exist_ok=False)
    for case in CASES:
        generate(case).saveas(root/(case+".dxf"))
    d = ezdxf.new("R2000")
    d.units = 4
    d.modelspace().add_line((0, 0), (32, 16))
    d.modelspace().add_circle((8, 8), 4)
    d.saveas(root/"source.dxf")
    result = subprocess.run(["node", str(Path(__file__).with_name("planar.mjs")), str(root)],
                   check=False, timeout=30)
    print(json.dumps({"planar_dxf": check_dxf(root/"planar.dxf"),
                      "planar_svg": check_svg(root/"planar.svg")}))
    if a.acad:
        evidence = acad_readback(root/"planar.dxf", a.acad, root/"planar-acad.dxf", root/"planar-acad.log")
        print(json.dumps({"acad_import": evidence, "readback": check_dxf(root/"planar-acad.dxf")}))
    else:
        print("CAD application compatibility NOT TESTED")
    if result.returncode: raise SystemExit(result.returncode)

if __name__ == "__main__":
    main()
