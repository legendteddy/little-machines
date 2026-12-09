#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
root="$(cd "$(dirname "$0")/../../.." && pwd)"
localdir="$root/experiments/hardened-cad/qa-q02/local"
mkdir -p "$localdir"
base=https://raw.githubusercontent.com/mlightcad/libredwg-web/014fa3d19e0f0728400d27820d2322d057322050
fetch() {
  local path="$1" file="$2" expected="$3"
  test ! -e "$localdir/$file"
  curl -fsSL --max-time 45 "$base/$path" -o "$localdir/$file"
  test "$(git hash-object --no-filters "$localdir/$file")" = "$expected"
  sha256sum "$localdir/$file"
}
fetch src/decode.c decode.c fa50791aa2013b77f32730ba74f04d3a237cfbc3
fetch test/test-data/2000/Line.dwg Line.dwg 72d554dad8d64089e37355bba2d1f63575ac7c52
fetch test/test-data/example_2000.dwg example_2000.dwg 81d301de34b1d155edbfc8806c15eca4ac53c354
fetch test/test-data/example_2013.dwg example_2013.dwg c59dee0d9551502508d03dcd7026a4d1e9ea520f
fetch test/test-data/example_2018.dwg example_2018.dwg 8950658a3a8a03ab6e9d0f9ea84f525f17e01c35
