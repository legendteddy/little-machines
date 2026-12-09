# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare registry archive identity and shipped source with its claimed Git revision."""
import hashlib,json,pathlib,sys,tarfile
crate,git=map(pathlib.Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="a0dcab7f550953dff02252a0b941a47918142097d50071311135253f0c5fd84f"
pin="468b9d8e317755209020d5d3f2f1c8a76210c47f"
assert sha(crate.read_bytes())==expected
with tarfile.open(crate,"r:gz") as t:
    prefix="acadrust-0.6.9/"
    vcs=json.load(t.extractfile(prefix+".cargo_vcs_info.json"))
    assert vcs["git"]["sha1"]==pin and vcs["path_in_vcs"]==""
    checked=[]; differences=[]
    for member in t.getmembers():
        if not member.isfile() or not member.name.startswith(prefix):continue
        rel=member.name[len(prefix):]
        if not (rel.startswith("src/") or rel in ("Cargo.toml.orig","build.rs")):continue
        local=git/("Cargo.toml" if rel=="Cargo.toml.orig" else rel)
        raw=t.extractfile(member).read()
        checked.append(rel)
        if not local.is_file() or sha(raw)!=sha(local.read_bytes()):differences.append(rel)
    assert checked and any(x.startswith("src/") for x in checked)
    print(json.dumps({"registry_sha256":expected,"claimed_git_sha":pin,"files_checked":len(checked),"different_source_files":differences,"identity":"registry-archive authoritative; git-equivalence only for checked files"},sort_keys=True))
    if differences:raise SystemExit("registry and git source differ; do not substitute Git source")
