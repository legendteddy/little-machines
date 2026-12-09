# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare locked registry archive with raw Git blobs, explicitly classifying line endings."""
import hashlib,json,pathlib,subprocess,sys,tarfile
crate,git=map(pathlib.Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="a0dcab7f550953dff02252a0b941a47918142097d50071311135253f0c5fd84f"
pin="468b9d8e317755209020d5d3f2f1c8a76210c47f"
assert sha(crate.read_bytes())==expected
assert subprocess.check_output(["git","-C",str(git),"rev-parse","HEAD"],text=True).strip()==pin
def normalize(b):return b.replace(b"\r\n",b"\n")
with tarfile.open(crate,"r:gz") as t:
    prefix="acadrust-0.6.9/"
    vcs=json.load(t.extractfile(prefix+".cargo_vcs_info.json"))
    assert vcs["git"]["sha1"]==pin and vcs["path_in_vcs"]==""
    checked=[]; exact=[]; newline=[]; differences=[]
    for member in t.getmembers():
        if not member.isfile() or not member.name.startswith(prefix):continue
        rel=member.name[len(prefix):]
        if not (rel.startswith("src/") or rel in ("Cargo.toml.orig","build.rs")):continue
        path="Cargo.toml" if rel=="Cargo.toml.orig" else rel
        raw=t.extractfile(member).read()
        checked.append(rel)
        result=subprocess.run(["git","-C",str(git),"show",pin+":"+path],capture_output=True,timeout=15)
        if result.returncode: differences.append(rel)
        elif raw==result.stdout:exact.append(rel)
        elif normalize(raw)==normalize(result.stdout):newline.append(rel)
        else:differences.append(rel)
    assert checked and any(x.startswith("src/") for x in checked)
    print(json.dumps({"registry_sha256":expected,"claimed_git_sha":pin,"files_checked":len(checked),"byte_identical_files":len(exact),"line_ending_only_files":len(newline),"different_source_files":differences,"identity":"registry archive authoritative; source-content equivalence only for checked files, CRLF/LF explicitly normalized"},sort_keys=True))
    if differences:raise SystemExit("registry and git source content differs; do not substitute Git source")
