# Milestones and gates

M0 feasibility remains active. The two restricted DXF/SVG Lab routes support single-file and batch conversion and have browser and fixture evidence. The strict native bridge can convert the simple forward fixture. One browser-generated R2000 DWG passed independent libdxfrw readback, and three complex forward fixtures still fail with DWG_ERR_UNHANDLEDCLASS. Wider fidelity, CAD application imports, parser security and licensing remain open. See the [implementation handover](IMPLEMENTATION-HANDOVER.md) for current evidence and [feasibility notes](FEASIBILITY.md) for the experiment history.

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
