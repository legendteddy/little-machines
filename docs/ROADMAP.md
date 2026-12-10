# Milestones and gates

M0 feasibility remains active and M1 is unqualified. The public development preview is available with laboratory capabilities. The active qualification work is tracked in the [live coordination register](https://github.com/legendteddy/little-machines/blob/coordination/chatgpt-review/docs/MULTI-AGENT-REGISTER.md) (separate branch; never merge it for context). Exact evidence lives in [task reports](IMPLEMENTATION-HANDOVER.md) and [FEASIBILITY.md](FEASIBILITY.md) records persistent risks.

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

## Current development priority

The isolated preview on the Hybrid CAD Lab checkpoint uses hosted builds and browser tests. The [deployment record](IMPLEMENTATION-HANDOVER.md#public-development-preview) records the published build and its test coverage. All revisions remain subject to the host security, corresponding-source, notice and independent qualification gates below. Retain existing AutoCAD evidence and defer additional proprietary tests and broad DWG repair pending separate approval. The production capability registry remains empty. Current implementation is led directly in ChatGPT using GitHub-hosted execution, without Codex or additional agents. Prioritise practical converter interactions, including a useful geometry viewer, then intelligent route guidance and bounded batch exports. Preserve the deployed revision until candidate tests and the existing deployment gate pass. The owner approved still PNG, JPEG and WebP as the next preview category; no additional format or stable promotion is authorised by this milestone.

## M0 / M1 qualification priorities

- Resolve planar P0 compatibility and silent-loss regressions, then run independent CAD application and geometry checks. Maintain explicit version/unit/entity scopes and loss warnings.
- Resolve native class/status/spline and resource/security blockers; compare only the screened candidate under authorised controlled conditions. Retain fail-closed status and independent DWG decoder/application gates. Do not promote unverified routes.
- Use authorised synthetic/reference fixtures with documented rights; verify independent geometry, topology, scale, units, layers, hidden content and relationships. Establish manufacturing tolerances with owner before CNC claims.
- Qualify pinned builds/licences, actual resource/CPU/memory limits, cancellation, malformed inputs, strict CSP/no-egress, browser/runtime coverage and integrated mandatory CI. Label unavailable metrics and evidence. Choose or defer engines on evidence, never silently substitute hosted conversion.
- Task order, exact baselines and exclusive ownership are maintained only in the register; do not reproduce assignment prompts here.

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

The cross-browser maturity milestone added no formats and qualified the existing raster/CAD development preview. See the [exact hosted and live evidence](IMPLEMENTATION-HANDOVER.md#cross-browser-maturity-current-verified-public-preview). Physical Apple Safari and mobile qualification remain open. If separately approved, evaluate UTF-8 CSV ↔ TSV as a smaller, independently verifiable conversion category before spreadsheets or PDF.

UTF-8 CSV and TSV are independently checked and live on the public development preview. String-only tabular JSON is also live as an owner-authorised public development preview. Text-only XLSX export is also live as a separately approved development preview. See the [release](IMPLEMENTATION-HANDOVER.md#structured-data-live-csv-and-tsv) and [JSON contract](IMPLEMENTATION-HANDOVER.md#tabular-json-verified-public-preview).

The [XLSX export preview](IMPLEMENTATION-HANDOVER.md#xlsx-export-verified-public-preview) passed the protected live checks. Bounded XLSX import is also live in the [verified public development preview](IMPLEMENTATION-HANDOVER.md#xlsx-import-verified-public-preview). Bounded PDF page extraction and merging are also live in the [verified public PDF preview](IMPLEMENTATION-HANDOVER.md#pdf-utilities-verified-public-preview). Stable promotion and new conversion categories still require separate approval.

The [consolidated usability and reliability candidate](IMPLEMENTATION-HANDOVER.md#consolidated-usability-and-reliability-qualified-unpublished) is qualified on an isolated branch and unpublished. Its five-browser evidence does not replace the owner approval and live verification gates.
