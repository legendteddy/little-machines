# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare exact corresponding source and retained notices, before any public upload."""
import hashlib
import html
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import tomllib
from urllib.request import urlopen
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=ROOT/"experiments/cad-reuse"
AUDIT=runpy.run_path(str(HERE/"license-audit.py"))
LIMIT=24*1024*1024
def cmd(*args,**kwargs):
    return subprocess.check_output(args,text=True,**kwargs).strip()
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def download(url,path):
    with urlopen(url,timeout=60) as r:
        data=r.read(4*1024*1024+1)
    assert 0<len(data)<=4*1024*1024,url
    path.write_bytes(data)
def write_registry_zip(path, archives):
    """Package immutable crate bytes without fetching host metadata."""
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_STORED) as z:
        for archive in sorted(archives,key=lambda p:p.name):
            entry=zipfile.ZipInfo(archive.name,date_time=(1980,1,1,0,0,0))
            entry.create_system=3
            entry.external_attr=0o100644 << 16
            entry.compress_type=zipfile.ZIP_STORED
            with archive.open("rb") as source,z.open(entry,"w") as dest:
                shutil.copyfileobj(source,dest)

def check_registry_zip():
    # Local cache download times and modes must not affect a public checksum.
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        crates=[root/"a-1.crate",root/"b-1.crate"]
        for crate in crates:
            crate.write_bytes(crate.name.encode("ascii"))
            os.utime(crate,(1700000000,1700000000))
        a,b=root/"a.zip",root/"b.zip"
        write_registry_zip(a,crates)
        for crate in crates:
            os.utime(crate,(1800000000,1800000000))
            crate.chmod(0o600)
        write_registry_zip(b,reversed(crates))
        assert a.read_bytes()==b.read_bytes(),"Nonreproducible registry ZIP"
        with zipfile.ZipFile(a) as z:
            assert z.testzip() is None
            assert z.namelist()==[crate.name for crate in crates]
            assert all(z.read(crate.name)==crate.read_bytes() for crate in crates)

def package(dest):
    check_registry_zip()
    dest.mkdir()
    approved=json.loads((HERE/"reviewed-dependencies.json").read_text())
    packages={}
    checksums={}
    for engine in ("craft","acadrust"):
        lock=tomllib.loads((BASE/engine/"Cargo.lock").read_text())
        for entry in lock["package"]:
            if "checksum" in entry:
                checksums[(entry["name"],entry["version"],entry["source"])]=entry["checksum"]
        for p in AUDIT["metadata"](engine)["packages"]:
            if not p["source"]:continue
            k=(p["name"],p["version"],p["source"])
            packages[k]=p
    assert set(packages)=={(r["name"],r["version"],r["source"]) for r in approved},"dependency identities changed; review again"
    assert len(packages)==59
    head=cmd("git","rev-parse","HEAD",cwd=ROOT)
    rust=cmd("rustc","+1.100.0","-Vv")
    rust_commit=next(x.split(": ")[1] for x in rust.splitlines() if x.startswith("commit-hash:"))
    assert len(rust_commit)==40
    shutil.copyfile(ROOT/"LICENSE",dest/"GPL-3.0.txt")
    with tempfile.TemporaryDirectory(prefix="lm-corresponding-source-") as td:
        work=Path(td)
        notices=[]
        def retain(label,p):
            text=p.read_text(encoding="utf-8",errors="strict")
            assert text.strip(),str(p)
            notices.append("\n\n===== "+label+" =====\n"+text+"\n")
        source_paths=[
            "LICENSE",".github/workflows/product-preview.yml",
            "experiments/product-preview/build.py","experiments/product-preview/index.html",
            "experiments/product-preview/license-audit.py","experiments/product-preview/release_sources.py",
            "experiments/product-preview/reviewed-dependencies.json","experiments/product-preview/test.py",
            "experiments/cad-reuse/build-assets.py","experiments/cad-reuse/lab_server.py",
            "experiments/cad-reuse/load-assets.mjs","experiments/cad-reuse/asset-loader.worker.mjs",
            "experiments/cad-reuse/hybrid.mjs",
            "experiments/cad-reuse/craft/Cargo.toml","experiments/cad-reuse/craft/Cargo.lock","experiments/cad-reuse/craft/src",
            "experiments/cad-reuse/acadrust/Cargo.toml","experiments/cad-reuse/acadrust/Cargo.lock","experiments/cad-reuse/acadrust/src",
            "experiments/converter-ui/index.html","experiments/converter-ui/style.css","experiments/converter-ui/app.mjs",
            "experiments/converter-ui/zip.mjs","experiments/converter-ui/raster.mjs","experiments/converter-ui/raster.worker.mjs",
            "experiments/converter-ui/xlsx-archive.mjs","experiments/converter-ui/xlsx-import.mjs",
            "experiments/converter-ui/xlsx.mjs","experiments/converter-ui/delimited.mjs","experiments/converter-ui/delimited.worker.mjs","experiments/converter-ui/worker.mjs","experiments/converter-ui/operations.mjs","experiments/converter-ui/svg-output.mjs",
            "experiments/converter-ui/dxf-inspect.mjs","experiments/converter-ui/qa-q03/build-identity.mjs",
            "experiments/dxf-svg/dxf-svg.mjs","experiments/svg-dxf/svg-dxf.mjs"
        ]
        subprocess.run(["git","archive","--format=zip","--output="+str(dest/"little-machines-source.zip"),head,*source_paths],cwd=ROOT,check=True)
        # Fail closed if a newly served source file was omitted from the source bundle.
        served=runpy.run_path(str(BASE/"lab_server.py"))["PATHS"]
        required={p.relative_to(ROOT).as_posix() for p,_ in served.values()
                  if not p.is_relative_to(BASE/"dist")}
        with zipfile.ZipFile(dest/"little-machines-source.zip") as bundle:
            omitted=required-set(bundle.namelist())
            assert not omitted,("Missing served source files",sorted(omitted))
        # Retain actual unmodified archives of registry packages, verified against Cargo.lock.
        registry=work/"registry";registry.mkdir()
        rows=[]
        craft_root=None
        seen_notices=set()
        for row in approved:
            k=(row["name"],row["version"],row["source"])
            p=packages[k]
            assert p["license"]==row["license"],k
            root=Path(p["manifest_path"]).parent
            actual=AUDIT["notices"](root)
            assert actual==row["notices"],(k,actual,row["notices"])
            notice_root=root
            files=actual
            if p["source"].startswith("git+"):
                craft_root=next(parent for parent in root.parents if (parent/".git").exists())
                assert cmd("git","rev-parse","HEAD",cwd=craft_root)=="dac0a27ac63fc7e77d78a94a0485466e6c3771a3"
                notice_root=craft_root
                files=row["workspace_notices"]
                assert set(files)=={"NOTICE","ATTRIBUTION.md","LICENSE-MIT","LICENSE-APACHE"}
            elif p["name"]=="whichever-macros":
                # The macro crate omits standalone licence files; verify its matching sibling's
                # published workspace identity before retaining the shared licence terms.
                sibling=next(v for k2,v in packages.items() if k2[0]=="whichever" and k2[1]==p["version"])
                notice_root=Path(sibling["manifest_path"]).parent
                assert p["repository"] and p["repository"]==sibling["repository"]
                a=json.loads((root/".cargo_vcs_info.json").read_text())
                b=json.loads((notice_root/".cargo_vcs_info.json").read_text())
                assert a["git"]["sha1"]==b["git"]["sha1"],"macro crate workspace identity differs"
                assert p["license"]==sibling["license"]
                files=["LICENSE-APACHE","LICENSE-MIT"]
            assert files,(k,"missing licence text")
            for name in files:
                source=notice_root/name
                if source.resolve() not in seen_notices:
                    retain(p["name"]+" "+p["version"]+" / "+name,source)
                    seen_notices.add(source.resolve())
            info=dict(row)
            if p["source"].startswith("registry+"):
                archive=Path(os.environ.get("CARGO_HOME",Path.home()/".cargo"))/"registry/cache"/root.parent.name/(root.name+".crate")
                assert archive.is_file() and sha(archive)==checksums[k],(k,"archive identity")
                shutil.copyfile(archive,registry/archive.name)
                info["archive"]=archive.name
                info["sha256"]=checksums[k]
            if p["name"]=="whichever-macros":info["notice_source"]="whichever "+p["version"]+" (same repository and Git revision)"
            rows.append(info)
        assert craft_root is not None
        # Limit git-source export to used crate source and workspace metadata/notices.
        subprocess.run(["git","archive","--format=zip","--output="+str(dest/"craft-libs-source.zip"),
                        "dac0a27ac63fc7e77d78a94a0485466e6c3771a3","Cargo.toml","LICENSE-MIT","LICENSE-APACHE","NOTICE","ATTRIBUTION.md","crates/dxf","crates/codepage"],
                       cwd=craft_root,check=True)
        # Source archives are already compressed; split on file boundaries under the host limit.
        groups=[[]];size=0
        for archive in sorted(registry.iterdir()):
            n=archive.stat().st_size
            assert n<LIMIT
            if size+n>20*1024*1024:groups.append([]);size=0
            groups[-1].append(archive);size+=n
        for i,group in enumerate(groups,1):
            write_registry_zip(dest/f"registry-source-{i:02}.zip",group)
        # The standard toolchain is not bundled. Retain its upstream copyright and licence
        # terms, and give exact equivalent source access for the linked Rust standard library.
        for name in ("LICENSE-MIT","LICENSE-APACHE","COPYRIGHT"):
            f=work/("rust-"+name)
            download("https://raw.githubusercontent.com/rust-lang/rust/"+rust_commit+"/"+name,f)
            retain("Rust 1.100.0 / "+name,f)
        (dest/"THIRD-PARTY-NOTICES.txt").write_text("Little Machines browser preview. Upstream licences remain in force.\n"+"".join(notices),encoding="utf-8")
        (dest/"dependency-inventory.json").write_text(json.dumps({"commit":head,"rust_commit":rust_commit,"packages":rows},indent=2)+"\n")
    files=sorted(p for p in dest.iterdir() if p.suffix==".zip")
    for p in files:
        assert p.stat().st_size<LIMIT,(p.name,"Pages asset limit")
        with zipfile.ZipFile(p) as z:assert z.testzip() is None,p.name
    instructions=f"""Little Machines public development preview
Exact source commit: {head}
GPL-3.0 project source, with third-party code retained under its original terms.
Full exact project source: https://github.com/legendteddy/little-machines/tree/{head}
Corresponding source downloads: little-machines-source.zip; craft-libs-source.zip; registry-source-*.zip.
Registry archives are unmodified crates.io packages and their SHA-256 identities are recorded in dependency-inventory.json.
craft-libs Git source and workspace: https://github.com/storytold/craft-libs/tree/dac0a27ac63fc7e77d78a94a0485466e6c3771a3
acadrust 0.6.9 is retained under MPL-2.0 including ACadSharp MIT notices, with source in the registry archive.
Rust standard library source (toolchain 1.100.0): https://github.com/rust-lang/rust/tree/{rust_commit}/library
Official Rust source distribution: https://static.rust-lang.org/dist/rust-src-1.100.0.tar.xz
To build, extract little-machines-source.zip, install Rust 1.100.0 with wasm32-unknown-unknown, and obtain wasm-bindgen 0.2.130 using the SHA-256-pinned tool download in .github/workflows/product-preview.yml.
Run python3 experiments/cad-reuse/build-assets.py --bindgen /path/to/wasm-bindgen --engine both, then python3 experiments/product-preview/build.py /path/to/new-site.
Cargo uses the exact locked registry packages and Git revision; corresponding sources are supplied above and available without charge. The full git workspace is available via its pinned link.
No warranty of CAD fidelity or production qualification. See GPL-3.0.txt and THIRD-PARTY-NOTICES.txt.
"""
    (dest/"BUILD-SOURCE.txt").write_text(instructions,encoding="utf-8")
    links="".join('<li><a href="'+html.escape(p.name)+'">'+html.escape(p.name)+'</a> ('+str(p.stat().st_size)+' bytes; SHA-256 '+sha(p)+')</li>' for p in files)
    links+='<li><a href="GPL-3.0.txt">GPL-3.0 licence</a></li><li><a href="THIRD-PARTY-NOTICES.txt">Third-party licence notices</a></li><li><a href="dependency-inventory.json">Exact dependency inventory</a></li><li><a href="BUILD-SOURCE.txt">Corresponding source and build instructions</a></li>'
    (dest/"index.html").write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Licences and source | Little Machines</title><link rel="stylesheet" href="../converter/style.css"></head><body><main><header class="masthead"><a class="brand" href="../">Little Machines</a><span class="badge">Development preview</span></header><section class="tool-heading"><div><h1>Licences &amp; corresponding source</h1><p class="intro">Source and notices for this exact browser build.</p></div></section><section class="panel"><p>Project source commit: '+head+'</p><p>Original third-party licensing terms remain in force. All source downloads are available without charge.</p><ul>'+links+'</ul></section><footer><a href="../">Return to applications</a></footer></main></body></html>',encoding="utf-8")
    for p in sorted(dest.iterdir()):
        print("SOURCE_BUNDLE "+p.name+" "+str(p.stat().st_size)+" "+sha(p),flush=True)
    print("SOURCE_REVIEW_PACKAGED 59 locked packages; 2 Git crates and 57 registry archives; exact project source and notices",flush=True)
