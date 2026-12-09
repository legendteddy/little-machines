# Q06 runner handoff for CAD-Q08 (proposed, not executed)

Owner/Lead Coordinator must relay the Q06 isolated runner and serial resource approval. Do not start heavy builds from Windows, repair WSL, modify CI, trigger paid runs, or share mutable installations. Run in a fresh disposable Linux worktree or clone of the final Q08 SHA, with baseline bb955d3dca65de80568960f47098bbc25f456aa7 available to git show; no secrets or production files. Q06 owns runner/image/resource caps and isolated artifact handling. No public binary, reference drawing, derivative or vulnerability sample publication. Run preparation with approved source/package connectivity; runtime offline/loopback only. All unverified outputs are private diagnostics, never deliverables.

## 1. Prepare exact recipes and inputs

From repository root (Linux, bash). Record runner image identity, uname, compiler/binutils/autotools, Node, Python, npm, exact resolved package metadata, and process/memory/cgroup limits. Use Python 3.12 and versions below; confirm package compatibility before changing anything.

    git rev-parse HEAD
    git status --short
    git cat-file -t bb955d3dca65de80568960f47098bbc25f456aa7
    cd experiments/hardened-cad/qa-q02
    mkdir -p local
    python3 -m venv local/venv
    local/venv/bin/python -m pip install ezdxf==1.4.4 fonttools==4.69.1 numpy==2.5.5 pyparsing==3.3.3 typing-extensions==4.16.0
    local/venv/bin/python prepare-q08.py
    local/venv/bin/python source-compare-q08.py
    local/venv/bin/python prepare-runtime-q08.py
    local/venv/bin/python test-prepare-q08.py -v
    local/venv/bin/python trace-source.test.py
    node --test output-bound.test.mjs

The root of each engine run is local/q08-prepared/LABEL (control, diagnostic, candidate). Never reuse a compiled run directory. Exact fixture identities and recipe hashes in local/q08-prepared/manifest.json; synthetic hashes in reverse-inputs.json. Re-generated synthetic metadata can differ from Windows, but both engines MUST use identical actual bytes within this run. Use isolated package/browser cache paths for each engine, never shared mutable installations. Preserve originals. The original control recipe is unmodified, Emscripten 6.0.0 SDK d223ae73c6998296e3ab27cf81dc2c2c9fd383de; historical emcc compiler afa15e0c56d1292e073c2c91bafc1d5e0cdf0dd3 (verify actual). Candidate source exact pin a8f182c481137408f413fed77194ef3e1d40c193, baseline 014fa3d19e0f0728400d27820d2322d057322050. Build hardening remains -DNDEBUG, release, -O2, ZLIB, no dynamic execution, 64/256 MiB heap, 5 MiB stack, same exported functions/runtime methods. Log actual source/toolchain/submodule identities, configure macros and generated imports/FS/glue (read-only capture inside isolated build before temporary-source cleanup). Do not assume candidate DWG_HAVE_MMAP or HAVE_SYS_MMAN_H value. Q06 to record exact environment and resource boundaries, not just runner label.

## 2. Serial actual build stages

Use only the Q06 authorised isolated environment. From qa-q02, ONE stage at a time:
    (cd local/q08-prepared/control && timeout 540s bash build.sh >build.log 2>&1)
    (cd local/q08-prepared/diagnostic && timeout 540s bash build.sh >build.log 2>&1)
    (cd local/q08-prepared/candidate && timeout 540s bash build.sh >build.log 2>&1)

These are separate commands, not a parallel loop or an instruction to continue after an unexpected failure. Capture each exact exit status and log; sha256sum and wc -c build/engine.mjs build/engine.wasm only on actual success. Candidate configure may fail because its release guard requires cross-compatible plotutils. If observed, retain failure and ask coordinator for scoped resolution; do not install shared tools, disable release or change approved pin/flags. Do not patch any candidate without explicit bounded decision and evidence; no second candidate. Stop/reassess before expensive subsequent stages if earlier safety checks fail.

## 3. Control and diagnostic class handling

Run in each of control/diagnostic dirs separately, with timeout and private stdout/stderr:
    timeout 45s node probe.mjs source.dwg simple.dxf >simple.log 2>&1
    timeout 45s node probe.mjs pairs/example_2000.dwg complex-2000.dxf >complex-2000.log 2>&1
    timeout 45s node probe.mjs pairs/example_2013.dwg complex-2013.dxf >complex-2013.log 2>&1
    timeout 45s node probe.mjs pairs/example_2018.dwg complex-2018.dxf >complex-2018.log 2>&1

Capture exact status/exit for EACH, not merely script success. Historical complex case expectation: nonzero status 4, no output file. If new control differs, stop and investigate. Diagnostic may fail/crash before trace completion; do not invent class or chain. Inspect first LM_Q02 decode-variable-fallback followed by LM_Q08 declared-class, decoder-object-status, decode-return, bridge read/write-status and writer-section events in order; match object index and handle to common graph, trace owner/xdic/reactor refs with cycle/unresolved/truncation checks. Class declaration alone or companion chain does not establish decoder encounter or causality. Inspect error sentinel -1/reallocation and nonzero section statuses, no changes to original thresholds; compare control/trace outcomes. Never run diagnostic on malformed or private input. Validate simple.dxf using integrated experiments/cad/validate_line.py. Raw logs/outputs stay local.

## 4. Browser regression and independent gates

In control and candidate each, use isolated npm install and browser path, playwright@1.57.0 with lifecycle scripts disabled, exact resolved versions recorded; install Chromium via existing Playwright command only in approved runner. Use the same browser build/configuration. For example, in each LABEL:
    export PLAYWRIGHT_BROWSERS_PATH="$PWD/browser-cache"
    npm install --no-save --ignore-scripts --no-audit --no-fund playwright@1.57.0
    ./node_modules/.bin/playwright install chromium

Then control: timeout 210s node runtime-probe.mjs. Candidate: timeout 210s node comparison-runtime.mjs. Same 13 cases; candidate differences in complex statuses captured without passing a release gate. If assertion fails, record case and not-run remainder, investigate and rerun on fresh scratch; never hide it. Capture actual browser version, runtime logs, statuses, output SHA256s, heap observations and request counts; no new runtime evidence inferred from historic logs. If candidate status zero for complex case, scratch DXF candidate-only-complex-YEAR.dxf MUST pass Q01 v2 evidence gate before any claim; no public delivery. Use separate compare/gate commands (no masked exit):
    python experiments/cad/compare_paired.py REF.dxf OUT.dxf >report.json
    python experiments/cad/release_gate.py <report.json

Run integrated comparator/gate tests from root: python -m unittest discover -s experiments/cad -p test_release_gate.py -v and python -m unittest discover -s experiments/cad/qa-q01 -p 'test_*.py' -v. Exact comparison report and gate statuses for every output. Gate 2 or missing evidence blocks. Reference self gate 2 for all three complex files in Q08 local evidence. Simple independent analytic line check is limited to that fixture. Reverse same-engine check is diagnostic only. No manufactured tolerance.

Q05: original synthetic fixtures under local/q08-prepared/synthetic-q05. Preserve exact input hash and native output hash. At minimum use unchanged reverse-probe.mjs with exact synthetic input and unique ignored output/readback paths per engine; for each four-profile Q05 case record both conversion and readback statuses. Even if a diagnostic DWG exists after same-engine readback failure, treat it unverified/blocked. For browser-native evidence, extend a private copy of the same strict-CSP runtime harness with those four explicit reverse cases; never alter shared worker or Q05 harness. The actual four-profile browser harness is still proposed, not implemented. Q05 runs its mandatory independent gate (cad_import.py mandatory with exact output, distinct libdxfrw d68fb1ed937ad2a74a54f6208277ec10a1b031b0 executable hash/provenance, actual CAD application and isolated evidence dir). Require all claimed fixture checks with no audit fixes/errors, never substitute same engine. Coordinate authorised artifact sharing through owner (no raw public reference artifacts, no public native binaries). Q05 decides its independent result.

## 5. Actual generated filesystem and resource test

From qa-q02 after the corresponding build and prepared reverse controls:
    timeout 45s node actual-fs-probe-q08.mjs control direct-write
    timeout 45s node actual-fs-probe-q08.mjs control truncate
    timeout 45s node actual-fs-probe-q08.mjs control mmap
    timeout 45s node actual-fs-probe-q08.mjs control unexpected-file
    timeout 45s node actual-fs-probe-q08.mjs control forward-small
    timeout 45s node actual-fs-probe-q08.mjs control forward-normal
    timeout 45s node actual-fs-probe-q08.mjs control reverse-small
    timeout 45s node actual-fs-probe-q08.mjs control reverse-normal

Repeat separately with candidate only after actual approved build. Each independent process and module; capture exit code, JSON, Node maxRSS, WASM linear heap, JS backing/capacity, output hash or no output and wall time. This is an actual-generated-module test proposal, not measured browser memory. Direct FS calls do not prove syscall coverage: inspect generated glue and imports for fd_write, ftruncate/fallocate, append, mmap/msync/direct stream ops, temporary file creation and bypasses; trace actual calls and confirm bound checks occur before allocations. Native reverse allocator/mapped mode is separate from JS output bound. Only after real evidence can an experimental isolated worker integrate adapter; never deploy or modify shared worker merely to force a pass.

Still required (not implemented/executed here): bounded original synthetic expansion/malformed/allocator exhaustion tests, native encoder allocation instrumentation, actual in-progress cancellation and timeout (not merely on started event), repeated recovery/no stale/partial output, real browser process RSS and JS/WASM memory measurements separately, CSP/no-egress incl online attempted network paths, representative browsers/devices, fuzz/sanitizer and advisory/rights closure. Use Q06's isolated process/cgroup time/memory/output caps and private logs; report exact cases, metrics, errors and missing evidence. No vulnerability sample publication or private drawing. Native release and candidate adoption remain separate coordinator/owner decisions.
