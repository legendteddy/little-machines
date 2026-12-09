"""CAD-Q07 focused synthetic layout and actual CAD readback regressions.

No production inputs. Q05 helpers are imported read-only; no weakened criteria.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

import ezdxf

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments/qa/cad-q05"))
from cad_import import acad_readback

JS = """
import {readFileSync} from 'node:fs';
import {runOperation,problem,SCHEMA_VERSION,failureRecord} from './experiments/converter-ui/operations.mjs';
const bytes=Uint8Array.from(readFileSync(0)).buffer;
const request={schemaVersion:SCHEMA_VERSION,operation:process.argv[1],bytes,includeLab:true,checksum:true};
try {
 const r=await runOperation(request,'node');
 console.log(JSON.stringify({output:new TextDecoder().decode(r.output),record:r.record}));
} catch(e) {
 console.log(JSON.stringify({error:problem(e),record:failureRecord(request,'node',e,{phase:'processing',inputBytes:bytes.byteLength,elapsedMs:0})}));
}
"""

def run(route, data):
    raw = data.encode("ascii") if isinstance(data, str) else data
    result = subprocess.run(["node", "--input-type=module", "-e", JS, route],
                            input=raw, capture_output=True, cwd=ROOT, check=True, timeout=30)
    r = json.loads(result.stdout)
    if "error" in r:
        assert "output" not in r and r["record"]["output"] is None, r
        assert r["record"]["outcome"] == "failure", r
    else:
        assert r["record"]["input"]["sha256"] == hashlib.sha256(raw).hexdigest()
        assert r["record"]["output"]["sha256"] == hashlib.sha256(r["output"].encode("ascii")).hexdigest()
    return r

def serialize(doc):
    stream = io.StringIO()
    doc.write(stream)
    return stream.getvalue()

def fixture(version="R2000", units=4):
    doc = ezdxf.new(version)
    doc.units = units
    m = doc.modelspace()
    m.add_line((0, 0), (32, 16))
    m.add_circle((8, 8), 4)
    m.add_arc((20, 20), 3, 10, 260)
    m.add_lwpolyline([(0, 10, .5), (20, 10, -.5), (20, 20, 0)], format="xyb")
    doc.layouts.new("QA_NAMED")
    return doc

def positive(doc, label):
    result = run("dxf-svg", serialize(doc))
    assert "error" not in result, (label, result)
    assert result["record"]["details"]["entityCounts"] == {
        "LINE": 1, "CIRCLE": 1, "ARC": 1, "LWPOLYLINE": 1}
    svg = ET.fromstring(result["output"])
    ns = "{http://www.w3.org/2000/svg}"
    shapes = list(svg[0])
    assert len(shapes) == 4 and sum(e.tag == ns+"circle" for e in shapes) == 1
    assert any(" A " in e.get("d", "") for e in shapes)
    print("PASS", label)

def rejected(source, label, expected):
    r = run("dxf-svg", source)
    assert r.get("error", {}).get("code") == expected, (label, r)
    print("PASS rejection", label, expected)

def rewrite(source, section, typ, predicate, change):
    """Mutate one record using raw DXF tags, never let ezdxf repair the mutation."""
    lines = source.splitlines()
    pairs = [(int(k), v.strip()) for k, v in zip(lines[::2], lines[1::2])]
    hits = 0
    current = None
    i = 0
    while i < len(pairs):
        if pairs[i] == (0, "SECTION"):
            current = pairs[i+1][1]
        if pairs[i] == (0, "ENDSEC"):
            current = None
        if current == section and pairs[i] == (0, typ):
            j = i+1
            while j < len(pairs) and pairs[j][0] != 0:
                j += 1
            record = pairs[i:j]
            if predicate(record):
                new = change(record)
                pairs[i:j] = new
                hits += 1
                i += len(new)
                continue
        i += 1
    assert hits == 1, (section, typ, hits)
    return "".join(f"{k}\n{v}\n" for k,v in pairs)

def replace(record, old, new):
    assert record.count(old) == 1, (old, record)
    return [new if p == old else p for p in record]

def check_layout_cases():
    for version, units in [("R2000",4),("R2013",1),("R2018",4)]:
        doc = fixture(version, units)
        positive(doc, f"{version} empty named paper layouts units={units}")
        doc.layouts.set_active_layout("QA_NAMED")
        positive(doc, f"{version} named active empty paper layout")
    doc = fixture()
    doc.layout().add_line((0,0),(10,10))
    rejected(serialize(doc), "active paper LINE", "PAPER_SPACE")
    doc = fixture()
    doc.layout("QA_NAMED").add_circle((4,4), 2)
    rejected(serialize(doc), "nonactive named paper CIRCLE", "PAPER_SPACE")
    doc.layouts.set_active_layout("QA_NAMED")
    rejected(serialize(doc), "named paper switched active", "PAPER_SPACE")
    doc = fixture()
    doc.blocks.new("UNUSED").add_line((0,0),(1,1))
    rejected(serialize(doc), "unreferenced nonempty block", "BLOCK_STRUCTURE_UNSUPPORTED")
    doc = fixture()
    doc.blocks.new("EMPTY")
    rejected(serialize(doc), "unsupported empty ordinary block", "BLOCK_STRUCTURE_UNSUPPORTED")
    doc = fixture()
    base = serialize(doc)
    model = doc.modelspace().block_record_handle
    paper = doc.layout().block_record_handle
    line = next(iter(doc.modelspace()))
    ident = line.dxf.handle
    selected = lambda r: (5, ident) in r
    rejected(rewrite(base,"ENTITIES","LINE",selected,
                     lambda r:replace(r,(330,model),(330,paper))),
             "paper owner without paper flag", "PAPER_SPACE")
    rejected(rewrite(base,"ENTITIES","LINE",selected,
                     lambda r:replace(r,(330,model),(330,"FFFF"))),
             "unknown entity owner", "LAYOUT_STRUCTURE")
    rejected(rewrite(base,"ENTITIES","LINE",selected,
                     lambda r:[p for p in r if p!=(330,model)]),
             "missing entity owner", "MISSING_FIELD")
    rejected(rewrite(base,"ENTITIES","LINE",selected,
                     lambda r:replace(r,(5,ident),(5,model))),
             "duplicate geometry/block handle", "LAYOUT_STRUCTURE")
    rejected(rewrite(base,"BLOCKS","ENDBLK",lambda r:(330,model) in r,
                     lambda r:replace(r,(330,model),(330,paper))),
             "ENDBLK owner mismatch", "LAYOUT_STRUCTURE")
    rejected(rewrite(base,"BLOCKS","BLOCK",lambda r:(330,model) in r,
                     lambda r:replace(r,(2,"*Model_Space"),(2,"*Paper_Space"))),
             "BLOCK name/owner conflict", "LAYOUT_STRUCTURE")
    rejected(rewrite(base,"TABLES","BLOCK_RECORD",lambda r:(5,model) in r,
                     lambda r:[(k,"FFFF" if k==340 else v) for k,v in r]),
             "dangling layout pointer", "LAYOUT_STRUCTURE")
    rejected(rewrite(base,"OBJECTS","LAYOUT",lambda r:(1,"QA_NAMED") in r,
                     lambda r:[(k,"Model" if k==1 and v=="QA_NAMED" else v) for k,v in r]),
             "duplicate/contradictory layout name", "LAYOUT_STRUCTURE")
    rejected(rewrite(base,"OBJECTS","DICTIONARY",lambda r:(3,"QA_NAMED") in r,
                     lambda r:replace(r,(3,"QA_NAMED"),(3,"Model"))),
             "ambiguous layout dictionary name", "LAYOUT_STRUCTURE")

TABLES = {"VPORT","LTYPE","LAYER","STYLE","VIEW","UCS","APPID","DIMSTYLE","BLOCK_RECORD"}

def check_writer(path, scale, strict_tables=True):
    d = ezdxf.readfile(path)
    audit = d.audit()
    assert not audit.errors and not audit.fixes, (audit.errors,audit.fixes)
    assert d.units == 4 and d.dxfversion == "AC1015"
    m = d.modelspace()
    assert len(m) == 3 and all(e.dxf.owner == m.block_record_handle for e in m)
    assert all(len(layout)==0 for layout in d.layouts if layout.name != "Model")
    assert d.appids.has_entry("ACAD")
    assert all(d.linetypes.has_entry(name) for name in ("ByBlock","ByLayer","Continuous"))
    assert d.layers.has_entry("0") and d.styles.has_entry("Standard") and d.dimstyles.has_entry("Standard")
    assert set(d.rootdict["ACAD_LAYOUT"].keys()) == set(d.layout_names())
    if strict_tables:
        t = path.read_text().splitlines()
        pairs = list(zip(map(int,t[::2]),[v.strip() for v in t[1::2]]))
        assert {pairs[i+1][1] for i,p in enumerate(pairs[:-1]) if p == (0,"TABLE")} == TABLES
        # Inspect emitted handles, not ezdxf's additional in-memory default objects.
        seed_index=pairs.index((9,"$HANDSEED"))+1
        assert pairs[seed_index][0]==5
        handles=[int(v,16) for i,(k,v) in enumerate(pairs) if k in (5,105) and i!=seed_index]
        assert len(handles)==len(set(handles)) and int(pairs[seed_index][1],16)>max(handles)
    l, = m.query("LINE")
    c, = m.query("CIRCLE")
    p, = m.query("LWPOLYLINE")
    def near(actual, expected):
        assert len(actual)==len(expected)
        assert all(math.isclose(a,b,rel_tol=0,abs_tol=1e-9) for a,b in zip(actual,expected)), (actual,expected)
    near(l.dxf.start,(10*scale,60*scale,0))
    near(l.dxf.end,(30*scale,60*scale,0))
    near(c.dxf.center,(50*scale,40*scale,0))
    near((c.dxf.radius,),(5*scale,))
    assert not p.closed
    pts=p.get_points("xyb")
    assert len(pts)==3
    for a,b in zip(pts,[(30*scale,40*scale,.5),(50*scale,40*scale,-.5),(70*scale,40*scale,0)]):
        near(a,b)
    return {"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"audit_errors":0,"audit_fixes":0}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--acad",type=Path,required=True)
    args=parser.parse_args()
    root=args.directory.resolve()
    root.mkdir(parents=True,exist_ok=False)
    assert ezdxf.__version__=="1.4.4"
    check_layout_cases()
    for unit,scale in [("mm",1),("in",25.4)]:
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="100{unit}" height="80{unit}" viewBox="0 0 100 80"><g fill="none" stroke="black"><line x1="10" y1="20" x2="30" y2="20"/><circle cx="50" cy="40" r="5"/><path d="M 30 40 A 12.5 12.5 0 0 0 50 40 A 12.5 12.5 0 0 1 70 40"/></g></svg>'
        r=run("svg-dxf",svg)
        assert "error" not in r,r
        assert r["record"]["validation"]["status"]=="unverified"
        source=root/f"{unit}.dxf"
        source.write_bytes(r["output"].encode("ascii"))
        pre=check_writer(source,scale)
        out,log=root/f"{unit}-acad.dxf",root/f"{unit}-acad.log"
        acad=acad_readback(source,args.acad,out,log)
        post=check_writer(out,scale,False)
        # The actual CAD application's output also satisfies the stricter forward graph.
        forward=run("dxf-svg",out.read_bytes())
        assert "error" not in forward,forward
        print(json.dumps({"unit":unit,"svg_sha256":r["record"]["input"]["sha256"],"generated":pre,"acad":acad,"readback":post}))
    print("PASS CAD-Q07 focused regressions and real mm/in CAD readback")
if __name__=="__main__":
    main()
