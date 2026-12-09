# SPDX-License-Identifier: GPL-3.0-or-later
"""Check actual status-4 rejections and summarise bounded diagnostic owner chains."""
import argparse
import json
import re
import subprocess
from pathlib import Path

def events(log, name):
    marker = "LM_Q02 event=" + name + " "
    return [dict(re.findall(r"(\w+)=([^\s]+)", line.split(marker, 1)[1]))
            for line in log.splitlines() if marker in line]

def run(build, year, trace):
    output = build / f"trace-{year}.dxf"
    assert not output.exists()
    result = subprocess.run(["node", "probe.mjs", f"pairs/example_{year}.dwg", output.name],
                            cwd=build, capture_output=True, timeout=60)
    log = (result.stdout + b"\n" + result.stderr).decode("utf-8", errors="replace")
    (build / f"trace-{year}.log").write_text(log, encoding="utf-8")
    statuses = [json.loads(line) for line in log.splitlines() if line.startswith('{"phase":"hardened-node"')]
    evidence = {"year": year, "trace": trace, "exit": result.returncode,
                "status": statuses, "output_exists": output.exists()}
    print(json.dumps(evidence), flush=True)
    assert result.returncode == 1 and statuses == [{"phase": "hardened-node", "status": 4}]
    assert not output.exists()
    if not trace:
        return
    read = events(log, "read-status")
    write = events(log, "write-status")
    fallback = events(log, "decode-variable-fallback")
    objects = events(log, "decode-object-status")
    graph = events(log, "graph")
    assert read == [{"status": "4"}] and not write, "failure phase not established"
    assert fallback and objects and graph, "missing actual class/object/graph trace"
    first = fallback[0]
    same = [obj for obj in objects if obj.get("index") == first.get("index")]
    assert same and same[0].get("handle") not in (None, "0"), "first object identity missing"
    obj = same[0]
    rows = events(log, "object")
    by_handle = {row["handle"]: row for row in rows if row["handle"] != "0"}
    chain = []
    seen = set()
    handle = obj["handle"]
    end = "depth-limit"
    for _ in range(16):
        if handle == "0":
            end = "root"
            break
        if handle in seen:
            end = "cycle"
            break
        if handle not in by_handle:
            end = "unresolved"
            break
        seen.add(handle)
        row = by_handle[handle]
        chain.append(row)
        if row.get("owner_present") != "1":
            end = "no-owner"
            break
        handle = row.get("owner_abs")
    evidence.update(read=read, write=write, first_fallback=first, first_object=obj,
                    graph=graph, owner_chain=chain, chain_end=end,
                    first_reactors=[r for r in events(log, "reactor") if r.get("from") == obj["handle"]][:64])
    print(json.dumps(evidence), flush=True)
    assert chain, "first object missing in graph"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("control", type=Path)
    p.add_argument("trace", type=Path)
    a = p.parse_args()
    failures = []
    for year in (2000, 2013, 2018):
        for build, traced in ((a.control, False), (a.trace, True)):
            try:
                run(build.resolve(), year, traced)
            except (AssertionError, OSError, subprocess.SubprocessError, ValueError) as exc:
                print(json.dumps({"year": year, "trace": traced, "failure": str(exc)}), flush=True)
                failures.append((year, traced))
    if failures:
        raise SystemExit(f"Mandatory trace regression failed: {failures}")

if __name__ == "__main__":
    main()
