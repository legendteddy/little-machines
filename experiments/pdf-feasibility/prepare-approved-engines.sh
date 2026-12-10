#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Hosted qualification setup, never deploys.
set -euo pipefail
engine="${1:?engine output}"
renderer="${2:?renderer output}"
mkdir "$engine" "$renderer"
docker run --rm --mount "type=bind,src=$PWD/experiments/pdf-feasibility,dst=/qa,readonly" --mount "type=bind,src=$engine,dst=/output" \
  emscripten/emsdk@sha256:f174124ff798a3ead1abef247d9a849c270b642d552fea500a42565ff210f765 \
  bash -ec 'apt-get update -qq && apt-get install -y --no-install-recommends cmake build-essential curl ca-certificates && bash /qa/build-capped.sh /output'
python3 experiments/pdf-feasibility/wasm_memory.py "$engine/qpdf-core.wasm" 96
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
curl -fsSL --max-time 70 https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-6.5.438.tgz -o "$temp/pdfjs.tgz"
echo "7461aefcd27c4ef0dd76f9ca5760f09466eb6b3f934432670c12132e7b3d6faa  $temp/pdfjs.tgz" | sha256sum -c -
python3 experiments/pdf-feasibility/audit-renderer.py "$temp/pdfjs.tgz"
tar -xzf "$temp/pdfjs.tgz" -C "$renderer" --strip-components=3 package/legacy/build/pdf.min.mjs package/legacy/build/pdf.worker.min.mjs
