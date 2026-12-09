# Milestones and gates

Current state: M0 feasibility in progress. Synthetic DXF baseline and bounded Node.js and Chromium WASM DWG-to-DXF probes passed; see FEASIBILITY.md for evidence. Three multi-entity Node conversion probes produced readable DXFs but all require fidelity review. Follow-up diagnosis identified fit-point spline reconstruction differences and unsafe blanket repair; experimental fail-closed gate passed all six expected rejection checks. Source-path comparison is not independent DWG verification. Narrow C bridge compiled successfully and passed strict-CSP Chromium and Node simple-line conversion checks with independent DXF validation. Dynamic JavaScript evaluation no longer required for that tested path. Reverse DWG export, broad fidelity, resource limits, licensing and full security gates remain pending. Independent native libdxfrw compiled but failed qualification on all four references, so it is not an automatic fallback. Source analysis confirms fit-point reconstruction in the LibreDWG DXF writer. Hardened runtime diagnostics passed malformed-input rejection, cancellation and recovery; all three complex DWGs correctly blocked with UNHANDLEDCLASS. Separate lab DXF-to-SVG planar subset passed two local synthetic unit/geometry cases and ten rejection cases. Extended signed-bulge polylines passed six independent geometry cases and actual strict-CSP offline Chromium worker tests, including closing arc and malformed/degenerate rejection. Separate SVG-to-DXF centreline subset passed 29 local/CI cases in Node and actual offline Chromium worker, plus two limited DXF/SVG/DXF geometry round trips. Both directions remain lab-only; broader fidelity, CAD application compatibility, resource controls and browser coverage remain unqualified. Functional laboratory DXF/SVG interface now passed real browser file/download, optional processing-record, rejection and immediate cancellation/recovery integration checks. R2000-only reverse DWG bridge and same-engine diagnostic probe implemented; build/validation in progress. No production application release, deployment or package publication completed.

| Milestone | Deliverable | Gate |
| --- | --- | --- |
| M0 | Feasibility research and bounded experiments | Engine/version/licence evidence, browser and Node execution viability, threat model, fixture rights |
| M1 | CAD vertical slice | DWG → DXF and DXF → SVG tested independently; SVG → DXF supported subset; DXF → DWG separate experimental investigation |
| M2 | First public converter | Working Quick Convert, honest capability selection, preview, validation, queue/cancel/download and security checks |
| M3 | Agent and professional interfaces | Verified local MCP/CLI/SDK, discoverable skills, accessible browser tools; WebMCP trial only if suitable |
| M4 | Ecosystem directory and second app | Proven second application and shared modules justified by actual reuse; no forced nesting migration |
| M5 | Targeted OCR and broader formats | Independently assessed OCR and extraction; format-by-format quality |
| M6 | Workflows and extensions | Tested operations, workflow import/export, permissions, bounded execution, reviewed plugins |
| Ongoing, authorised only | Maintenance, translations, benchmarks | Evidence-led changes, CI checks, no uncontrolled automation |

M2 includes basic agent-friendly UI and machine-readable discovery. Do not publish skills/tools for nonexistent operations. The order after M1 is adjustable by demonstrated need.

## M0 / M1 immediate tasks

1. Inspect pinned candidate source and packages. Confirm licence including transitive dependencies and corresponding-source obligations; document package size, runtime and build steps.
2. Use authorised synthetic/reference fixtures: units mm/inches, layers, lines, arcs, circles, bulged polylines, blocks/transforms, splines, text, hidden geometry, model/paper space and representative malformed cases. Record fixture provenance/redistribution permission. Keep private production drawings outside public repo.
3. Run disposable WASM browser and Node experiments for each conversion direction. Detect unsupported entities and versions; avoid trusting self-round-trip alone. Compare with independent ezdxf or other independent reader and independent CAD application for DWG output.
4. Establish domain-appropriate tolerances with owner before making CNC-grade fidelity claims. Compare physical scale, bounds, topology, layers, geometry/curves, units and machining-relevant entities. Explicitly report semantic loss, not just entity counts.
5. Record actual measured time, peak memory where measurable, engine download size and failure behavior on representative devices. Browser memory metrics may be unavailable: label proxies/unknowns. Test cancellation and malformed inputs, CSP/network isolation, no file egress.
6. Choose engine and deployment target based on evidence; if DWG writing fails, retain as experimental or omit. If LibreDWG cannot be safely hardened, choose a different engine or defer DWG. No fallback to hosted conversion without owner approval.

## Maturity and promotion policy

- Lab: bounded technical exploration; no production reliability claims. Public exposure is optional and requires applicable safety, privacy, licence and deployment approval.
- Preview: working functionality tested within a documented scope; disclose material limitations and unverified behavior before execution.
- Stable: independently validated against documented, version-specific acceptance criteria and all applicable release gates. Not a guarantee for arbitrary inputs.
- Archived: no longer actively maintained; state support/security implications and disable unsafe capabilities.

Apply maturity separately to applications and operation/version/runtime combinations. A stable application may contain explicitly separated experimental operations. Capability discovery exposes actual availability and maturity; Smart Mode must never silently route through experimental operations. Promotion requires recorded test evidence and review; regressions may trigger demotion or withdrawal. Showcase stable applications by default; a future Lab section may expose approved experiments. No public deployment is authorised merely by this classification.

## Telemetry milestone

After the first verified operations exist, evaluate a free-tier privacy-preserving receiver and event schema. Prioritise local diagnostic records first. Require owner approval of the provider, published privacy notice, retention policy, costs/limits and security evidence before enabling telemetry. Verify no requests before consent, no disallowed fields, withdrawal, rejection of malformed events, failure isolation and no loss of functionality when disabled. No telemetry deployment or ongoing monitoring is authorised by this milestone.

## Release gates

- Reproducible builds, pinned dependencies, source/notices and licence review.
- Valid output and independent fidelity checks per advertised operation; explicit warnings and unverified status.
- Unit/integration/browser tests (Chrome/Edge/Firefox; document actual Safari coverage), regression fixtures, malformed-file tests, no unresolved critical vulnerabilities.
- No input overwrite, no file-content network transfer, bounded resource usage, functioning cancellation and errors.
- Agent operations tested with actual clients, schemas and authorised paths; manifest matches implementations.
- Accurate documentation, accessible UI, no placeholder functionality, no misleading claims.
- Applicable processing records report actual engine/settings, file identities, validation outcomes and limitations; test local-only export, schema conformance and reproducibility within documented deterministic scope.
- For operations offering proactive corrections, test confirmed versus suspected errors, permitted versus consequential changes, original-file preservation, approval boundaries and correction reports; verify results independently where feasible.
- Deployment and package publishing require approval; no indefinite recurring tasks.
