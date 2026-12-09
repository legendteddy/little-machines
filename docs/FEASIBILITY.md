# Feasibility and risk register

Baseline 2026-12-09. Desk research, synthetic DXF fixture baseline and successful bounded Node.js WASM conversion experiment. Candidate selections remain provisional; no browser or production-grade CAD validation yet.

| Risk | Severity | Required evidence / mitigation |
| --- | --- | --- |
| DWG read/write fidelity | High | Separate tests across representative versions and entities; independent CAD readers; reject unsafe outputs |
| Parser security | High | Review LibreDWG warnings; isolate, bound and fuzz parser; fail closed; workers alone insufficient |
| Licensing | High | Pin versions and inspect actual licences/transitives; corresponding source/build scripts/notices; models, icons, fonts and fixture rights |
| Irreversible conversion | High | Per-direction loss model and warnings, independent invariants; no restoration claims |
| Browser memory/CPU | High | Resource budgets, cancellation, bounded queue, representative tests |
| Confidentiality | High | No file egress, private fixtures excluded, secure preview, explicit cloud-browser distinction |
| Local MCP path security | High | Canonical allowlisted roots, symlink and overwrite tests, no implicit network or shell |
| Optional telemetry | Medium/high | Consent, strict event allowlist, metadata/retention review, free-tier limits, no file egress; provider unselected, activation pending approval |
| Static hosting | Medium/high | Asset/bandwidth limits, headers, hosting terms, portability; no paid resources without approval |
| WebMCP portability | Medium | Optional early-preview browser feature; feature detection and fallback |
| Scope creep | High | Vertical slice first; independent app admission criteria; no empty frameworks |
| OCR and AI fidelity | Medium/high | Benchmark language/layout/table extraction separately; user review of uncertain results |
| Office layout fidelity | High | Separate extraction vs reconstruction tests; never advertise exact reconstruction without evidence |

## Candidate engines

- GNU LibreDWG and mlightcad/libredwg-web: investigate browser and Node WASM. Read/write capabilities and security are not production-verified.
- DXF: evaluate independent parser/writer and ezdxf as local development validator. SVG: supported subset, sanitised preview and explicit scale/transform mapping.
- Future candidates: SheetJS CE for spreadsheets, PDF.js/pdf-lib for PDF, Tesseract.js and PaddleOCR browser SDK for OCR, ONNX Runtime Web for justified local models. Do not install these during CAD feasibility.
- Review alternatives, actual licenses, active maintenance, size and conversion quality before selecting. No competitor feature claims assumed verified.

## Reference starting points

- LibreDWG: https://www.gnu.org/software/libredwg/ and https://github.com/LibreDWG/libredwg
- Browser CAD candidate: https://github.com/mlightcad/libredwg-web
- DXF validator candidate: https://ezdxf.readthedocs.io/
- MCP: https://modelcontextprotocol.io/
- Agent Skills: https://agentskills.io/specification
- WebMCP: https://developer.chrome.com/docs/ai/webmcp (early preview; not universally available)
- GitHub Pages limits: https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits
- Cloudflare Pages limits: https://developers.cloudflare.com/pages/platform/limits/
- Cloudflare static headers: https://developers.cloudflare.com/pages/configuration/headers/
- GPL: https://www.gnu.org/licenses/gpl-3.0.html

Sources are starting points for pinned-version verification, not evidence that this project has implemented or passed tests. Record experiment results here or in linked milestone evidence when performed.

## Experiment evidence

- [M0 CAD fixture baseline](../experiments/cad/README.md): ezdxf baseline and changed-geometry rejection passed; WASM candidate package retrieval blocked by DNS. No DWG conversion verified in that local baseline.

- [M0 WASM probe code and procedure](https://github.com/legendteddy/little-machines/tree/e89e90eafa4ccc0a35ee8e07b5a79573f15f5762/experiments/cad) — isolated lab branch; [successful GitHub Actions run 48227376995](https://github.com/legendteddy/little-machines/actions/runs/48227376995), job 148042367672, 2026-12-09. Node v22.23.5, Python 3.12.3, ezdxf 1.4.4. Installed @mlightcad/libredwg-web@0.9.10 with lifecycle scripts disabled; npm metadata GPL-3.0, unpacked size 9,600,644 bytes, WASM size reported by du as 7.6M; registry integrity sha512-XS4f534X39mg6mRc4UGCxElO9AvT9sPb3SCvyRWznFLkMlP3o4rbejVm2SUBKX1Zqb+vpQWvWvng43h8MAfZMw==. Full redistribution/licence review still pending.
- Synthetic five-entity DXF read smoke check passed (entity count and unknown-entity count). Public upstream Line.dwg AC1015 fixture retrieved and blob hash checked; DWG-to-DXF returned 332,448 bytes in 99.149119 ms (single-run conversion plus output write, excludes engine initialization and independent validation). Independent ezdxf read/audit: zero errors and fixes, one LINE on layer 0, units code 1 (inches), maximum coordinate difference 0.00004473799148030366 drawing units against rounded upstream AutoCAD listing; tolerance 0.0001 drawing units for this fixture only. Source fixture not committed. Local synthetic check of the same coordinate predicate accepted matching geometry and rejected 0.01-unit alteration.
- Decision: continue evaluating 0.9.10, not yet a production engine selection. Browser execution, larger representative fixtures, units/layer/curve fidelity, security, malformed files, cancellation and memory profiling remain pending. No exposed DWG writer was found in upstream raw binding declarations at reviewed commit 014fa3d19e0f0728400d27820d2322d057322050; reverse export remains a separate investigation. No release capability added, no deployment. Local npm remains blocked by DNS; CI experiment succeeded.

## Browser feasibility experiment (2026-12-09)

[Experiment source](https://github.com/legendteddy/little-machines/tree/583084d2ecf30ed66498d9263591cae9b7010f86/experiments/cad) and [successful run 48228355534](https://github.com/legendteddy/little-machines/actions/runs/48228355534), job 148045617612. Same pinned LibreDWG wrapper 0.9.10, public Line.dwg fixture, Playwright 1.51.1 and Chromium 134.0.6998.35. Browser worker initialized, invalid three-byte signature rejected, public fixture selected through file input and converted after browser context set offline. Blob download 332448 bytes; worker conversion 135.9 ms (single run, excludes initialization and independent validation). Zero observed server requests during offline conversion, zero observed external requests, no denied loopback requests. Independent ezdxf 1.4.4 read/audit: zero errors and fixes, one LINE on layer 0, units code 1, maximum coordinate difference 0.00004473799148030366 drawing units against rounded upstream reference.

Failed iterations are retained: run 48227936282 (worker initialization failure; separate JS loader absent from test asset mapping), run 48228069612 (double slash in WASM URL rejected by strict allowlist), run 48228193045 (strict worker CSP blocked dynamic JS evaluation). Fourth run permits unsafe-eval only on the disposable worker response; page CSP remains strict. This is diagnostic, not production approval. Evaluate rebuild without dynamic execution (e.g. Emscripten DYNAMIC_EXECUTION=0 and suitable Embind settings), verify bindings and strict CSP, review dependency/security provenance, and test parser limits and isolation before public release. Worker-only relaxation is not an accepted production default. Offline observation is fixture-specific, not comprehensive privacy/security proof. No offline PWA requirement introduced.

Decision: browser DWG-to-DXF feasibility demonstrated for a simple reference file. Keep capability registry unchanged until representative multi-entity fixtures, reverse export investigation, security and licence gates are addressed. No production deployment.

## Multi-entity companion-pair experiment (2026-12-09)

[Lab source](https://github.com/legendteddy/little-machines/tree/c908d54ea42937d73d1a11c66fabe815e9cd3aad/experiments/cad), [CI run 48228817148](https://github.com/legendteddy/little-machines/actions/runs/48228817148), job 148047167226. Pinned wrapper 0.9.10, ezdxf 1.4.4. The Node and Chromium simple-line regression tests passed again (browser 95.7 ms, zero observed network requests during offline conversion). Three upstream companion DWG/DXF pairs were downloaded and verified against pinned Git blob hashes; no private files used.

| DWG fixture | Conversion + write ms | Node RSS snapshot bytes | Independent output audit errors / fixes | Selected geometry comparisons |
| --- | ---: | ---: | --- | --- |
| 2000 | 186.945 | 226242560 | 0 / 183 | 33 matching, 2 spline differences |
| 2013 | 164.598 | 206413824 | 0 / 3 | 33 matching, 2 spline differences |
| 2018 | 163.436 | 216182784 | 0 / 3 | 33 matching, 2 spline differences |

Each output was generated and independently parsed. After ezdxf's in-memory audit, modelspace type counts, same-handle type correspondence, matched entity layers, layer-name sets and units (mm, code 4) matched each companion DXF. For each fixture selected geometry comparisons covered 2 arcs, 1 ellipse, 10 insert transforms, 8 lines, 11 lightweight polylines, 1 point and 2 splines. Both splines differed under diagnostic tolerances (absolute 1e-6, relative 1e-9). The reference DXFs had zero audit errors/fixes. No CIRCLE present in these pairs. Block internals, paper space, unsupported entity geometries and semantic fidelity are not established. Audit can mutate in-memory documents, so comparison results are not proof of pristine output. Companion DXFs may differ from original DWGs independently of conversion; root cause remains unknown. The CI job passed as an experiment, but all three pair comparisons returned differences_require_review; none passed the production gate. RSS is a post-operation Node snapshot, not peak or browser memory.

## Hardened-build research

Pinned upstream bindings/javascript/script/build-wasm.mjs specifies INITIAL_MEMORY=1GB, MAXIMUM_MEMORY=4GB, ALLOW_MEMORY_GROWTH=1, STACK_SIZE=5MB. Configuration is not measured physical memory and may differ from the installed binary until build provenance is established. High initial linear memory is a mobile/device compatibility risk. Emscripten documents DYNAMIC_EXECUTION=0 and EMBIND_AOT as candidates for avoiding runtime JS evaluation: https://emscripten.org/docs/tools_reference/settings_reference.html. LibreDWG explicitly cautions against browser exposure of untrusted inputs without hardened isolation: https://github.com/LibreDWG/libredwg/blob/master/doc/LibreDWG.texi. Review upstream security advisories and map fixes to exact source revisions before building/distributing. Do not assume the wrapper contains every fix. No hardened binary compiled or tested in this experiment.

Next: inspect exact spline field differences and audit fix categories using paired fixtures and independent geometry evidence; distinguish reference variation, representation-only differences and real geometry loss. Evaluate pinned hardened source build under strict worker CSP, keep memory/stack settings unchanged for the initial comparison, then benchmark bounded alternatives separately. No production capabilities promoted.

## Autonomous defect diagnosis and fail-closed verification (2026-12-09)

[Diagnostic run 48229183778](https://github.com/legendteddy/little-machines/actions/runs/48229183778), job 148048371941; [source-path and gate run 48229429813](https://github.com/legendteddy/little-machines/actions/runs/48229429813), job 148049202960; [lab code](https://github.com/legendteddy/little-machines/tree/bb27955a7c15eb6d28af14fae1d1d2b66bd39e1e/experiments/cad). All simple-line Node/browser regression checks passed again. Original inputs and raw converter outputs preserved.

- Raw spline handle 16E in each pair: 2,049 samples at corresponding normalized parameters, maximum difference 2.7363315744910916e-08 mm; sampled geometry matches within the 1e-6 diagnostic threshold, but flags, tolerances and knot representation differ. Handle 894: maximum corresponding-parameter difference 0.5386609950090487 mm in all three pairs; this is not a Hausdorff distance or proof of a particular manufacturing error. Control points and knots differ, fit points match.
- Cross-path source check using the same LibreDWG engine's convertEx reports both splines with fit points but no control points or knots, degree matching both reference/output, fit point coordinates matching within 1e-6. Source-path flags 9, companion DXF flags 1064, converted flags 8. This indicates that reconstruction/representation must be investigated rather than copying companion control points into output. Same-engine read path is not independent source truth and cannot establish whether either reconstructed curve is correct. Do not automatically rebuild or approximate splines without a verified reconstruction strategy.
- Audit repairs primarily include dangling dictionary entries and deletion of objects with invalid owners. A separate diagnostic ezdxf audit/save/reopen reduced fixes from 183 to 1 (2000) and 3 to 0 (2013 and 2018). However, the 2000 repaired output lost the LIGHT entity and all three retained spline discrepancies. Thus blanket automatic repair is rejected, including apparently clean modern outputs; no repair promoted into production.
- Added an experimental fail-closed gate on the comparison report and three unit tests (including seven injected defect cases and missing evidence). All tests passed; all six original/repaired pair outputs were rejected as expected in run 48229429813. The gate checks limited fixture evidence and does not provide a browser production validator; even passing results are limited_checks_match, never general correctness. No supported capabilities registered.

Decision: keep complex/repair-dependent outputs blocked in the lab. Remaining blockers: independent DWG source verification and fit-point spline reconstruction, owner/reference integrity in writer, strict-CSP source build and full security/licence/runtime review. No claim of engine defect correction. Owner instructed autonomous routine correction and verification before consolidated reporting; AGENTS.md updated accordingly.

## Narrow strict-CSP source-build experiment (2026-12-09)

[Experimental source](https://github.com/legendteddy/little-machines/tree/c3072cf7662359a42161d940969740be5b94274f/experiments/hardened-cad). Introduced a narrow C bridge to the same LibreDWG source revision, omitting Embind entirely for DWG-to-DXF. Fixed in-memory paths; nonzero read/write status blocks output. Build uses Emscripten 6.0.0, SDK commit d223ae73c6998296e3ab27cf81dc2c2c9fd383de, DYNAMIC_EXECUTION=0, upstream memory/stack settings for initial comparison. Separate bounded workflow with read-only permissions, no publication or deployment, 540-second build timeout and 12-minute job cap. Independent ezdxf line verification planned for Node and strict-CSP Chromium (offline after initialization).

First run 48230015716 failed at SDK commit fetch, before compilation. Retry 48230209312 failed at the same line; rereading the committed script showed that the fetch-line edit had not been persisted, though the SHA assertion had. Corrected line explicitly and verified exact committed script before advancing the lab branch. [Corrected run 48230341038](https://github.com/legendteddy/little-machines/actions/runs/48230341038) queued at time of this record; no hardened binary or strict-CSP conversion verified yet. Do not promote capability based on prepared code or queued CI.

Independent-reader candidate: LibreCAD/libdxfrw source d68fb1ed937ad2a74a54f6208277ec10a1b031b0 (GPL-2.0-or-later per README, C++17, CMake >=3.28) provides a distinct DWG decoder and dwg2dxf CLI. Upstream explicitly labels DWG coverage experimental; evaluate selected fixtures and compare independent geometry rather than treating it as definitive truth. Also identified @mlightcad/libdxfrw-web 0.1.0 as a possible alternate WASM decoder; no installation, test, licence audit or selection yet. Sources: https://github.com/LibreCAD/libdxfrw and https://www.npmjs.com/package/@mlightcad/libdxfrw-web. Reverse export, fit-point geometry and object ownership defects remain open.

## Parallel independent decoder investigation (2026-12-09)

[Independent decoder lab source](https://github.com/legendteddy/little-machines/tree/e20d508373ff5eb7335904bdf002c3e42e06ba25/experiments/independent-cad); [bounded CI run 48230661333](https://github.com/legendteddy/little-machines/actions/runs/48230661333). Added an isolated native Linux build and fixture comparison of LibreCAD/libdxfrw at pinned revision d68fb1ed937ad2a74a54f6208277ec10a1b031b0. Uses simple LINE and 2000/2013/2018 companion pairs, Git blob checks, ezdxf and existing diagnostic scripts. Compiles C++17/CMake in read-only CI, 10-minute job limit, 420-second compile and 45-second conversion limits. No application distribution. This distinct DWG decoder is experimental per upstream and is not an authoritative ground truth by itself. Its output must be evaluated against independent references; no engine selection or automatic repair based on unverified comparisons.

At observation, corrected strict-CSP run 48230341038 had passed toolchain preparation and was executing the source-build step; independent decoder run 48230661333 had started. Neither build nor subsequent validation had completed. Do not infer success from in-progress status. No new production capabilities, telemetry activation, costs authorised, scheduled task or deployment. Review actual completed logs before further changes; if the build budget or source retrieval fails, record the cause and evaluate bounded alternatives.

## Strict-CSP source-build result (2026-12-09)

[Successful run 48230341038](https://github.com/legendteddy/little-machines/actions/runs/48230341038), job 148052295106, source commit c3072cf7662359a42161d940969740be5b94274f. The narrow C conversion bridge compiled with DYNAMIC_EXECUTION=0, without Embind. The simple-line Node test returned status 0 and independent ezdxf verification passed. Chromium 134.0.6998.35 initialized the worker under strict CSP (wasm-unsafe-eval only, no unsafe-eval), converted with the browser context offline, returned 332448 bytes, and recorded zero network requests during conversion and zero observed external requests. Independent ezdxf 1.4.4 verification of browser output passed: zero audit errors/fixes, one LINE on layer 0, units code 1 (inches), maximum coordinate difference 0.00004473799148030366 drawing units against the rounded upstream AutoCAD listing.

Generated artifact sizes and SHA-256 (build evidence, not distributed assets):
- engine.mjs: 65483 bytes, 65fb1501fb5b66fcc31551f703aa481d3956b757fa7d128b4d931151100667d2
- engine.wasm: 7209909 bytes, 9c11267d4f1e5a9089b31d0a7d937a4c1b2e42ac63874a4d4881983ad6aa4f7c

Dynamic-JavaScript-evaluation compatibility blocker resolved for this narrow simple-line operation. No full security clearance implied: same upstream parser, original memory configuration, no independent repeat build, no complex-fixture qualification, no malformed-input or cancellation stress suite yet. The independent native decoder experiment remains in progress at observation. Keep the production registry unchanged. Next: qualify the hardened build against representative fixtures, add resource/cancellation tests, inspect independent decoder evidence, investigate DWG export separately and verify security/licence provenance.

## Independent decoder results and hardened runtime extension (2026-12-09)

[Independent decoder run 48230661333](https://github.com/legendteddy/little-machines/actions/runs/48230661333), job 148053357013. Pinned libdxfrw native CLI compiled successfully. The simple LINE conversion returned success but failed the independent ezdxf audit (errors or fixes; assertion occurred before geometry checks). All three complex companion conversions (2000/2013/2018) failed with the CLI's "Conversion failed" message. The diagnostic workflow succeeded because it intentionally records individual failures, not because the conversions passed. None of the four cases qualified; do not use this candidate as an automatic fallback or independent spline oracle.

Source-level investigation of pinned LibreDWG revision 014fa3d19e0f0728400d27820d2322d057322050: src/dwg.spec SPLINE scenario 2 DXF writer calls spline_from_fit_points twice to emit reconstructed knot/control-point counts and values. It also masks flag bits with ~0x420 for DXF export. src/geom.c spline_from_fit_points (around line 964) performs cubic interpolation using chord-length parameters and endpoint unit tangents where present, otherwise natural end conditions. This confirms a reconstruction path and explains why source fit points can match despite different output control points. It does not establish the exact cause of the 0.53866 mm corresponding-parameter discrepancy, or prove which reconstruction is correct. No interpolation changes made without authoritative geometry evidence.

[Runtime extension source](https://github.com/legendteddy/little-machines/tree/f7e1a22798398c71eea9b371f657f1a1dfd5a9ef/experiments/hardened-cad), [CI run 48231134876](https://github.com/legendteddy/little-machines/actions/runs/48231134876). Added single-use workers, start acknowledgement, termination/discard on cancellation or timeout, oversized and invalid-signature rejection, a truncated DWG with valid header, recovery in a fresh worker, and three complex browser conversions under strict CSP. Reuses the independently validated reference checks. Cancellation test observes the worker's pre-native-call start acknowledgement and discards the worker/output; it is not proof of interruption at any particular native instruction. Lab input limit 2 MiB; not a product quota. Job uses 16-minute cap, 540-second source-build and 210-second runtime-probe limits, individual 15-second job timeouts. Exact committed scripts verified. At observation source build was running; no extended runtime test or complex output verdict yet. No production promotion, no deployment.

## Hardened runtime qualification results (2026-12-09)

[Completed run 48231134876](https://github.com/legendteddy/little-machines/actions/runs/48231134876), job 148054950166. Repeat source build produced the identical engine.wasm SHA-256 9c11267d4f1e5a9089b31d0a7d937a4c1b2e42ac63874a4d4881983ad6aa4f7c. Node and strict-CSP browser line regressions passed. Invalid signature and oversized input rejected before engine start; 64-byte truncated valid-header DWG rejected with status 2048 (DWG_ERR_INVALIDDWG). Cancellation after start acknowledgement returned no bytes, then fresh worker recovered and independently passed line check (332448 bytes, zero audit errors/fixes). All eight runtime cases had zero observed network requests. All three complex companion DWGs returned status 4 (DWG_ERR_UNHANDLEDCLASS, per pinned include/dwg.h) and no output. The hardened bridge's fail-closed treatment of nonzero status is intentional; never ignore unsupported classes to claim conversion success. Runtime workflow passed its diagnostic tests, not complex conversion fidelity. Malformed coverage is narrow; full fuzz, memory, broader browser, security and licence gates remain.

## Independent DXF-to-SVG operation prototype (2026-12-09)

[Lab source 10236eb](https://github.com/legendteddy/little-machines/tree/10236eb45587e67dd9f19bce04cecf422487d5e0/experiments/dxf-svg). Progress in parallel with unresolved DWG class/geometry defects, using a separate narrow ASCII DXF centreline exporter without native dependencies. Candidate operation handles LINE, CIRCLE, ARC, straight LWPOLYLINE in planar model space, explicit mm/inch units; rejects tested unsupported geometry rather than silently omitting it. Output SVG uses numeric primitives, Y inversion, correct physical scaling and 1 mm padding. Output report remains unverified and warns of styling, layer structure, metadata and editability loss; no production/CNC claim.

Local tests: Node 22.16.0, ezdxf 1.4.4, Python Playwright 1.57.0, Chromium 144.0.7559.96. Independent ezdxf-generated R2013 fixtures (two unit cases) and Chromium geometry API checks passed; rectangle perimeter 2000 drawing units, line 564, circle centre/radius (32,-37)/2.5 in SVG, 290-degree arc crossing zero checked using five sampled points and browser arc length (253.0826721 drawing units versus analytic ~253.073; tolerance 0.15 for browser approximation, not manufacturing tolerance). Physical viewport dimensions 602 x 402 mm and 15242 x 10162 mm including padding. Ten rejection cases passed: unsupported text, bulged polyline, nonzero Z, hidden entity, paper-space entity, off layer, unitless drawing, truncated input, binary and oversized input. Node converter execution and browser SVG geometry validated; browser-side converter execution not yet tested. The committed JS and Python test Git blob SHA values match the locally tested files (2fb4ffb33cfc8d568120e3cc94bb29c7ed59712f and ed597671296d14c13e88c3c26aed60a4dd5d0ecc). No fixture files or binaries published.

This is a lab subset, not a complete DXF parser; broader layer/visibility semantics, ignored metadata, unsupported entities, full version coverage, worker integration, malformed grammar, bulges, blocks and splines require further qualification. Continue independently useful operations while preserving unresolved DWG release blockers. No production capabilities promoted or deployment.
