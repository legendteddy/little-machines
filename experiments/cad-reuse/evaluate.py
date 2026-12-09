# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded, fail-closed comparison using existing independent fixtures and gates."""
import hashlib, json, pathlib, subprocess, sys, time
import ezdxf
root=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'experiments/qa/cad-q05'))
from reverse_qa import CASES, generate, check, independent_decode, PIN, sha
mode, exe, inputs, out, *extra=sys.argv[1:]
exe,inputs,out=map(lambda p:pathlib.Path(p).resolve(),(exe,inputs,out))
out.mkdir(parents=True,exist_ok=False)
failures=[]
def run(args,**kw):
    return subprocess.run([str(a) for a in args],capture_output=True,timeout=60,**kw)
def require(ok,msg):
    if not ok: raise ValueError(msg)
def convert(kind,src,dest):
    start=time.monotonic()
    args=[exe,src,dest] if mode=='craft' else [exe,kind,src,dest]
    r=run(['/usr/bin/time','-f','peak_rss_kb=%M',*args])
    print(json.dumps({'case':src.name,'operation':kind,'exit':r.returncode,'seconds':round(time.monotonic()-start,3),'source_sha256':sha(src),'output_sha256':sha(dest) if dest.is_file() else None,'output_bytes':dest.stat().st_size if dest.is_file() else None,'diagnostics':r.stdout.decode(errors='replace')[:4000],'stderr':r.stderr.decode(errors='replace')[-1000:]}),flush=True)
    require(r.returncode==0 and dest.is_file(),'conversion failed')
def paired(ref,dest):
    doc=ezdxf.readfile(dest)
    audit=doc.audit()
    print(json.dumps({'audit_errors':len(audit.errors),'audit_fixes':len(audit.fixes)}),flush=True)
    r=run([sys.executable,root/'experiments/cad/compare_paired.py',ref,dest])
    require(r.returncode==0,'comparator failed: '+r.stderr.decode(errors='replace')[-800:])
    g=run([sys.executable,root/'experiments/cad/release_gate.py'],input=r.stdout)
    print(g.stdout.decode(errors='replace'),flush=True)
    require(not audit.errors and not audit.fixes and g.returncode==0,'fidelity gate blocked')
def case(label,fn):
    try: fn(); print('PASS_LIMITED',label,flush=True)
    except Exception as e: failures.append(label);print('BLOCKED',label,type(e).__name__,str(e),flush=True)
for stem in ('example_2000','example_2013','example_2018'):
    def f(stem=stem):
        ref=inputs/(stem+'.dxf')
        dest=out/(stem+'.dxf')
        convert('forward' if mode=='acadrust' else 'dxf', inputs/(stem+'.dwg') if mode=='acadrust' else ref,dest)
        paired(ref,dest)
    case(stem,f)
if mode=='acadrust':
    def line():
        dest=out/'Line.dxf'
        convert('forward',inputs/'Line.dwg',dest)
        r=run([sys.executable,root/'experiments/cad/validate_line.py',dest])
        require(r.returncode==0,r.stderr.decode(errors='replace')[-800:])
    case('Line',line)
for name in CASES:
    source=out/(name+'.source.dxf')
    generate(name).saveas(source)
    def dxf(name=name,source=source):
        dest=out/(name+'.dxf')
        convert('dxf',source,dest)
        print(check(name,dest),flush=True)
    case('dxf-'+name,dxf)
    if mode=='acadrust':
        def reverse(name=name,source=source):
            dest=out/(name+'.dwg')
            convert('reverse',source,dest)
            require(bool(extra),'independent decoder unavailable')
            decoder=pathlib.Path(extra[0]).resolve()
            print(independent_decode(name,source,dest,decoder,sha(decoder),PIN,out),flush=True)
        case('reverse-'+name,reverse)
print(json.dumps({'mode':mode,'failures':failures,'qualification':'blocked: actual AutoCAD readback and full acceptance required'}),flush=True)
sys.exit(bool(failures))
