# ChatGPT review and coordination context

Snapshot: 2026-12-09. This is a reviewer checkpoint, not a replacement for the product charter, architecture, roadmap, implementation handover, or test logs. Refresh repository state and evidence before each review. Do not merge this coordination branch into implementation work merely to share context.

## Responsibilities and boundaries

Owner: product direction and consequential approvals. ChatGPT remains the primary development and execution partner, accountable for architecture, planning, implementation, testing, documentation, quality gates, independent review and coordination. Codex is an optional, assignment-scoped implementation agent, not a permanent role or dependency. For the current owner-authorised CAD assignment only, Codex implements, debugs, tests and reports back while ChatGPT prioritises, coordinates and reviews; ChatGPT may resume direct implementation when appropriate. The owner explicitly clarified that the assignment is temporary. This supersedes permanent-role wording in the earlier handover; align subsequent instructions and AGENTS.md with this clarification. Choose the appropriate execution agent for future work, avoid overlapping implementation files while Codex works, and do not assume standing delegation. No claim of direct agent communication or unattended monitoring; owner relays handovers. Do not require owner approval for routine reversible work. No unauthorised deployment, publication, expense, recurring automation or use of private files.

## Source hierarchy and retrieval

1. Latest explicit owner decisions, then approved PROJECT.md and ARCHITECTURE.md (all 27 product decisions retained).
2. Current AGENTS.md, interpreted consistently with any newer owner instruction.
3. Latest ROADMAP.md for milestone state; FEASIBILITY.md and original CI logs for evidence.
4. Actual code, immutable commits, fixtures and independent test outcomes.
5. Assigned implementation agent's docs/IMPLEMENTATION-HANDOVER.md and report as claims to verify, not proof by themselves (Codex for the current assignment).
6. capabilities.json must advertise only qualified released operations.

Do not reload every historical conversation or reproduce historical planning text. Resolve the specific question against the relevant current sources. Keep previous failed experiments retrievable by evidence links. If sources disagree, record the discrepancy rather than silently choosing an outdated snapshot.

## Handover baseline

Repository: https://github.com/legendteddy/little-machines
Main at observation: acc0b0074358e6b5de0b45163103bf4fd1471482
Experimental branch: lab/m0-wasm-probe, e6723d3fee7db59cee467a3646c853d0ca95ece0.
M0 feasibility remains in progress; no production deployment. The current production registry is empty.

| Area | Verified evidence | Remaining qualification |
| --- | --- | --- |
| DWG to DXF | Narrow strict-CSP WASM line conversion in Node and Chromium, offline after initialization; cancellation/recovery and selected invalid inputs | Complex references blocked with UNHANDLEDCLASS; spline and object integrity, source provenance, resource/security/licence qualification |
| DXF to SVG | Planar line/circle/arc/polyline subset, signed bulges and actual offline Chromium worker tests | Broader entity grammar, blocks/splines, semantics, precision, resource and runtime coverage |
| SVG to DXF | 29 cases each in Node and Chromium; two limited mm/in DXF-SVG-DXF round trips | Restricted centreline grammar; no arbitrary SVG, original origin/layer recovery or general CAD compatibility |
| Converter interface | Actual file selection/download, SVG preview implementation, hash record verification, rejection/stale-result removal, immediate cancellation/recovery | Full operation contracts, per-file independent validation, accessibility, batch/queue, Smart Mode and additional browsers |
| DXF to DWG | Newly completed experimental R2000 export and same-engine round trip, see below | Independent DWG-reader validation, actual browser reverse path, broad format/geometry coverage |

Evidence index:
- Strict-CSP forward: https://github.com/legendteddy/little-machines/actions/runs/48230341038
- Hardened runtime: https://github.com/legendteddy/little-machines/actions/runs/48231134876
- Rejected independent decoder: https://github.com/legendteddy/little-machines/actions/runs/48230661333
- Bulges: https://github.com/legendteddy/little-machines/actions/runs/48232573629
- SVG reverse: https://github.com/legendteddy/little-machines/actions/runs/48234557832
- UI: https://github.com/legendteddy/little-machines/actions/runs/48235839167

## New evidence for current implementation assignment

Run https://github.com/legendteddy/little-machines/actions/runs/48235973003, job 148071040648, completed successfully. Actual logs inspected: combined engine compiled, WASM 11355247 bytes, SHA-256 50af2d7544a20742fa889709231599a8e7864ccaaf4927e4df86887b7a513040. Forward simple-line strict-CSP browser regression passed; complex 2000/2013/2018 inputs still rejected with status 4. R2000 synthetic four-entity DXF encoded with status 0 to 5407-byte AC1015 DWG, same-engine decode returned status 0, and independent ezdxf validation of recovered DXF passed (mm, four entities, zero audit errors/fixes). This is not independent DWG fidelity or a browser reverse conversion claim. Main feasibility record predates this result; implementation agent should reconcile it. Do not promote any capability.

## Review priorities

P0 release blockers: unsupported classes/semantic loss, spline reconstruction (one reference curve's corresponding-parameter discrepancy ~0.539 mm), unsafe blanket structural repair, untrusted input boundaries, licence and vulnerability review. Never ignore an error or remove geometry to pass an audit. Independent source truth and manufacturing tolerances are not established.

P1 useful parallel work: maintain the working DXF/SVG vertical slice, assess explicit operation contracts and limits, verify independent DXF/DWG application compatibility, resource/cancellation behavior and processing records. Prioritise evidence-led scope over maximal speculative features.

P2 application readiness: usable Smart Mode, honest capability routing, accessible purpose-built UI, queue/retry/download, privacy boundaries, reproducible builds, browser matrix and all approved release gates. No public deployment without approval.

## Review cycle

1. Receive the assigned agent's handover, where applicable; resolve reported branch and exact head, compare with this baseline or latest accepted checkpoint.
2. Inspect diff, affected contracts and docs. Map claims to code and actual completed CI jobs/logs. Check negative tests, not just successful outputs or job conclusions.
3. Reproduce targeted high-risk findings or request independent evidence where needed. Do not duplicate an assigned agent's entire implementation workload.
4. Classify findings: P0 blocker, P1 material defect, P2 improvement. Record evidence, affected paths, acceptance test and responsible agent.
5. Return one consolidated review verdict (accepted, accepted with conditions, changes required, blocked) and one copy-ready next assignment. Only escalate consequential decisions to owner.
6. Refresh reviewer checkpoint with reviewed commit, verified claims, unresolved issues and next priorities. Distinguish self-review, independent review and external validation.

## Context hygiene

Keep permanent policy in approved source documents; transient delegated implementation status in the assigned agent's handover; independent findings in review records. Never treat this dated snapshot as live status. Do not duplicate private or irrelevant personal context. No scheduled work. Retain unresolved findings until evidence closes them. Review-only branch changes must not trigger implementation workflows.

## Plugin distribution priority (2026-12-09)

Owner expressed strong strategic preference for qualification as ChatGPT and Claude plugins. Treat cross-platform plugin readiness as a first-class architectural review priority under existing decisions 10 and 19 and the M3 agent interfaces milestone, not as permission to deploy, submit, add a remote service, incur costs or extend the active implementation assignment. Retain standalone static website and shared deterministic local operation core. Avoid platform-specific processing forks. Review operation contracts, structured errors, permissions, runtime boundaries, package provenance, safe file handling, output validation and discoverability early; prioritise a small reliable demonstrable operation over publishing a broad unverified toolkit. Recommend explicit packaging and platform compatibility work in a subsequent consolidated assignment when justified by verified operations.

Current submission constraints checked against official documentation on 2026-12-09: Claude Desktop local MCP extensions support MCPB installation and a directory submission route (https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop). OpenAI's public local-MCP submission is limited to approved partners and desktop-only execution (https://developers.openai.com/plugins/deploy/desktop-only). Skills-only and public HTTPS remote MCP submissions are distinct paths; Claude approval does not transfer to OpenAI (https://developers.openai.com/plugins/guides/submit-claude-plugin). Skills alone do not guarantee execution of local processing operations. Public submission needs applicable identity verification, permissions, platform review and approval. No eligibility or listing is established. Do not add a remote endpoint or cloud conversion to circumvent these restrictions. Any deviation from static-only and local-processing policy requires a separate owner decision. Recheck requirements before packaging/submission.
