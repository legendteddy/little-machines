# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent synthetic planar challenges. No production drawings."""
import argparse
import json
import math
from pathlib import Path
import sys
import ezdxf

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "cad-q07"), str(HERE.parent / "cad-q05")]
from planar_regressions import run, serialize, fixture, rewrite, replace
from cad_import import acad_readback
from reverse_qa import sha

def svg(body, w="100mm", h="100mm", vb="0 0 100 100"):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}"><g fill="none" stroke="black">{body}</g></svg>'

def audit(path):
    d = ezdxf.readfile(path)
    a = d.audit()
    return d, {"errors": [str(x) for x in a.errors], "fixes": [str(x) for x in a.fixes]}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("--acad",type=Path,required=True)
    args=p.parse_args()
    root=args.directory.resolve()
    root.mkdir(parents=True,exist_ok=False)
    assert ezdxf.__version__=="1.4.4"
    results=[]
    def case(name,route,source,expect,check=None):
        raw=source.encode("ascii") if isinstance(source,str) else source
        ext="dxf" if route=="dxf-svg" else "svg"
        inp=root/f"{name}.{ext}"
        inp.write_bytes(raw)
        row={"case":name,"route":route,"expected":expect,"input_sha256":sha(inp)}
        try:
            r=run(route,raw)
            if "error" in r:
                row.update(actual="reject",error=r["error"],pass_=expect=="reject")
            else:
                out=root/(name+"-output."+("svg" if ext=="dxf" else "dxf"))
                out.write_bytes(r["output"].encode("ascii"))
                row.update(actual="accept",output_sha256=sha(out),validation=r["record"]["validation"]["status"],pass_=expect=="accept")
                if check:
                    row["oracle"]=check(inp,out)
        except Exception as e:
            row.update(pass_=False,exception=repr(e))
        results.append(row)
        print(json.dumps(row),flush=True)
    def forward_check(inp,out):
        from xml.etree import ElementTree as ET
        d,a=audit(inp)
        t=ET.parse(out).getroot()
        assert len(t[0])==len(d.modelspace())
        assert not a["errors"] and not a["fixes"],a
        return a
    def malformed_check(inp,out):
        report={}
        try:
            d,a=audit(inp)
            report.update(ezdxf_audit=a,layouts={l.name:len(l) for l in d.layouts})
        except Exception as e:
            report["ezdxf_exception"]=repr(e)
        log=root/(inp.stem+"-acad.log")
        try:
            report["cad"]=acad_readback(inp,args.acad,root/(inp.stem+"-acad.dxf"),log)
        except Exception as e:
            report["cad_failure"]=str(e)
            if log.is_file():
                report["log_sha256"]=sha(log)
                raw=log.read_bytes().replace(b"\x00",b"").decode("utf-8",errors="replace")
                report["diagnostics"]=[s.strip() for s in raw.splitlines() if "Unexpected DXF" in s or "drawing discarded" in s or "ErrorStatus=" in s]
        return report
    d=fixture("R2004",1)
    d.layouts.new("QA_SECOND")
    d.layouts.set_active_layout("QA_SECOND")
    case("three-empty-paper","dxf-svg",serialize(d),"accept",forward_check)
    d=fixture("R2010",4)
    d.layout("QA_NAMED").add_text("OMITTED")
    case("inactive-paper-text","dxf-svg",serialize(d),"reject")
    d=fixture()
    d.modelspace().add_ellipse((1,1),major_axis=(3,0),ratio=.5)
    case("model-ellipse","dxf-svg",serialize(d),"reject")
    d=fixture()
    d.layers.new("HIDDEN").off()
    d.modelspace().add_line((0,0),(2,2),dxfattribs={"layer":"HIDDEN"})
    case("off-layer","dxf-svg",serialize(d),"reject")
    d=fixture()
    raw=serialize(d)
    m=d.modelspace().block_record_handle
    e=next(iter(d.modelspace()))
    h=e.dxf.handle
    select=lambda r:(5,h) in r
    case("duplicate-owner","dxf-svg",rewrite(raw,"ENTITIES","LINE",select,lambda r:r+[(330,m)]),"reject")
    case("zero-padded-duplicate-handle","dxf-svg",rewrite(raw,"ENTITIES","LINE",select,lambda r:replace(r,(5,h),(5,"000"+m))),"reject")
    case("unclosed-control","dxf-svg",rewrite(raw,"ENTITIES","LINE",select,lambda r:r+[(102,"{ACAD_REACTORS")]),"reject")
    case("owner-after-subclass","dxf-svg",rewrite(raw,"ENTITIES","LINE",select,lambda r:[x for x in r if x!=(330,m)]+[(330,m)]),"reject",malformed_check)
    case("duplicate-layout-link","dxf-svg",rewrite(raw,"TABLES","BLOCK_RECORD",lambda r:(5,m) in r,lambda r:r+[(340,d.layout().dxf.handle)]),"reject")
    d=ezdxf.new("R2000"); d.units=4
    d.modelspace().add_line((-1e9,-1e9),(1e9,1e9))
    case("forward-boundary-line","dxf-svg",serialize(d),"accept",forward_check)
    d.modelspace().add_line((1e9+1,0),(0,1))
    case("forward-over-limit","dxf-svg",serialize(d),"reject")
    d=fixture(); d.units=6
    case("metre-units","dxf-svg",serialize(d),"reject")
    # Opposite signed major arcs in a 200x200 viewport; analytic bulges +2/-2.
    def real_svg_oracle(scale):
        def verify(inp,out):
            def verify_dxf(path):
                d,a=audit(path)
                assert not a["errors"] and not a["fixes"],a
                assert d.units==4 and d.dxfversion=="AC1015"
                m=d.modelspace()
                assert len(m)==3 and all(e.dxf.owner==m.block_record_handle for e in m)
                assert all(len(l)==0 for l in d.layouts if l.name!="Model")
                line,=m.query("LINE"); circle,=m.query("CIRCLE"); poly,=m.query("LWPOLYLINE")
                def near(actual,expected):
                    assert len(actual)==len(expected) and all(math.isclose(x,y,rel_tol=0,abs_tol=1e-9) for x,y in zip(actual,expected)),(actual,expected)
                near(line.dxf.start,(10*scale,190*scale,0))
                near(line.dxf.end,(190*scale,190*scale,0))
                near(circle.dxf.center,(100*scale,180*scale,0))
                near((circle.dxf.radius,),(5*scale,))
                assert not poly.closed
                pts=poly.get_points("xyb")
                assert len(pts)==3
                for a,b in zip(pts,[(60*scale,100*scale,2),(100*scale,100*scale,-2),(140*scale,100*scale,0)]):
                    near(a,b)
                return {"sha256":sha(path),"audit_errors":0,"audit_fixes":0}
            before=verify_dxf(out)
            post=root/(out.stem+"-acad.dxf")
            cad=acad_readback(out,args.acad,post,root/(out.stem+"-acad.log"))
            return {"generated":before,"cad":cad,"readback":verify_dxf(post)}
        return verify
    body='<line x1="10" y1="10" x2="190" y2="10"/><circle cx="100" cy="20" r="5"/><path d="M 60 100 A 25 25 0 1 0 100 100 A 25 25 0 1 1 140 100"/>'
    case("major-arcs-mm","svg-dxf",svg(body,"200mm","200mm","0 0 200 200"),"accept",real_svg_oracle(1))
    case("major-arcs-mixed-units","svg-dxf",svg(body,"200in","5080mm","0 0 200 200"),"accept",real_svg_oracle(25.4))
    case("nonuniform-physical","svg-dxf",svg(body,"200in","200mm","0 0 200 200"),"reject")
    case("hidden-group","svg-dxf",svg('<g visibility="hidden"><line x1="0" y1="0" x2="1" y2="1"/></g>'),"reject")
    case("clipped-major-arc","svg-dxf",svg('<path d="M 10 1 A 25 25 0 1 1 50 1"/>'),"reject")
    def extreme_check(inp,out):
        d,a=audit(out)
        assert not a["errors"] and not a["fixes"] and d.units==4
        line,=d.modelspace().query("LINE")
        assert tuple(line.dxf.start)==(0,100,0) and tuple(line.dxf.end)==(100,0,0)
        return {"audit":a,"start":list(line.dxf.start),"end":list(line.dxf.end)}
    case("large-origin","svg-dxf",svg('<line x1="999999900" y1="999999900" x2="1000000000" y2="1000000000"/>',vb="999999900 999999900 100 100"),"accept",extreme_check)
    (root/"results.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
    print(json.dumps({"total":len(results),"passed":sum(x["pass_"] for x in results),"failed":[x["case"] for x in results if not x["pass_"]]}))
    return int(not all(x["pass_"] for x in results))

if __name__=="__main__":
    sys.exit(main())
