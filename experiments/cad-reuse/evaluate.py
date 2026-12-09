# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded, fail-closed comparison using existing independent fixtures and gates."""
import collections,json,pathlib,re,resource,subprocess,sys,time
import ezdxf
root=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'experiments/qa/cad-q05'))
from reverse_qa import CASES,generate,check,independent_decode,PIN,sha
mode,exe,inputs,out,*extra=sys.argv[1:]
exe,inputs,out=map(lambda p:pathlib.Path(p).resolve(),(exe,inputs,out))
browser=mode=='browser'
if not browser:out.mkdir(parents=True,exist_ok=False)
failures=[]
def run(args,**kw):
    return subprocess.run([str(a) for a in args],capture_output=True,timeout=60,**kw)
def require(ok,msg):
    if not ok:raise ValueError(msg)
def limits():
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(50,50))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024**2,32*1024**2))
def convert(kind,src,dest):
    before=sha(src)
    if browser:
        require(dest.is_file() and dest.with_name(dest.name+'.notes.txt').is_file(),'missing browser output or diagnostic sidecar')
        print(json.dumps({'case':src.name,'operation':kind,'source_sha256':before,'output_sha256':sha(dest),'output_bytes':dest.stat().st_size,'diagnostics_sha256':sha(dest.with_name(dest.name+'.notes.txt'))}),flush=True)
    else:
        start=time.monotonic()
        args=[exe,src,dest] if mode=='craft' else [exe,kind,src,dest]
        r=run(['/usr/bin/time','-f','peak_rss_kb=%M',*args],preexec_fn=limits)
        print(json.dumps({'case':src.name,'operation':kind,'exit':r.returncode,'seconds':round(time.monotonic()-start,3),'source_sha256':before,'output_sha256':sha(dest) if dest.is_file() else None,'output_bytes':dest.stat().st_size if dest.is_file() else None,'diagnostics':r.stdout.decode(errors='replace')[:4000],'stderr':r.stderr.decode(errors='replace')[-1000:]}),flush=True)
        require(r.returncode==0 and dest.is_file(),'conversion failed')
    require(sha(src)==before,'source modified')
    require(0<dest.stat().st_size<=32*1024**2,'output size')
def comparator(ref,dest):
    r=run([sys.executable,root/'experiments/cad/compare_paired.py',ref,dest])
    report=json.loads(r.stdout)
    g=run([sys.executable,root/'experiments/cad/release_gate.py'],input=r.stdout)
    gate=json.loads(g.stdout)
    return r.returncode,report,g.returncode,gate
def inventory(path):
    d=ezdxf.readfile(path)
    a=d.audit()
    return {'version':d.dxfversion,'units':d.units,'spaces':{s.name:dict(collections.Counter(e.dxftype() for e in s)) for s in d.layouts},'errors':len(a.errors),'fixes':len(a.fixes)}
def paired(ref,dest):
    left,right=inventory(ref),inventory(dest)
    rc0,control,gc0,gate0=comparator(ref,ref)
    rc,report,gc,gate=comparator(ref,dest)
    reasons0=set(gate0.get('reasons',[]));reasons=set(gate.get('reasons',[]))
    diffs=[]
    def compare(a,b,p=''):
        if isinstance(a,dict) and isinstance(b,dict):
            for k in sorted(a.keys()|b.keys()):
                if k=='fixture':continue
                if k not in a or k not in b:diffs.append(p+k)
                else:compare(a[k],b[k],p+k+'.')
        elif a!=b:diffs.append(p.rstrip('.'))
    compare(control,report)
    print(json.dumps({'case':dest.name,'source_inventory':left,'output_inventory':right,'self_control':{'exit':rc0,'gate_exit':gc0,'reasons':sorted(reasons0),'comparison_error':control.get('comparison_error')},'candidate':{'exit':rc,'gate_exit':gc,'reasons':sorted(reasons),'comparison_error':report.get('comparison_error')},'additional_gate_reasons':sorted(reasons-reasons0),'shared_gate_reasons':sorted(reasons&reasons0),'changed_report_fields':diffs[:100],'changed_report_field_count':len(diffs),'coverage_note':'shared rejections remain unqualified; equal reason labels do not prove fidelity'},sort_keys=True),flush=True)
    require(not right['errors'] and not right['fixes'] and rc==0 and gc==0,'fidelity gate blocked (self-control does not waive it)')
def case(label,fn):
    try:fn();print('PASS_LIMITED',label,flush=True)
    except Exception as e:failures.append(label);print('BLOCKED',label,type(e).__name__,str(e),flush=True)
for name in CASES:
    source=out/(name+'.source.dxf')
    if not browser:generate(name).saveas(source)
    require(source.is_file(),'missing source')
for stem in ('example_2000','example_2013','example_2018'):
    ref=inputs/(stem+'.dxf')
    def f(stem=stem,ref=ref):
        dest=out/(stem+'.dxf')
        convert('forward' if mode!='craft' else 'dxf',inputs/(stem+'.dwg') if mode!='craft' else ref,dest)
        paired(ref,dest)
    case(stem,f)
    if mode!='craft':
        def rewrite(stem=stem,ref=ref):
            dest=out/(stem+'.dxf-rewrite.dxf')
            convert('dxf',ref,dest)
            paired(ref,dest)
        case('rewrite-'+stem,rewrite)
if mode!='craft':
    def line():
        dest=out/'Line.dxf'
        convert('forward',inputs/'Line.dwg',dest)
        r=run([sys.executable,root/'experiments/cad/validate_line.py',dest])
        require(r.returncode==0,r.stderr.decode(errors='replace')[-800:])
    case('Line',line)
for name in CASES:
    source=out/(name+'.source.dxf')
    def dxf(name=name,source=source):
        dest=out/(name+'.dxf')
        convert('dxf',source,dest)
        print(check(name,dest),flush=True)
    case('dxf-'+name,dxf)
    if mode!='craft':
        def reverse(name=name,source=source):
            dest=out/(name+'.dwg')
            convert('reverse',source,dest)
            require(bool(extra),'independent decoder unavailable')
            decoder=pathlib.Path(extra[0]).resolve()
            actual=subprocess.check_output(['git','-C','/tmp/libdxfrw','rev-parse','HEAD'],text=True).strip()
            require(actual==PIN,'wrong decoder source')
            print(independent_decode(name,source,dest,decoder,sha(decoder),actual,out),flush=True)
        case('reverse-'+name,reverse)
print(json.dumps({'mode':mode,'failures':failures,'qualification':'blocked: actual AutoCAD readback and full acceptance required'}),flush=True)
sys.exit(bool(failures))
