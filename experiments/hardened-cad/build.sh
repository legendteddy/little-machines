#!/usr/bin/env bash
# Experimental source build; no publication or remote conversion service.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
src="$work/libredwg"
sdk="$work/emsdk"
git init -q "$sdk"
git -C "$sdk" remote add origin https://github.com/emscripten-core/emsdk.git
git -C "$sdk" fetch --depth=1 origin refs/tags/6.0.0
git -C "$sdk" checkout --detach FETCH_HEAD
test "$(git -C "$sdk" rev-parse HEAD)" = d223ae73c6998296e3ab27cf81dc2c2c9fd383de
"$sdk/emsdk" install 6.0.0
"$sdk/emsdk" activate 6.0.0
set +u
source "$sdk/emsdk_env.sh"
set -u
emcc --version
git init -q "$src"
git -C "$src" remote add origin https://github.com/mlightcad/libredwg-web.git
git -C "$src" fetch --depth=1 origin 014fa3d19e0f0728400d27820d2322d057322050
git -C "$src" checkout --detach FETCH_HEAD
git -C "$src" submodule update --init --recursive --depth 1
(cd "$src" && autoreconf -f --install --symlink -I m4)
mkdir "$src/build-wasm"
cd "$src/build-wasm"
emconfigure ../configure CFLAGS="-O2 -sUSE_ZLIB=1 -DNDEBUG" CC=emcc --enable-release --disable-docs --disable-python --disable-bindings --disable-shared --disable-json
emmake make -j2 -C src
mkdir -p "$here/build"
# Bound the disposable worker heap; browser/process overhead is separate.
emcc "$here/convert.c" src/.libs/libredwg.a -O2 -sUSE_ZLIB=1 \
  -I"$src/include" -I"$src/src" -I"$src/build-wasm/src" \
  --no-entry -sMODULARIZE=1 -sEXPORT_ES6=1 -sDYNAMIC_EXECUTION=0 \
  -sINITIAL_MEMORY=64MB -sMAXIMUM_MEMORY=256MB -sALLOW_MEMORY_GROWTH=1 \
  -sSTACK_SIZE=5MB -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8 \
  -sEXPORTED_FUNCTIONS=_lm_dwg_to_dxf,_lm_dxf_to_dwg -sFORCE_FILESYSTEM=1 \
  -o "$here/build/engine.mjs"
sha256sum "$here/build/engine.mjs" "$here/build/engine.wasm"
wc -c "$here/build/engine.mjs" "$here/build/engine.wasm"
