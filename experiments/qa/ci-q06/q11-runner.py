# SPDX-License-Identifier: GPL-3.0-or-later
"""Q08 execution on isolated, ephemeral Linux CI. Never publish raw inputs or outputs."""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
Q08 = ROOT / "experiments/hardened-cad/qa-q02"
PREP = Q08 / "local/q08-prepared"
WORK = ROOT / ".local/q11"
sys.path.insert(0, str(HERE.parent / "cad-q05"))
from reverse_qa import CASES, PIN, check, independent_decode, sha

def emit(**kw):
    print(json.dumps(kw, sort_keys=True), flush=True)

def run(args, cwd, log, limit, env=None):
    """Capture raw diagnostics only in scratch; emit allowlisted JSON separately."""
    log.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with log.open("xb") as f:
        try:
            process = subprocess.Popen([str(a) for a in args], cwd=cwd, stdout=f,
                                       stderr=subprocess.STDOUT, env=env,
                                       start_new_session=True)
            code = process.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            code = 124
    emit(command=[str(a) for a in args], exit=code,
         elapsed_s=round(time.monotonic()-start, 3), log_sha256=sha(log))
    return code

def records(log, keys):
    result = []
    for line in log.read_text(errors="replace").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and any(k in item for k in keys):
            result.append(item)
            emit(record=item)
    return result

def identity(path):
    return {"sha256":sha(path), "bytes":path.stat().st_size} if path.is_file() else None

def build(label):
    folder = PREP / label
    log = WORK / label / "build.log"
    env = dict(os.environ)
    # The wrapper only observes source/configuration immediately before the
    # original make invocation. The prepared build recipe is byte-unchanged.
    wrapper = WORK / "tools"
    wrapper.mkdir(parents=True, exist_ok=True)
    make = wrapper / "make"
    if not make.exists():
        make.write_text("""#!/usr/bin/env bash
if [[ "$PWD" == */libredwg/build-wasm && "$*" == "-j2 -C src" ]]; then
  echo LM_Q11_SOURCE
  git -C .. rev-parse HEAD
  git -C .. submodule status --recursive
  find . -name config.h -print -exec grep -E '(define|undef) (HAVE_SYS_MMAN_H|HAVE_MMAP|HAVE_MSYNC|HAVE_LIBPLOT|HAVE_PLOT_H|DWG_HAVE_MMAP)' {} \\;
  echo LM_Q11_SOURCE_END
fi
exec /usr/bin/make "$@"
""")
        make.chmod(0o755)
    env["PATH"] = str(wrapper) + os.pathsep + env["PATH"]
    code = run(["timeout","540s","bash","build.sh"],folder,log,550,env)
    # Build log contains source/toolchain diagnostics, not drawing content.
    build_text=log.read_text(errors="replace")
    for line in build_text.splitlines():
        if re.search(r"emcc .*clang|clang version|Target: wasm|configure: error:|plotutils|libplot|plot\.h",line):
            print(line[:500],flush=True)
    if "LM_Q11_SOURCE\n" in build_text and "LM_Q11_SOURCE_END" in build_text:
        print(build_text.split("LM_Q11_SOURCE\n",1)[1].split("LM_Q11_SOURCE_END",1)[0],flush=True)
    else:
        emit(label=label,source_configuration_capture="not observed")
    print(build_text[-24000:], flush=True)
    if code:
        raise SystemExit(code if code > 0 else 1)
    emit(label=label, recipe=identity(folder/"build.sh"),
         bridge=identity(folder/"convert.c"), js=identity(folder/"build/engine.mjs"),
         wasm=identity(folder/"build/engine.wasm"))
    glue = folder/"build/engine.mjs"
    names = ("fd_write","ftruncate","fallocate","mmap","msync","stream_ops","MEMFS")
    raw = glue.read_text(errors="replace")
    emit(label=label, generated_glue_text_counts={k:raw.count(k) for k in names},
         caveat="textual occurrences are not proof of syscall coverage")
    subprocess.run(["node","--input-type=module","-e",
                    "import{readFileSync}from'node:fs';const m=new WebAssembly.Module(readFileSync(process.argv[1]));console.log(JSON.stringify(WebAssembly.Module.imports(m)));",
                    str(folder/"build/engine.wasm")],check=True,timeout=30)

def trace():
    spec=importlib.util.spec_from_file_location("trace_gate",HERE/"trace-gate.py")
    gate=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    failed=False
    for label in ("control","diagnostic"):
        folder=PREP/label
        log=WORK/label/"simple.log"
        output=folder/"simple.dxf"
        code=run(["node","probe.mjs","source.dwg","simple.dxf"],folder,log,45)
        records(log,("phase",))
        if label=="diagnostic":
            raw=log.read_text(errors="replace")
            emit(label=label,simple_writer_sections=[
                line.split("LM_Q08 event=",1)[1] for line in raw.splitlines()
                if "LM_Q08 event=writer-section " in line][:64])
        if code or not output.is_file():
            failed=True
        else:
            failed |= bool(run([sys.executable,ROOT/"experiments/cad/validate_line.py",output],
                               ROOT,WORK/label/"simple-validation.log",30))
        for year in (2000,2013,2018):
            try:
                gate.run(folder,year,label=="diagnostic")
            except Exception as exc:
                emit(label=label,year=year,gate="failed",error=type(exc).__name__)
                failed=True
            if label=="diagnostic":
                log=folder/f"trace-{year}.log"
                if not log.is_file():
                    failed=True
                    continue
                raw=log.read_text(errors="replace")
                first=gate.events(raw,"decode-variable-fallback")
                idx=first[0].get("index") if first else None
                relevant=[]
                for line in raw.splitlines():
                    marker="LM_Q08 event="
                    if marker not in line:
                        continue
                    event=line.split(marker,1)[1]
                    parts=dict(re.findall(r"(\w+)=([^\s]+)",event))
                    if event.startswith("declared-class ") and parts.get("index")==idx:
                        relevant.append({"event":"declared-class",**parts})
                    elif event.startswith("decode-return ") and parts.get("index")==idx:
                        relevant.append({"event":"decode-return",**parts})
                    elif event.startswith("writer-section "):
                        relevant.append({"event":"writer-section",**parts})
                emit(label=label,year=year,first_index=idx,events=relevant[:64],
                     log_sha256=sha(log))
                if not any(x["event"]=="declared-class" for x in relevant):
                    failed=True
    if failed:
        raise SystemExit("Mandatory control/extended trace evidence failed")

def fs(label):
    failed=False
    for case in ("direct-write","truncate","mmap","unexpected-file","forward-small",
                 "forward-normal","reverse-small","reverse-normal"):
        log=WORK/label/("fs-"+case+".log")
        code=run(["node","actual-fs-probe-q08.mjs",label,case],Q08,log,45)
        result=records(log,("verdict",))
        failed |= bool(code or len(result)!=1 or result[0].get("verdict")!="limited-probe-pass")
    if failed:
        raise SystemExit("Actual generated-FS probe gate failed")

def browser_env(label):
    folder=PREP/label
    return dict(os.environ,PLAYWRIGHT_BROWSERS_PATH=str(folder/"browser-cache"),
                npm_config_cache=str(folder/"npm-cache"))

def setup_browser(label):
    folder=PREP/label
    env=browser_env(label)
    for name,args in (
        ("npm",["npm","install","--no-save","--ignore-scripts","--no-audit","--no-fund","playwright@1.57.0"]),
        ("npm-list",["npm","ls","--all"]),
        ("chromium",["./node_modules/.bin/playwright","install","chromium"])):
        log=WORK/label/(name+".log")
        code=run(args,folder,log,180,env)
        print(log.read_text(errors="replace")[-6000:],flush=True)
        if code:
            raise SystemExit(code)

def compare(source,output,logdir):
    report=logdir/"compare.json"
    logdir.mkdir(parents=True,exist_ok=False)
    with report.open("xb") as out, (logdir/"compare.stderr").open("xb") as err:
        result=subprocess.run([sys.executable,ROOT/"experiments/cad/compare_paired.py",
                               source,output],stdout=out,stderr=err,timeout=90)
    gate_log=logdir/"gate.log"
    with report.open("rb") as inp,gate_log.open("xb") as out:
        gate=subprocess.run([sys.executable,ROOT/"experiments/cad/release_gate.py"],
                            stdin=inp,stdout=out,stderr=subprocess.STDOUT,timeout=30)
    emit(reference=identity(source),output=identity(output),compare_exit=result.returncode,
         gate_exit=gate.returncode,report_sha256=sha(report),gate_log_sha256=sha(gate_log))
    return result.returncode==0 and gate.returncode==0

def runtime(label):
    folder=PREP/label
    setup_browser(label)
    script="runtime-probe.mjs" if label=="control" else "comparison-runtime.mjs"
    log=WORK/label/"runtime.log"
    code=run(["node",script],folder,log,210,browser_env(label))
    records(log,("label","status"))
    failed=bool(code)
    if (folder/"recovered.dxf").is_file():
        failed |= bool(run([sys.executable,ROOT/"experiments/cad/validate_line.py",folder/"recovered.dxf"],
                           ROOT,WORK/label/"runtime-line.log",30))
    else:
        failed=True
    emit(label=label,browser_memory="not measured; worker WASM heap is not total browser memory")
    if failed:
        raise SystemExit("Browser runtime failed")

def forward(label):
    if label!="candidate":
        raise SystemExit("Only the sole candidate uses this differential gate")
    folder=PREP/label
    failed=False
    for year in (None,2000,2013,2018):
        input_path=folder/("source.dwg" if year is None else f"pairs/example_{year}.dwg")
        output=folder/("candidate-node-simple.dxf" if year is None else f"candidate-node-{year}.dxf")
        log=WORK/label/f"candidate-node-{year}.log"
        code=run(["node","probe.mjs",input_path,output],folder,log,45)
        records(log,("phase",))
        emit(label=label,year=year,input=identity(input_path),output=identity(output))
        if code or not output.is_file():
            failed=True
        elif year is None:
            failed |= bool(run([sys.executable,ROOT/"experiments/cad/validate_line.py",output],
                               ROOT,WORK/label/"node-line-validation.log",30))
        else:
            failed |= not compare(folder/f"pairs/example_{year}.dxf",output,
                                  WORK/label/f"complex-node-{year}")
        if year is not None:
            browser_out=folder/f"candidate-only-complex-{year}.dxf"
            if not browser_out.is_file():
                emit(label=label,year=year,runtime="browser",gate="blocked-no-output")
                failed=True
            else:
                failed |= not compare(folder/f"pairs/example_{year}.dxf",browser_out,
                                      WORK/label/f"complex-browser-{year}")
    if failed:
        raise SystemExit("Mandatory candidate independent forward gate failed")

def reverse(label):
    folder=PREP/label
    decoder=WORK/"decoder/dwg2dxf/dwg2dxf"
    pin=subprocess.check_output(["git","-C",str(WORK/"libdxfrw"),"rev-parse","HEAD"],text=True).strip()
    if pin!=PIN or not decoder.is_file():
        raise SystemExit("Distinct decoder identity not verified")
    emit(decoder_pin=pin,decoder_sha256=sha(decoder))
    evidence=WORK/label/"synthetic"
    evidence.mkdir(parents=True,exist_ok=False)
    inputs=PREP/"synthetic-q05"
    manifest=json.loads((PREP/"reverse-inputs.json").read_text())
    failed=False
    simple=folder/"reverse-browser.dwg"
    simple_read=evidence/"simple-independent.dxf"
    simple_code=run([decoder,simple,"-o",simple_read],folder,WORK/label/"simple-independent.log",45)
    emit(label=label,case="simple-browser",dwg=identity(simple),readback=identity(simple_read))
    if simple_code or not simple_read.is_file():
        failed=True
    else:
        validation=WORK/label/"simple-independent-validation.log"
        failed |= bool(run([sys.executable,folder/"reverse-fixture.py","check",simple_read,"independent-libdxfrw"],
                           folder,validation,30))
        records(validation,("status",))
    for case in CASES:
        source=inputs/(case+".dxf")
        if identity(source)!=manifest["synthetic-q05/"+source.name]:
            raise SystemExit("Synthetic fixture identity mismatch")
        check(case,source)
        target=evidence/(case+"-node.dwg")
        log=WORK/label/(case+"-node.log")
        code=run(["node","reverse-probe.mjs",source,target,evidence/(case+"-same.dxf")],
                 folder,log,75)
        records(log,("operation",))
        emit(label=label,case=case,runtime="node",exit=code,source=identity(source),dwg=identity(target))
        failed |= bool(code)
    # Private copy of the exact prepared harness; replace only the case list.
    original=(folder/"runtime-probe.mjs").read_text()
    start=original.index(" const source=await readFile('source.dwg');")
    end=original.index("}finally{",start)
    body="""
 let failures=0;
 for(const name of ['geometry','ocs','blocks','paper_objects']){
  const bytes=await readFile('../synthetic-q05/'+name+'.dxf');
  const r=await run('expanded-'+name,bytes,{operation:'dxf-dwg'});
  if(r.kind!=='converted'||!r.output?.length){failures++;continue;}
  const dwg=Buffer.from(r.output);
  if(dwg.subarray(0,6).toString()!=='AC1015'||dwg.length>16*1024*1024){failures++;continue;}
  await writeFile('expanded-'+name+'.dwg',dwg,{flag:'wx'});
 }
 console.log(JSON.stringify({status:'expanded-reverse-complete',failures,chromium:browser.version()}));
 if(failures)process.exitCode=2;
"""
    script=folder/"q11-expanded-browser.mjs"
    with script.open("x") as f:
        f.write(original[:start]+body+original[end:])
    log=WORK/label/"expanded-browser.log"
    code=run(["node",script.name],folder,log,210,browser_env(label))
    records(log,("label","status"))
    failed |= bool(code)
    for case in CASES:
        source=inputs/(case+".dxf")
        for runtime_name,target in (("node",evidence/(case+"-node.dwg")),
                                    ("browser",folder/("expanded-"+case+".dwg"))):
            emit(label=label,case=case,runtime=runtime_name,source=identity(source),dwg=identity(target))
            try:
                report=independent_decode(case,source,target,decoder,sha(decoder),pin,evidence)
                emit(label=label,runtime=runtime_name,independent=report)
            except Exception as exc:
                emit(label=label,case=case,runtime=runtime_name,independent="failed",
                     reason=str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
                failed=True
    if failed:
        raise SystemExit("Mandatory independent expanded reverse gate failed")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("build","trace","fs","runtime","forward","reverse"))
    p.add_argument("label",nargs="?",choices=("control","diagnostic","candidate"))
    a=p.parse_args()
    if a.stage=="trace":
        trace()
    else:
        if not a.label:
            p.error("label required")
        globals()[a.stage](a.label)

if __name__=="__main__":
    main()
