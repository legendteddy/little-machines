# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate exact Q05 fixture assumptions with real CAD DXF controls, not native DWG."""
import argparse
import json
from pathlib import Path
import sys
from native_gate import CASES, check, inspect, verify_file, sha, require, ezdxf, acad_readback
from reverse_qa import generate

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("--acad",type=Path,required=True)
    a=p.parse_args()
    assert ezdxf.__version__=="1.4.4"
    root=a.directory.resolve()
    root.mkdir(parents=True,exist_ok=False)
    results=[]
    for case in CASES:
        source=root/(case+".dxf")
        generate(case).saveas(source)
        original=check(case,source)
        readback=root/(case+"-acad.dxf")
        cad=acad_readback(source,a.acad,readback,root/(case+"-acad.log"))
        checked=inspect(case,source,readback)
        verify_file(source,original["dxf_sha256"])
        require(checked["pass"],str(checked))
        row={"case":case,"source":original,"cad":cad,"readback":checked}
        results.append(row)
        print(json.dumps(row),flush=True)
    # Exercise the exact-difference and identity gates on deliberate local mutations.
    source=root/"geometry.dxf"
    d=ezdxf.readfile(source)
    line,=d.modelspace().query("LINE")
    line.dxf.end=(33,16,0)
    mutated=root/"geometry-mutated.dxf"
    d.saveas(mutated)
    negative=inspect("geometry",source,mutated)
    require(not negative["pass"] and bool(negative["differences"]),"mutation escaped")
    try:
        verify_file(mutated,sha(source))
    except ValueError:
        pass
    else:
        raise ValueError("wrong hash accepted")
    (root/"results.json").write_text(json.dumps({"controls":results,"negative":negative,"wrong_hash_rejected":True},indent=2),encoding="utf-8")
    print("PASS four actual CAD DXF controls, semantic mutation and wrong hash rejection. Native DWG not tested.")
if __name__=="__main__":
    main()
