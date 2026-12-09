# SPDX-License-Identifier: GPL-3.0-or-later
"""Private, exact-byte hybrid Lab runtime and independent CAD readback."""
import argparse
import base64
import hashlib
import io
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Thread
import ezdxf
from ezdxf.lldxf.tagger import ascii_tags_loader, binary_tags_loader
from ezdxf.lldxf.types import cast_tag_value
from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent
sys.path[:0] = [str(EXPERIMENTS/"qa/cad-q05"), str(EXPERIMENTS/"qa/cad-q07")]
from reverse_qa import CASES, generate, check, sha
from cad_import import acad_readback
from planar_regressions import run, serialize, fixture, rewrite

from lab_server import Handler, PATHS
SENTINEL = b"AutoCAD Binary DXF\r\n\x1a\x00"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def tags(raw):
    """Distinct ezdxf raw-tag loader; compare typed scalar values in original order."""
    if raw.startswith(SENTINEL):
        return [(t.code,t.value) for t in binary_tags_loader(raw,errors="strict")]
    result = []
    for t in ascii_tags_loader(io.StringIO(raw.decode("ascii"), newline=None),skip_comments=False):
        value = t.value
        if t.code in range(310,320) or t.code == 1004:
            value = bytes.fromhex(value)
        else:
            value = cast_tag_value(t.code,value)
        result.append((t.code,value))
    return result

def memory_limits(raw):
    """Inspect actual post-bindgen binary memory section; no declared cap substitute."""
    assert raw[:8] == b"\0asm\x01\0\0\0"
    def leb(pos):
        n = shift = 0
        while True:
            b = raw[pos]; pos += 1
            n |= (b & 127) << shift
            if b < 128: return n,pos
            shift += 7
    pos=8
    while pos<len(raw):
        section=raw[pos]; pos+=1
        size,pos=leb(pos)
        end=pos+size
        if section==5:
            count,pos=leb(pos)
            assert count==1
            flags,pos=leb(pos)
            assert flags==1,flags
            minimum,pos=leb(pos)
            maximum,pos=leb(pos)
            assert 0<minimum<=maximum==4096 and pos==end,(minimum,maximum)
            return {"minimum_pages":minimum,"maximum_pages":maximum,"maximum_bytes":maximum*65536}
        pos=end
    raise AssertionError("missing declared memory limit")

def ownership(root):
    d=fixture(); raw=serialize(d); owner=d.modelspace().block_record_handle
    handle=next(iter(d.modelspace())).dxf.handle
    select=lambda r:(5,handle) in r
    changes={
        "owner-after-subclass":(lambda r:[x for x in r if x!=(330,owner)]+[(330,owner)],False),
        "duplicate-owner":(lambda r:r+[(330,owner)],False),
        "unclosed-control":(lambda r:r+[(102,"{ACAD_REACTORS")],False),
        "reactor-header":(lambda r:r[:2]+[(102,"{ACAD_REACTORS"),(330,owner),(102,"}")]+r[2:],True),
    }
    result=[]
    for name,(change,valid) in changes.items():
        text=rewrite(raw,"ENTITIES","LINE",select,change)
        res=run("dxf-svg",text)
        assert ("error" not in res)==valid,(name,res.get("error"))
        if not valid:
            assert res["error"]["code"]=="LAYOUT_STRUCTURE",res
        row={"case":name,"source_sha256":digest(text.encode("ascii")),"outcome":"accept" if valid else "reject","error":res.get("error")}
        result.append(row)
        print(json.dumps(row),flush=True)
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    parser.add_argument("--acad",type=Path)
    parser.add_argument("--dwg",action="store_true")
    parser.add_argument("--browser",default="chromium",choices=["chromium","chrome","msedge"])
    args=parser.parse_args()
    assert ezdxf.__version__=="1.4.4"
    root=args.directory.resolve()
    root.mkdir(parents=True,exist_ok=False)
    result={"ezdxf":ezdxf.__version__,"wasm":{},"ownership":ownership(root),"cases":[]}
    for name in ("craft","acadrust") if args.dwg else ("craft",):
        raw=(HERE/"dist"/(name+"_bg.wasm")).read_bytes()
        result["wasm"][name]={"sha256":digest(raw),"bytes":len(raw),**memory_limits(raw)}
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    server.requests=[]
    Thread(target=server.serve_forever,daemon=True).start()
    failures=[]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(**({"channel":args.browser} if args.browser!="chromium" else {}))
            result["browser"]=browser.version
            context=browser.new_context(accept_downloads=True,service_workers="block")
            origin=f"http://127.0.0.1:{server.server_port}"
            external=[]
            def route(r):
                req=r.request
                if req.url.startswith("blob:"+origin+"/") or (req.url.startswith(origin+"/") and req.method=="GET" and not req.post_data):
                    r.continue_()
                else:
                    external.append(req.url);r.abort()
            context.route("**/*",route)
            page=context.new_page()
            page.goto(origin+"/?hybrid=1")
            page.evaluate("""() => { const i=document.createElement('input');i.type='file';i.id='probe';document.body.append(i); }""")
            def process(op,raw,expect_code=None,cancel=False):
                context.set_offline(False)
                page.locator("#probe").set_input_files({"name":"test.cad","mimeType":"application/octet-stream","buffer":raw})
                page.evaluate("""async operation=>{
                  const {loadEngine}=await import('/cad-reuse/load-assets.mjs');
                  const asset=await loadEngine(operation);
                  return new Promise((resolve,reject)=>{
                  const w=window.probeWorker=new Worker('/worker.mjs',{type:'module'});
                  const timer=setTimeout(()=>reject(Error('prepare timeout')),15000);
                  w.onerror=e=>{clearTimeout(timer);reject(Error(e.message))};
                  w.onmessage=({data})=>{clearTimeout(timer);data.kind==='ready'?resolve():reject(Error(JSON.stringify(data)))};
                  w.postMessage({kind:'prepare',operation,asset},[asset]);
                })}""",op)
                context.set_offline(True)
                before=len(server.requests)
                out=page.evaluate("""async ({operation,cancel})=>{
                  const w=window.probeWorker, bytes=await document.querySelector('#probe').files[0].arrayBuffer();
                  const req={schemaVersion:2,operation,bytes,includeLab:true,checksum:true}, size=bytes.byteLength;
                  const api=await import('/operations.mjs');
                  return new Promise((resolve,reject)=>{
                    const timer=setTimeout(()=>{w.terminate();reject(Error('operation timeout'))},15000);
                    w.onmessage=({data})=>{
                      clearTimeout(timer);w.terminate();
                      if(cancel){reject(Error('cancelled worker emitted a result'));return;}
                      try{
                        if(data.result){api.validateResult(data.result,req,size,'browser-worker');resolve({record:data.result.record,bytes:Array.from(data.result.output)});}
                        else{api.validateFailureRecord(data.record,req,size,'browser-worker');resolve({record:data.record,error:data.error});}
                      }catch(e){reject(e);}
                    };
                    w.onerror=e=>{clearTimeout(timer);w.terminate();reject(Error(e.message));};
                    w.postMessage(req,[bytes]);
                    if(cancel){w.terminate();clearTimeout(timer);setTimeout(()=>resolve({cancelled:true}),100);}
                  });
                }""",{"operation":op,"cancel":cancel})
                assert len(server.requests)==before and not external,(server.requests[before:],external)
                if cancel:
                    assert out=={"cancelled":True}
                    return out
                if expect_code:
                    assert out.get("error",{}).get("code")==expect_code,out.get("error",out.get("record"))
                    assert out["record"]["output"] is None
                else:
                    assert "bytes" in out,out.get("error")
                    out["bytes"]=bytes(out["bytes"])
                    assert out["record"]["input"]["sha256"]==digest(raw)
                    assert out["record"]["output"]["sha256"]==digest(out["bytes"])
                    assert out["record"]["validation"]["status"]=="unverified"
                    assert out["record"]["details"]["wasmSha256"]==result["wasm"]["craft" if op in ("dxf-ascii","dxf-binary") else "acadrust"]["sha256"]
                return out

            def note(name,func):
                try:
                    row={"case":name,**func(),"pass":True}
                except Exception as e:
                    row={"case":name,"pass":False,"error":repr(e)[:1200]}
                    failures.append(name)
                result["cases"].append(row)
                print(json.dumps(row),flush=True)

            sources={}
            for case in CASES:
                src=root/(case+".source.dxf")
                generate(case).saveas(src)
                sources[case]=src.read_bytes()
                for mode in ("ascii","binary"):
                    def check_conversion(case=case,mode=mode):
                        raw=sources[case]
                        out=process("dxf-"+mode,raw)
                        dest=root/(case+"-"+mode+".dxf")
                        dest.write_bytes(out["bytes"])
                        assert tags(raw)==tags(out["bytes"]), "distinct raw tag comparison mismatch"
                        independent=check(case,dest)
                        row={"source_sha256":digest(raw),"output_sha256":sha(dest),"tag_count":len(tags(raw)),"independent":independent,"network_requests":0}
                        if args.acad:
                            back=root/(case+"-"+mode+"-acad.dxf")
                            row["cad"]=acad_readback(dest,args.acad,back,root/(case+"-"+mode+"-acad.log"))
                            row["cad_readback"]=check(case,back)
                        return row
                    note(case+"-ascii-to-"+mode,check_conversion)

            # Independent binary writer, not just craft-dxf's own binary result.
            def external_binary():
                src=root/"geometry-independent-binary.dxf"
                generate("geometry").saveas(src,fmt="bin")
                out=process("dxf-ascii",src.read_bytes())
                dest=root/"geometry-binary-to-ascii.dxf";dest.write_bytes(out["bytes"])
                assert tags(src.read_bytes())==tags(out["bytes"])
                row={"source_sha256":sha(src),"output_sha256":sha(dest),"independent":check("geometry",dest),"network_requests":0}
                if args.acad:
                    back=root/"geometry-binary-to-ascii-acad.dxf"
                    row["cad"]=acad_readback(dest,args.acad,back,root/"geometry-binary-to-ascii-acad.log")
                    row["cad_readback"]=check("geometry",back)
                return row
            note("independent-binary-to-ascii",external_binary)

            raw=sources["geometry"]
            def negative(name,data,code):
                note(name,lambda:{"error_code":process("dxf-ascii",data,expect_code=code)["error"]["code"],"network_requests":0})
            negative("missing-eof",b"".join(raw.splitlines(keepends=True)[:-2]),"INVALID_EOF")
            negative("trailing-data",raw+b"0\nEOF\n","INVALID_EOF")
            negative("oversize",b"0\nSECTION\n2\n"+b"x"*(2*1024*1024),"INPUT_SIZE")
            negative("too-many-tags",b"0\nSECTION\n2\nHEADER\n"+b"999\nx\n"*200001+b"0\nENDSEC\n0\nEOF\n","GROUP_LIMIT")
            doc=fixture(); text=serialize(doc); owner=doc.modelspace().block_record_handle
            handle=next(iter(doc.modelspace())).dxf.handle
            malformed=rewrite(text,"ENTITIES","LINE",lambda r:(5,handle) in r,lambda r:r+[(290,"garbage")]).encode("ascii")
            negative("malformed-boolean",malformed,"INVALID_GROUP_VALUE")
            note("actual-worker-cancel",lambda:process("dxf-ascii",raw,cancel=True))
            note("worker-retry-after-cancel",lambda:{"output_sha256":digest(process("dxf-ascii",raw)["bytes"]),"network_requests":0})
            if args.dwg:
                def dwg_round():
                    out=process("dxf-dwg-experimental",raw)
                    dest=root/"experimental-geometry.dwg";dest.write_bytes(out["bytes"])
                    row={"source_sha256":digest(raw),"output_sha256":sha(dest),"diagnostics":out["record"]["details"]["diagnostics"]["summary"],"network_requests":0}
                    if args.acad:
                        back=root/"experimental-geometry-acad.dxf"
                        row["cad"]=acad_readback(dest,args.acad,back,root/"experimental-geometry-acad.log")
                        row["cad_readback"]=check("geometry",back)
                    dec=process("dwg-dxf-experimental",out["bytes"])
                    decoded=root/"experimental-geometry-decoded.dxf";decoded.write_bytes(dec["bytes"])
                    row["decoded_sha256"]=sha(decoded)
                    row["decode_diagnostics"]=dec["record"]["details"]["diagnostics"]["summary"]
                    row["decoded_independent"]=check("geometry",decoded)
                    return row
                note("experimental-dwg-encode-decode",dwg_round)
            # End-to-end existing interface, explicit manual Lab selection and download.
            def interface():
                context.set_offline(False)
                page.goto(origin+"/?hybrid=1")
                page.locator("#source").set_input_files({"name":"geometry.dxf","mimeType":"application/dxf","buffer":raw})
                expect(page.locator(".job-status")).to_contain_text("DXF detected")
                expect(page.get_by_role("combobox")).to_be_disabled()
                page.locator("#allow-lab").check()
                page.get_by_role("combobox").select_option("dxf-binary")
                page.locator("#checksum").check()
                page.locator("#convert").click()
                expect(page.locator("#result")).to_be_visible(timeout=20000)
                expect(page.locator("#result-summary")).to_contain_text("Unverified fidelity")
                expect(page.locator("#download")).to_have_text("Download unverified Lab candidate")
                with page.expect_download() as download:
                    page.locator("#download").click()
                dest=root/"interface-binary.dxf"
                download.value.save_as(dest)
                assert tags(raw)==tags(dest.read_bytes())
                return {"output_sha256":sha(dest),"route":"dxf-binary","unverified_label":True}
            note("actual-interface-download",interface)
            assert not external
            assert all(path in PATHS or path=="/favicon.ico" for path in server.requests),server.requests
            browser.close()
    finally:
        server.shutdown(); server.server_close()
        result["failures"]=failures
        (root/"evidence.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"failures":failures,"browser":result.get("browser"),"wasm":result["wasm"]}),flush=True)
    if failures: raise SystemExit(1)

if __name__=="__main__":
    main()
