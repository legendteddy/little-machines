# CAD-Q03 / LM-A03 qualification report (2026-12-09)

Status: ready for independent coordinator review; M0 Lab only. CAD-05 and CAD-06 addressed within the restricted planar/metadata scope. Not a promotion or release decision.

## Provenance and isolation

Baseline: 6978ea5cc2d6e3b118f7888efdf76c45e28530ec. Immutable review: 682c6a1f57f26bef7394ce273749399167b6b4df (docs/CAD-FOUNDATION-REVIEW.md). Coordination register read remotely at 678a3be3f5b9f00211a7106e313a098c8b48602b; not merged. Origin verified as https://github.com/legendteddy/little-machines.git. Initial primary main cbd92460f1d6d1429cefb455749db20f9c19a68d, existing Codex lab/cad-foundation at baseline. Branch/path absent locally and remotely before creation. Task worktree C:\Users\thoma\Documents\Little-Machines-Worktrees\CAD-Q03, branch agents/cad-q03-operation-contracts, initially clean at baseline. All changes confined to experiments/converter-ui owned paths. No changes to native/planar/comparator engines, central docs/register, workflow files, main, production manifest or native pin. See commit history for exact delivery SHA.

## Implemented and verified in tested scope

- Contract v2 requests/results and processing record v3 (incompatible with baseline record v2). Explicit operation profiles, resource/cancellation policy, route identity, exact Git source blobs checked by tests, typed errors, failure records and structured evidence. Both existing restricted routes remain manual Lab choices; no DWG callable route.
- Bounded standalone DXF metadata/record inspection with explicit unknown revision/units and uninspected types/sections. Local JSON output, no fabricated geometry or preview.
- Shared generated-only SVG structural, numeric, scale, path/arc and containment checks in Node/worker/UI; non-arc extrema agree with reported bounds when applicable. DXF readback rejects nonfinite, degenerate, out-of-viewport and unsupported generated records; compares counts by type, version/units, bounds and validates preview. Per-file fidelity remains unverified.
- Queue termination and discard, no stale result URL, local failure record including cancellation/timeout, fresh-worker retry and deadline check before/after result acceptance. Strict CSP retained; new same-origin module asset explicitly allowlisted in test server.

## Tooling

Windows; Git 2.56.1.windows.1, Node v26.13.1, CPython 3.12.10, uv 0.13.5. Isolated task venv created with uv; ezdxf==1.4.4 and playwright==1.57.0. Resolved test-only transitive versions: fonttools 4.69.1, greenlet 3.5.6, numpy 2.5.5, pyee 13.0.1, pyparsing 3.3.3, typing-extensions 4.16.0. No runtime dependency added; existing installed browser executables used, isolated contexts/profiles. Environment ignored, no binaries/fixtures committed.

## Actual tests

Commands use the isolated Python interpreter. All commands below returned exit 0 in the final relevant runs; unchanged planar engines/suites were tested during task and their hashes were verified. No CI run on this task branch (existing workflows filter Lab branch names; Q06 owns workflow integration).

| Command / working directory | Result |
| --- | --- |
| node --test experiments/converter-ui/operations.test.mjs experiments/converter-ui/dxf-inspect.test.mjs (root) | 14 tests, 14 pass, 0 fail/skip; multiple positive/negative cases per test; exact engine/adapter/worker/UI/validator/inspector Git blob checks |
| python experiments/converter-ui/qa-q03/fixture-readback.py (root) | 4 synthetic actual-operation fixtures: forward mm/in independent XML+analytic geometry and ezdxf-generated metadata oracle; reverse mm/in independent ezdxf read/audit (0 errors/fixes) and analytic line/circle/open/closed signed-bulge topology |
| python experiments/converter-ui/test.py --browser chromium | 7 logged integration groups pass, Chromium 143.0.7499.4 |
| same --browser chrome | 7 groups pass, Chrome 158.0.8127.108 |
| same --browser msedge | 7 groups pass, Edge 158.0.4370.61 |
| same --browser firefox | 7 groups pass, Firefox 144.0.2 |
| same --browser webkit | 7 groups pass, Playwright WebKit 26.0 (not native Safari) |
| python test.py (experiments/dxf-svg) | 2 independent scale/geometry fixtures, 14 rejection cases pass |
| python browser-test.py (experiments/dxf-svg) | Chromium 143.0.7499.4: 6 signed-bulge cases, closing arc, malformed/degenerate rejection pass, offline zero observed network requests |
| python test.py (experiments/svg-dxf) | 10 geometry and 20 rejection cases pass |
| python browser-test.py (experiments/svg-dxf) | Chromium 143.0.7499.4: 10 geometry and 20 rejection cases pass, offline zero observed network requests |
| python roundtrip.py (experiments/svg-dxf) | 2 limited physical-unit geometry/translation cases pass (not independent general round-trip evidence) |

UI integration uses actual file controls/downloads/records and SHA-256 assertions, independent ezdxf audit/geometry for reverse circle, inspection JSON, failure record schema/error, queue cancellation/retry, limits, mobile viewport/keyboard, simulated timeout, simulated dispatch stall with worker termination and deliberately invoked stale callback after successful retry. All five report restricted network and no observed external request, unexpected method/body or page errors. Dispatch stall intercepts first postMessage; actual mid-parser interruption is not proven. No peak-memory measurement.

Initial test failures retained in execution history: system Python had ezdxf 1.4.5/Playwright 1.65.2 with missing matching Chromium; reverse and roundtrip were first invoked from root (relative import failure). Resolved with isolated pinned venv and correct suite directories. First pinned Chromium UI run failed only new failure-record assertion (expected SVG_ROOT for non-self-closing unsafe SVG; actual UNSUPPORTED_ATTRIBUTE). Corrected test oracle; all five final browser runs passed. Initial unsupported PowerShell UTF8-no-BOM encoding write attempts made no changes; corrected with explicit .NET UTF8 encoding. No gate relaxation.

## Implemented but not fully verified / limitations

Structural and numeric checks cannot prove source-output equivalence: geometry altered within the viewport can pass invariants, particularly arc geometry. The generated SVG parser is deliberately generator-specific; not a general sanitizer. Bounds comparisons use numerical roundoff allowances, not manufacturing tolerances. Supported header profiles are not a full revision qualification; unknown geometry/blocks/layout/visibility semantics are expressly excluded from inspection. New group/section limits can reject previously accepted complex files. Output size checks occur after generation; no hard heap cap, real device coverage, exhaustive fuzzing or mid-parser cancellation proof. Node is synchronous and requires caller-supplied isolation/deadline; browser main-thread acceptance cannot be preempted but late results are discarded. Native Safari, independent CAD application import, native DWG, full document semantics, P0 comparator/security and deployment/production gates remain unqualified. No private drawings, telemetry, licences or binaries added. All fixtures synthetic generated in tests; test dependencies not distributed.

## Integration / proposed not implemented

Q06 to independently inspect branch/ancestry/owned diff, run exact commands above, include inspection and independent fixture script in mandatory CI, preserve new build-identity asset mapping and regenerate exact source IDs when integrating affected modules. Q05 may use contract and synthetic checks for independent cross-browser/CAD QA. Native route integration remains expressly deferred pending Q01/Q02/Q04/Q05/Q06 evidence and coordinator/owner approval. No request to reassign existing planar/native ownership; no release or manufacturing tolerance decision sought. Maintain M0 active and M1 unqualified.
