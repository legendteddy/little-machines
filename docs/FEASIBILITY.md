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
