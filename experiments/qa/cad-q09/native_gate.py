# SPDX-License-Identifier: GPL-3.0-or-later
"""Q09 exact-byte dual oracle. Local authorised inputs only; no network transfer."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import ezdxf

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"cad-q05"))
from reverse_qa import CASES, PIN, sha, check, snapshot, require
from cad_import import acad_readback

LIMIT=16*1024*1024

def verify_file(path, digest):
    require(path.is_file() and 0<path.stat().st_size<=LIMIT, "missing/oversize input")
    require(sha(path)==digest, "exact-byte hash mismatch")

def differences(a,b,path="$"):
    """Diagnostic exact-value differences, not a substitute for Q05 check."""
    if type(a)!=type(b):
        if a==b: return
        yield {"path":path,"source":a,"readback":b}
    elif isinstance(a,dict):
        for k in sorted(a.keys()|b.keys()):
            if k not in a or k not in b:
                yield {"path":path+"."+k,"source":a.get(k),"readback":b.get(k),"missing":True}
            else:
                yield from differences(a[k],b[k],path+"."+k)
    elif isinstance(a,(list,tuple)):
        if len(a)!=len(b):
            yield {"path":path+".length","source":len(a),"readback":len(b)}
        for i,(x,y) in enumerate(zip(a,b)):
            yield from differences(x,y,f"{path}[{i}]")
    elif a!=b:
        yield {"path":path,"source":a,"readback":b}

def inspect(case,source,out):
    require(out.is_file() and 0<out.stat().st_size<=LIMIT,"missing/oversize readback")
    evidence={"sha256":sha(out)}
    try:
        doc=ezdxf.readfile(out)
        audit=doc.audit()
        evidence.update(audit_errors=[{"code":x.code,"message":x.message} for x in audit.errors],
                        audit_fixes=[{"code":x.code,"message":x.message} for x in audit.fixes])
        if audit.errors or audit.fixes:
            evidence["failure"]="audit errors/fixes; repaired snapshot not accepted"
        else:
            expected=snapshot(ezdxf.readfile(source))
            actual=snapshot(ezdxf.readfile(out))
            evidence["differences"]=list(differences(expected,actual))
            evidence["fixture_check"]=check(case,out)
            require(expected==actual,"source/readback mismatch")
            evidence["pass"]=True
    except Exception as exc:
        evidence["failure"]=str(exc)
    evidence.setdefault("pass",False)
    return evidence

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","decoder","decoder_source","acad","evidence"):
        p.add_argument(name,type=Path)
    p.add_argument("--decoder-sha",required=True)
    p.add_argument("--acad-sha",required=True)
    a=p.parse_args()
    assert ezdxf.__version__=="1.4.4"
    manifest_hash=sha(a.manifest)
    manifest=json.loads(a.manifest.read_text(encoding="utf-8"))
    # Require explicit runner identity and authorisation record; independently review
    # these claims before execution. A hash alone is not build provenance.
    for key in ("runner_commit","engine_source_pin","engine_wasm_sha256","authorization_reference"):
        require(isinstance(manifest.get(key),str) and bool(manifest[key].strip()),"missing "+key)
    require(manifest["engine_source_pin"] in {"014fa3d19e0f0728400d27820d2322d057322050","a8f182c481137408f413fed77194ef3e1d40c193"},"unauthorised engine pin")
    for key,length in (("runner_commit",40),("engine_wasm_sha256",64)):
        value=manifest[key]
        require(len(value)==length and all(c in "0123456789abcdef" for c in value),"invalid "+key)
    require(set(manifest["cases"])==set(CASES),"incomplete fixture manifest")
    root=a.manifest.resolve().parent
    def input_path(name):
        path=(root/name).resolve()
        require(path.is_relative_to(root),"input escapes manifest directory")
        return path
    decoder=a.decoder.resolve()
    acad=a.acad.resolve()
    require(sha(decoder)==a.decoder_sha,"decoder executable mismatch")
    require(sha(acad)==a.acad_sha,"CAD executable mismatch")
    pin=subprocess.check_output(["git","-C",str(a.decoder_source),"rev-parse","HEAD"],text=True).strip()
    require(pin==PIN,"wrong independent decoder source pin")
    require(not subprocess.check_output(["git","-C",str(a.decoder_source),"status","--porcelain"],text=True).strip(),"dirty decoder source")
    work=a.evidence.resolve()
    require(not work.is_relative_to(root),"evidence must be separate from inputs")
    work.mkdir(parents=True,exist_ok=False)
    records=[]
    for case in CASES:
        item=manifest["cases"][case]
        row={"case":case,"source_sha256":item["source_sha256"],"dwg_sha256":item["dwg_sha256"]}
        source,dwg=input_path(item["source"]),input_path(item["dwg"])
        try:
            verify_file(source,item["source_sha256"])
            verify_file(dwg,item["dwg_sha256"])
            with dwg.open("rb") as f:
                require(f.read(6)==b"AC1015","wrong DWG revision")
            check(case,source)
            casework=work/case
            casework.mkdir()
            recovered=casework/"libdxfrw.dxf"
            try:
                result=subprocess.run([str(decoder),str(dwg),"-o",str(recovered)],cwd=casework,capture_output=True,timeout=45)
                log=casework/"libdxfrw.log"
                log.write_bytes(result.stdout+b"\n"+result.stderr)
                row["decoder"]={"exit":result.returncode,"log_sha256":sha(log)}
                require(result.returncode==0,"decoder nonzero")
                row["decoder"].update(inspect(case,source,recovered))
            except Exception as exc:
                row.setdefault("decoder",{}).update(pass_=False,failure=str(exc))
            # Always execute second oracle even if first failed: needed for attribution.
            try:
                out,log=casework/"acad.dxf",casework/"acad.log"
                row["cad"]=acad_readback(dwg,acad,out,log)
                row["cad"].update(inspect(case,source,out))
            except Exception as exc:
                row.setdefault("cad",{}).update(pass_=False,failure=str(exc))
                if (casework/"acad.log").is_file():
                    row["cad"]["log_sha256"]=sha(casework/"acad.log")
            verify_file(source,item["source_sha256"])
            verify_file(dwg,item["dwg_sha256"])
            require(sha(decoder)==a.decoder_sha and sha(acad)==a.acad_sha,"oracle executable changed")
            row["pass"]=row["decoder"].get("pass",False) and row["cad"].get("pass",False)
        except Exception as exc:
            row.update(pass_=False,failure=str(exc))
        records.append(row)
        print(json.dumps(row),flush=True)
    require(sha(a.manifest)==manifest_hash,"manifest changed during validation")
    summary={"manifest_sha256":manifest_hash,"runner_commit":manifest["runner_commit"],
             "engine_source_pin":manifest["engine_source_pin"],"engine_wasm_sha256":manifest["engine_wasm_sha256"],
             "decoder_pin":pin,"decoder_sha256":a.decoder_sha,"acad_sha256":a.acad_sha,
             "ezdxf":ezdxf.__version__,"cases":records,
             "status":"fixture-dual-oracle-pass" if all(r.get("pass",False) for r in records) else "failed",
             "release":"blocked; provenance, safety and other gates independently required"}
    (work/"results.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    return int(summary["status"]!="fixture-dual-oracle-pass")

if __name__=="__main__":
    sys.exit(main())
