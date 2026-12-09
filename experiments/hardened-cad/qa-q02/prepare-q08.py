# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare exact-pin Q08 recipes; fetch only authorised inputs, never build."""
import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL = HERE / "local"
BASE = "bb955d3dca65de80568960f47098bbc25f456aa7"
FORK = "mlightcad/libredwg-web"
PIN = "014fa3d19e0f0728400d27820d2322d057322050"
UPSTREAM = "LibreDWG/libredwg"
CANDIDATE = "a8f182c481137408f413fed77194ef3e1d40c193"
SDK = "d223ae73c6998296e3ab27cf81dc2c2c9fd383de"
COMMON = "ffe471511e8a2a01c75e9ee77a3a33e85f76500d"
SPEC = importlib.util.spec_from_file_location("trace", HERE / "prepare-trace.py")
trace = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trace)
FIXTURES = {
    "2000/Line.dwg": (174005, "72d554dad8d64089e37355bba2d1f63575ac7c52", "358fc09c7c27737ba3b500eac122caee4c83c270f5ccb8a9f7f8f3d4b763d937"),
    "example_2000.dwg": (582572, "81d301de34b1d155edbfc8806c15eca4ac53c354", "34574244d7556d1ef7b437443d9b3d1ad8662e1c669c42d80cff6a8a19799be9"),
    "example_2000.dxf": (1387952, "70a2c625227cae86ab28254f0754538a7259cb16", "43284cbdddbeb8720a4895be73f493fc94e670909e76f5871fdcd87b25170597"),
    "example_2013.dwg": (146906, "c59dee0d9551502508d03dcd7026a4d1e9ea520f", "ce80953e4881899cde8c42b97919feb2697259554ca54dc4005b19068a12c18f"),
    "example_2013.dxf": (850618, "e8c0f7254b02c3e036d6ceacbbbfaa60b9d06563", "951f7910d1ea8ccc2d1eae9556c2f3f05a0197e6379fbf13d40f660df95a9ce3"),
    "example_2018.dwg": (149218, "8950658a3a8a03ab6e9d0f9ea84f525f17e01c35", "7bc7721224003062b237845842b7a976e46771c37eba6833b9ed3712e7a5a65a"),
    "example_2018.dxf": (845818, "589fbe42143b6d3e6796c9fc389c521f5d346ad2", "e64b0cfb6e1587f9d2bb4387d59064efa5bc667cda9ecbc00313459b304bb997"),
}
SCRIPTS = ("build.sh", "convert.c", "probe.mjs", "worker.mjs", "browser.mjs",
           "runtime-probe.mjs", "reverse-probe.mjs", "reverse-fixture.py")

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def baseline(name):
    return subprocess.check_output(
        ["git", "show", f"{BASE}:experiments/hardened-cad/{name}"], cwd=HERE)

def recipe(label, raw):
    if label == "control":
        return raw
    if label == "diagnostic":
        anchor = b'git -C "$src" submodule update --init --recursive --depth 1\n'
        return trace.replace_once(raw, anchor, anchor +
            b'python3 "$here/../../../trace-q08.py" "$src"\n')
    if label != "candidate":
        raise ValueError("Unapproved engine")
    raw = trace.replace_once(raw, FORK.encode(), UPSTREAM.encode())
    raw = trace.replace_once(raw, PIN.encode(), CANDIDATE.encode())
    anchor = b'git -C "$src" checkout --detach FETCH_HEAD\n'
    return trace.replace_once(raw, anchor, anchor +
        ('test "$(git -C "$src" rev-parse HEAD)" = ' + CANDIDATE + '\n').encode())

def fetch(repo, commit, name, limit):
    url = f"https://raw.githubusercontent.com/{repo}/{commit}/{name}"
    with urllib.request.urlopen(url, timeout=30) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Download exceeds expected bound")
    return raw

def fixture(name):
    size, blob, sha = FIXTURES[name]
    data = fetch(FORK, PIN, "test/test-data/" + name, size)
    if (len(data), trace.blob(data), digest(data)) != (size, blob, sha):
        raise ValueError("Fixture identity mismatch: " + name)
    return data

def compare_runtime(raw):
    # Identical case inputs and browser containment for both engines.
    # Changed complex status is a diagnostic observation, never acceptance.
    anchor = b"  assert.equal(result.kind,'failed');assert.equal(result.status,4);assert.equal(result.output,undefined);"
    replacement = b"""  if(result.kind==='converted'){
    assert.equal(result.status,undefined);assert.ok(result.output?.length);
    await writeFile('candidate-only-complex-'+year+'.dxf',Uint8Array.from(result.output),{flag:'wx'});
  } else {
    assert.equal(result.kind,'failed');assert.equal(result.output,undefined);
    assert.ok(Number.isInteger(result.status)&&result.status!==0,'No native status; investigate');
  }"""
    return trace.replace_once(raw, anchor, replacement)

def prepare():
    target = LOCAL / "q08-prepared"
    LOCAL.mkdir(exist_ok=True)
    target.mkdir()  # no reuse; a failed preparation remains evidence
    inputs = target / "inputs"
    inputs.mkdir()
    manifest = {"baseline": BASE, "engine_pins": {"control": PIN, "diagnostic": PIN,
                "candidate": CANDIDATE}, "sdk_pin": SDK, "common_ancestor": COMMON,
                "fixtures": {}, "recipes": {}, "state": "prepared-not-compiled"}
    for name in FIXTURES:
        raw = fixture(name)
        dest = inputs / Path(name).name
        dest.write_bytes(raw)
        manifest["fixtures"][name] = {"bytes": len(raw), "git_blob": trace.blob(raw),
                                     "sha256": digest(raw)}
    decoder = fetch(FORK, PIN, "src/decode.c", 2 * 1024 * 1024)
    trace.trace_decoder(decoder)  # verifies pinned blob and patch anchors
    decoder_file = LOCAL / "decode.c"
    if decoder_file.exists():
        if decoder_file.read_bytes() != decoder:
            raise ValueError("Existing decoder differs")
    else:
        decoder_file.write_bytes(decoder)
    for label in ("control", "diagnostic", "candidate"):
        dest = target / label
        dest.mkdir()
        (dest / "pairs").mkdir()
        for name in FIXTURES:
            source = inputs / Path(name).name
            shutil.copyfile(source, dest / ("source.dwg" if name == "2000/Line.dwg" else "pairs/" + source.name))
        identities = {}
        for name in SCRIPTS:
            raw = baseline(name)
            if name == "build.sh":
                raw = recipe(label, raw)
            if name == "convert.c" and label == "diagnostic":
                raw = trace.trace_bridge(raw)
            (dest / name).write_bytes(raw)
            identities[name] = digest(raw)
        raw = compare_runtime(baseline("runtime-probe.mjs"))
        (dest / "comparison-runtime.mjs").write_bytes(raw)
        identities["comparison-runtime.mjs"] = digest(raw)
        manifest["recipes"][label] = identities
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    prepare()
