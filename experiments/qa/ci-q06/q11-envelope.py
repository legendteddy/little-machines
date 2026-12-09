# SPDX-License-Identifier: GPL-3.0-or-later
"""Seal only original synthetic fixtures and actual DWGs for owner/Q09; no raw upload."""
import hashlib
import io
import json
import os
import subprocess
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREP = ROOT/"experiments/hardened-cad/qa-q02/local/q08-prepared"
WORK = ROOT/".local/q11"
CERT = HERE/"q11-recipient.pem"
CERT_DER_SHA = "e05e120a53e8fef09408d2862ae91fa1010ee36015ba7ef13eff219aac378bc3"
CASES = ("geometry","ocs","blocks","paper_objects")
LIMIT = 16*1024*1024
TOTAL = 64*1024*1024

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(path):
    if not path.is_file():
        return None
    return {"sha256":sha(path.read_bytes()),"bytes":path.stat().st_size}

def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args],text=True).strip()

def main():
    # Certificate is public, private key never enters runner.
    der=subprocess.check_output(["openssl","x509","-in",str(CERT),"-outform","DER"],timeout=15)
    if sha(der)!=CERT_DER_SHA:
        raise SystemExit("Unexpected evidence recipient certificate")
    subprocess.run(["openssl","x509","-in",str(CERT),"-checkend","0","-noout"],
                   check=True,timeout=15)
    manifest={"schema":"q11-synthetic-evidence-v1","commit":git("rev-parse","HEAD"),
              "tree":git("rev-parse","HEAD^{tree}"),"run_id":os.environ["GITHUB_RUN_ID"],
              "run_attempt":os.environ["GITHUB_RUN_ATTEMPT"],"recipient_der_sha256":sha(der),
              "classification":"unverified original synthetic diagnostic bytes only; not deliverables",
              "files":{},"missing":[],"engines":{}}
    prepared=json.loads((PREP/"manifest.json").read_text())
    reverse=json.loads((PREP/"reverse-inputs.json").read_text())
    manifest["decoder"]={"pin":"d68fb1ed937ad2a74a54f6208277ec10a1b031b0",
                         "binary":identity(WORK/"decoder/dwg2dxf/dwg2dxf")}
    items={}
    total=0
    def add(name,path,expected=None,source=False):
        nonlocal total
        if not path.is_file():
            manifest["missing"].append(name)
            if source:
                raise SystemExit("Missing mandatory original synthetic source")
            return
        if path.is_symlink() or not 0<path.stat().st_size<=LIMIT:
            raise SystemExit("Unexpected synthetic evidence size or symlink")
        raw=path.read_bytes()
        info={"sha256":sha(raw),"bytes":len(raw)}
        if expected is not None and info!=expected:
            raise SystemExit("Original synthetic fixture identity mismatch")
        total+=len(raw)
        if total>TOTAL:
            raise SystemExit("Evidence bundle exceeds limit")
        items[name]=raw
        manifest["files"][name]=info
    for case in CASES:
        name=case+".dxf"
        add("inputs/"+name,PREP/"synthetic-q05"/name,reverse["synthetic-q05/"+name],True)
    add("inputs/simple.dxf",PREP/"inputs/reverse-source.dxf",reverse["reverse-source.dxf"],True)
    for label in ("control","candidate"):
        folder=PREP/label
        manifest["engines"][label]={"pin":prepared["engine_pins"][label],
                                    "recipe_sha256":prepared["recipes"][label]["build.sh"],
                                    "bridge_sha256":prepared["recipes"][label]["convert.c"],
                                    "js":identity(folder/"build/engine.mjs"),
                                    "wasm":identity(folder/"build/engine.wasm")}
        add(label+"/simple-browser.dwg",folder/"reverse-browser.dwg")
        for case in CASES:
            add(label+"/"+case+"-node.dwg",WORK/label/"synthetic"/(case+"-node.dwg"))
            add(label+"/"+case+"-browser.dwg",folder/("expanded-"+case+".dwg"))
    if not any(name.endswith(".dwg") for name in items):
        raise SystemExit("No actual synthetic DWG bytes available to seal")
    output_dir=WORK/"sealed"
    output_dir.mkdir(parents=True,exist_ok=False)
    archive=WORK/"q11-private-evidence.tar.gz"
    ciphertext=output_dir/"q11-evidence.cms"
    # No directory recursion, no external drawings, logs, executable or WASM payloads.
    with tarfile.open(archive,"x:gz") as tar:
        for name,raw in sorted(items.items()):
            info=tarfile.TarInfo(name); info.size=len(raw); info.mode=0o600
            tar.addfile(info,io.BytesIO(raw))
        raw=(json.dumps(manifest,indent=2)+"\n").encode()
        info=tarfile.TarInfo("manifest.json"); info.size=len(raw); info.mode=0o600
        tar.addfile(info,io.BytesIO(raw))
    subprocess.run(["openssl","cms","-encrypt","-binary","-aes-256-gcm",
                    "-in",str(archive),"-outform","DER","-out",str(ciphertext),str(CERT)],
                   check=True,timeout=60)
    subprocess.run(["openssl","cms","-cmsout","-inform","DER","-in",str(ciphertext),"-noout"],
                   check=True,timeout=30)
    archive.unlink()
    # Public log holds only hashes, identities, and missing-case metadata.
    print(json.dumps({"manifest":manifest,"ciphertext":identity(ciphertext)},sort_keys=True),flush=True)

if __name__=="__main__":
    main()
