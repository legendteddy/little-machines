# Feasibility and risk register

Baseline 2026-12-09. Desk research and synthetic DXF fixture baseline; no conversion engines installed or tested. Candidate selections are provisional.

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

- [M0 CAD fixture baseline](../experiments/cad/README.md): ezdxf baseline and changed-geometry rejection passed; WASM candidate package retrieval blocked by DNS. No DWG conversion verified.
