"""Reproduce exact baseline defects and compare pinned public companions locally."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import ezdxf

HERE = Path(__file__).resolve().parent
CAD = HERE.parent
ROOT = CAD.parents[1]
BASELINE = "6978ea5cc2d6e3b118f7888efdf76c45e28530ec"
PIN = "014fa3d19e0f0728400d27820d2322d057322050"
PINS = {
    "2000": {"dxf": "70a2c625227cae86ab28254f0754538a7259cb16",
             "dwg": "81d301de34b1d155edbfc8806c15eca4ac53c354"},
    "2013": {"dxf": "e8c0f7254b02c3e036d6ceacbbbfaa60b9d06563",
             "dwg": "c59dee0d9551502508d03dcd7026a4d1e9ea520f"},
    "2018": {"dxf": "589fbe42143b6d3e6796c9fc389c521f5d346ad2",
             "dwg": "8950658a3a8a03ab6e9d0f9ea84f525f17e01c35"},
}


def digest(path):
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
            "git_blob": hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}


def pinned(path, expected):
    value = digest(path)
    if value["git_blob"] != expected:
        raise ValueError("pinned public fixture identity mismatch: "+path.name)
    return value


def run(*args, input=None, cwd=ROOT, timeout=30):
    return subprocess.run(args, input=input, text=True, capture_output=True, cwd=cwd, timeout=timeout)


def compare(scripts, ref, out):
    p = run(sys.executable, str(scripts/"compare_paired.py"), str(ref), str(out))
    report = json.loads(p.stdout)
    g = run(sys.executable, str(scripts/"release_gate.py"), input=p.stdout)
    gate = json.loads(g.stdout)
    model = report.get("coverage", {}).get("spaces", {}).get("model:Model", {})
    summary = {
        "comparator_exit": p.returncode, "status": report.get("status"),
        "gate_exit": g.returncode, "gate_reasons": gate["reasons"],
        "reference_audit": report.get("reference_audit"), "output_audit": report.get("output_audit"),
        "checked_model": report.get("checked_geometry_by_type"),
        "unchecked_model": report.get("unchecked_geometry_by_type"),
        "model_mismatches": report.get("geometry_mismatches"),
        "property_mismatches": model.get("property_mismatches"),
        "unchecked_material_count": len(report.get("coverage", {}).get("unchecked_material", [])),
    }
    if "comparison_error" in report:
        summary["comparison_error"] = report["comparison_error"]
    return summary, report


def synthetic(tmp):
    baseline = tmp/"baseline"; baseline.mkdir()
    hashes = {}
    for name in ("compare_paired.py", "release_gate.py"):
        data = subprocess.check_output(["git", "show", BASELINE+":experiments/cad/"+name], cwd=ROOT)
        (baseline/name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    ref = tmp/"reference.dxf"
    doc = ezdxf.new("R2000"); doc.units = 4
    doc.modelspace().add_line((1e9, 0), (1e9+10, 0))
    doc.saveas(ref)
    results = {"baseline_source_sha256": hashes, "cases": {}}
    for name in ("identical", "visibility", "large_coordinate"):
        out = tmp/(name+".dxf")
        obj = ezdxf.readfile(ref)
        if name == "visibility":
            obj.modelspace()[0].dxf.invisible = 1
        elif name == "large_coordinate":
            obj.modelspace()[0].dxf.end = (1e9+10.5, 0, 0)
        obj.saveas(out)
        old, old_report = compare(baseline, ref, out)
        new, new_report = compare(CAD, ref, out)
        results["cases"][name] = {"reference": digest(ref), "output": digest(out),
                                  "baseline": old, "current": new}
        assert old["gate_exit"] == 0
        assert new["gate_exit"] == (0 if name == "identical" else 2)
        assert new["comparator_exit"] == 0
        if name == "identical":
            for scripts, label, report in ((baseline, "baseline", old_report), (CAD, "current", new_report)):
                report["output_audit"] = {}
                p = run(sys.executable, str(scripts/"release_gate.py"), input=json.dumps(report))
                results.setdefault("empty_output_audit", {})[label] = {
                    "exit": p.returncode, **json.loads(p.stdout)}
            assert results["empty_output_audit"]["baseline"]["exit"] == 0
            assert results["empty_output_audit"]["current"]["exit"] == 2
    return results


def public_pairs(public_dir, wrapper_dir):
    result = {"source_pin": PIN, "fixtures": {}}
    run_dir = None
    if wrapper_dir:
        wrapper_dir = wrapper_dir.resolve()
        script = wrapper_dir/"paired-probe.mjs"
        if script.read_bytes() != (CAD/"paired-probe.mjs").read_bytes():
            raise ValueError("copied wrapper probe differs from baseline source")
        package = wrapper_dir/"node_modules/@mlightcad/libredwg-web"
        version = json.loads((package/"package.json").read_text(encoding="utf-8"))["version"]
        if version != "0.9.10":
            raise ValueError("unexpected wrapper version")
        result["wrapper"] = {
            "version": version, "node": run("node", "--version").stdout.strip(),
            "probe_sha256": digest(script)["sha256"],
            "wasm": {p.name: digest(p) for p in sorted((package/"wasm").glob("*.wasm"))},
            "classification": "historical non-hardened wrapper diagnostic only",
        }
        run_dir = Path(tempfile.mkdtemp(prefix="wrapper-run-", dir=public_dir))
        result["local_output_directory_name"] = run_dir.name
    for version, pins in PINS.items():
        ref = public_dir/f"example_{version}.dxf"
        item = {"reference_dxf": pinned(ref, pins["dxf"])}
        item["self_comparison"], _ = compare(CAD, ref, ref)
        assert item["self_comparison"]["gate_exit"] == 2
        if wrapper_dir:
            dwg = public_dir/f"example_{version}.dwg"
            item["source_dwg"] = pinned(dwg, pins["dwg"])
            out = run_dir/f"converted_{version}.dxf"
            try:
                p = run("node", str(script), str(dwg), str(out), cwd=wrapper_dir, timeout=45)
                item["wrapper_exit"] = p.returncode
                if p.returncode == 0 and out.is_file():
                    stats = json.loads(p.stdout.strip().splitlines()[-1])
                    stats.pop("fixture", None)
                    item["wrapper_stats"] = stats
                    item["converted_dxf"] = digest(out)
                    item["conversion_comparison"], _ = compare(CAD, ref, out)
                    assert item["conversion_comparison"]["gate_exit"] == 2
                else:
                    item["wrapper_failure"] = "nonzero_exit_or_missing_output"
            except subprocess.TimeoutExpired:
                item["wrapper_failure"] = "45_second_timeout"
        result["fixtures"][version] = item
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-dir", type=Path)
    parser.add_argument("--wrapper-dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.wrapper_dir and not args.public_dir:
        parser.error("--wrapper-dir requires --public-dir")
    if ezdxf.__version__ != "1.4.4":
        raise RuntimeError("run with pinned ezdxf 1.4.4")
    with tempfile.TemporaryDirectory(prefix="cad-q01-") as temp:
        result = {"baseline": BASELINE, "python": sys.version, "ezdxf": ezdxf.__version__,
                  "synthetic": synthetic(Path(temp))}
    if args.public_dir:
        result["public"] = public_pairs(args.public_dir.resolve(), args.wrapper_dir)
    text = json.dumps(result, indent=2, sort_keys=True)+"\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
