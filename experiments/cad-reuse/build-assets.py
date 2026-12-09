"""Generate local-only WASM modules from exact locked Rust builds; never commit dist."""
import argparse
import base64
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINS = {"craft": "dac0a27ac63fc7e77d78a94a0485466e6c3771a3",
        "acadrust": "a0dcab7f550953dff02252a0b941a47918142097d50071311135253f0c5fd84f"}
NAMES = {"craft": "lm_craft_dxf", "acadrust": "lm_acadrust_probe"}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cargo", default="cargo")
    p.add_argument("--bindgen", required=True)
    p.add_argument("--toolchain", default="1.100.0")
    p.add_argument("--engine", choices=(*PINS, "both"), default="both")
    a = p.parse_args()
    import os
    env = dict(os.environ, CARGO_TARGET_WASM32_UNKNOWN_UNKNOWN_RUSTFLAGS="-C link-arg=--max-memory=268435456", CARGO_BUILD_JOBS="2")
    version = subprocess.check_output([a.bindgen, "--version"], text=True).strip()
    if version != "wasm-bindgen 0.2.130":
        raise SystemExit("wrong bindgen version")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    for engine in PINS if a.engine=="both" else [a.engine]:
        target = ROOT / "dist" / ("target-" + engine)
        subprocess.run([a.cargo, "+"+a.toolchain, "build", "--locked", "--release", "--lib",
                        "--target", "wasm32-unknown-unknown", "--target-dir", str(target),
                        "--manifest-path", str(ROOT/engine/"Cargo.toml")], env=env, check=True)
        subprocess.run([a.bindgen, "--target", "web", "--out-dir", str(dist), "--out-name", engine,
                        str(target/"wasm32-unknown-unknown"/"release"/(NAMES[engine]+".wasm"))], check=True)
        wasm = (dist/(engine+"_bg.wasm")).read_bytes()
        sha = hashlib.sha256(wasm).hexdigest()
        (dist/(engine+"-bytes.mjs")).write_text("export const pin="+json.dumps(PINS[engine])+";\nexport const sha256="+json.dumps(sha)+";\nexport const base64="+json.dumps(base64.b64encode(wasm).decode())+";\n", encoding="ascii")
        print(engine, len(wasm), sha, flush=True)
    engines = [name for name in PINS if (dist/(name+"-bytes.mjs")).exists() and (dist/(name+".js")).exists()]
    (dist/"availability.mjs").write_text("export const engines="+json.dumps(engines)+";\n",encoding="ascii")

if __name__ == "__main__":
    main()
