#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Run inside the exact environment selected in .github/workflows/pdf-feasibility.yml.
set -euo pipefail
output="${1:?Choose an output directory mounted on the host}"
[[ -d "$output" && ! -e "$output/qpdf-core.wasm" ]]
[[ "$(emcc -dumpversion)" == 6.0.8 ]]
emcc --version | grep -F aeb67926e7de656da38bc807d83050af93578758
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --max-time 90 https://github.com/qpdf/qpdf/releases/download/v12.4.3/qpdf-12.4.3.tar.gz -o "$tmp/source.tgz"
echo "c65364f01a47bdbbe3347288fcb47974138192b780827ef815fc677429733563  $tmp/source.tgz" | sha256sum -c -
mkdir "$tmp/source"
tar -xzf "$tmp/source.tgz" -C "$tmp/source" --strip-components=1
ports="$(em-config EMSCRIPTEN_ROOT)/tools/ports"
grep -F "VERSION = '1.3.2'" "$ports/zlib.py"
grep -F "HASH = '16fea4df307a68cf0035858abe2fd550250618a97590e202037acd18a666f57afc10f8836cbbd472d54a0e76539d0e558cb26f059d53de52ff90634bbf4f47d4'" "$ports/zlib.py"
grep -F "VERSION = '9f'" "$ports/libjpeg.py"
grep -F "HASH = '7f733d79cf176c690dcf127352f9aa7ec48000455944f286faae606cdeada6f6865b4a3f9f01bda8947b5b1089bb3e52d2b56879b6e871279ec5cbd1829304dc'" "$ports/libjpeg.py"
embuilder build zlib libjpeg
sysroot="$(em-config CACHE)/sysroot"
libraries="$sysroot/lib/wasm32-emscripten"
compile="-O2 -fwasm-exceptions"
link="$compile -sDYNAMIC_EXECUTION=0 -sMODULARIZE=1 -sEXPORT_NAME=createQpdfCore -sENVIRONMENT=web,worker -sALLOW_MEMORY_GROWTH=1 -sINITIAL_MEMORY=16777216 -sMAXIMUM_MEMORY=100663296 -sSTACK_SIZE=2097152 -sINVOKE_RUN=0 -sEXIT_RUNTIME=0 -sFORCE_FILESYSTEM=1 -sINCOMING_MODULE_JS_API=wasmBinary,locateFile,print,printErr,thisProgram -sEXPORTED_RUNTIME_METHODS=FS,callMain"
emcmake cmake -S "$tmp/source" -B "$tmp/build" -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DBUILD_DOC=OFF -DINSTALL_EXAMPLES=OFF \
  -DINSTALL_PKGCONFIG=OFF -DINSTALL_CMAKE_PACKAGE=OFF -DUSE_IMPLICIT_CRYPTO=OFF -DREQUIRE_CRYPTO_NATIVE=ON \
  -DPKG_CONFIG_EXECUTABLE=/usr/bin/false -DZLIB_H_PATH="$sysroot/include" -DZLIB_LIB_PATH="$libraries/libz.a" \
  -DLIBJPEG_H_PATH="$sysroot/include" -DLIBJPEG_LIB_PATH="$libraries/libjpeg.a" \
  -DCMAKE_C_FLAGS="$compile" -DCMAKE_CXX_FLAGS="$compile" -DCMAKE_EXE_LINKER_FLAGS="$link"
cmake --build "$tmp/build" --target qpdf -j2
cp "$tmp/build/qpdf/qpdf.js" "$output/qpdf-core.js"
cp "$tmp/build/qpdf/qpdf.wasm" "$output/qpdf-core.wasm"
cp "$tmp/source/LICENSE.txt" "$output/QPDF-LICENSE.txt"
cp "$tmp/source/NOTICE.md" "$output/QPDF-NOTICE.md"
sha256sum "$output"/qpdf-core.{js,wasm}
