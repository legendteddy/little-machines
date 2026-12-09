# Feasibility and risk register

This file tracks persistent technical risks and candidate constraints, not a chronological experiment log. Current work, exact commits and unresolved CAD gates: [coordination register](https://github.com/legendteddy/little-machines/blob/coordination/chatgpt-review/docs/MULTI-AGENT-REGISTER.md). Product requirements and release criteria remain in PROJECT.md, ARCHITECTURE.md and ROADMAP.md.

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

## CAD-specific open gates

- Native DWG: simple forward and one narrow reverse fixture have historical independent evidence; broad conversion, unsupported classes, spline fidelity, parser security and actual resource containment remain blocked. Current baseline pin `014fa3d19e0f0728400d27820d2322d057322050`; GNU LibreDWG 0.15 beta `a8f182c481137408f413fed77194ef3e1d40c193` is cleared only for isolated comparison, not adoption. See the register for any later verified decision.
- Planar DXF/SVG: the baseline has scoped browser and analytic evidence, but the integrated QA reproduced invalid AutoCAD R2000 import and silent omission of nonactive paper-space geometry. Both are P0 release blockers until corrected and independently retested.
- Independent validation: ordered DXF comparator and versioned evidence gate cover a limited profile, not full CAD semantics. Native dual-oracle qualification, actual CAD application compatibility, fixture rights, exact dependency provenance, corresponding source, final CI and browser/device coverage remain required.
- No manufacturing tolerance, production capability, telemetry activation or public distribution is established by these experiments.

## Candidate constraints

- GNU LibreDWG and mlightcad/libredwg-web: browser/Node WASM, pinned source, independently tested fidelity, licence and security. No unconditional engine selection.
- DXF: independently validated parser/writer (ezdxf for development validation); SVG: explicit subset and physical scale, sanitised preview.
- Future research candidates only: SheetJS CE, PDF.js/pdf-lib, Tesseract.js/PaddleOCR browser SDK, ONNX Runtime Web. No dependency installation or implementation outside authorised CAD scope.
- Recheck actual licences, dependencies, maintenance, size, quality and hosting terms before adoption. No hosted conversion fallback or public AI-platform plugin distribution under current scope.

## Evidence references

- [Original feasibility history and reference sources](https://github.com/legendteddy/little-machines/blob/bb955d3dca65de80568960f47098bbc25f456aa7/docs/FEASIBILITY.md): all historical experiments, commands, negative results, source links, hashes and CI evidence are preserved at the exact original commit.
- [CAD foundation handover](https://github.com/legendteddy/little-machines/blob/bb955d3dca65de80568960f47098bbc25f456aa7/docs/IMPLEMENTATION-HANDOVER.md) and [independent review](https://github.com/legendteddy/little-machines/blob/682c6a1f57f26bef7394ce273749399167b6b4df/docs/CAD-FOUNDATION-REVIEW.md): historical evidence, not current state.
- [Evidence index](IMPLEMENTATION-HANDOVER.md): retrieve the relevant agent report, not the entire history.
