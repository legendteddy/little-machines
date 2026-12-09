# Architecture

## Boundaries

Separate application UI from processing operations. Keep the public site static. Use browser File/Blob/ArrayBuffer inputs and user-initiated downloads. A local Node runtime can adapt filesystem operations; it is not a persistent hosted service. Reuse algorithms, data structures, schemas and tests across runtimes where feasible, not necessarily identical engine binaries.

Candidate stack (not locked): TypeScript, Vite, React subject to UX prototype, pnpm workspaces when multiple packages justify them, WASM for native engines, Web Workers for responsiveness, optional WebGPU, Vitest, Playwright, Node and official MCP SDK. Evaluate minimal alternatives first.

Start with one working vertical slice. Possible eventual layout: apps/web, apps/converter, packages/contracts, packages/engines, packages/runtime-browser, packages/runtime-node, packages/mcp, packages/cli, skills, tests, docs. Do not create empty packages. Existing nesting repo remains independent until an approved integration.

## Inter-application handoff

Each application works independently. Offer relevant next operations only when the installed destination declares a compatible verified capability. A user or authorised agent explicitly selects the destination and inputs; preserve source bytes, units, validation status, provenance and applicable warnings. Use ephemeral in-memory session transfers within a compatible same-origin application shell; do not encode file contents in URLs or silently persist them. Cross-tab or cross-origin transfer requires a separately evaluated, permission-aware mechanism; otherwise provide explicit download/import. Release temporary references when no longer needed. No mandatory accounts, server relay, or persistent workspace. Workflows compose verified operations through versioned contracts, not UI automation when a structured interface is available. Implement handoff when a second real application justifies it; do not create empty infrastructure.

## Agent-native contract

Each verified operation defines stable ID, schema/version, accepted formats/versions, runtime support, input/output schema, limitations, loss classification, validation checks, resource limits, cancellation behavior, errors and permission needs. Capability discovery is generated from actual tested registrations as soon as code exists; current capabilities.json deliberately lists no callable tools.

Execution preference:
1. Installed local MCP (stdio) for structured operations with explicit authorised input/output paths.
2. CLI/SDK where the client supports them.
3. Website interaction where the agent can access browser and authorised files.
4. Optional WebMCP for supported browser agents, after feature detection and testing.

A skill (SKILL.md) explains discovery, runtime choice, prerequisites and safe validation. It cannot grant file access, execute remote services, or install code by itself. Publish skill packages only alongside usable operations. Provide public agent docs, capabilities manifest, schemas and optional llms.txt, linked with correct deployment base paths. Use versioned schemas; do not expose dormant tools. No public HTTP MCP endpoint on static hosting. WebMCP is an emerging optional browser interface, not a substitute for portable local MCP.

Browser agents must use user-authorised file handles or explicit uploads into the local browser UI; no bypass of browser security or silent access to local disks. A remote agent's cloud browser is not the same privacy boundary as a user's personal browser. Explain that distinction; never silently transmit files to a cloud agent or network service.

Local MCP must default to least privilege: allowlisted roots, canonical path/symlink checks, file size and time limits, no implicit network, no shell execution from untrusted input, explicit output destinations, collision-safe naming, structured errors. Write outputs atomically, never overwrite source. Test with MCP client and actual schemas. Skills and plugins cannot override policy.

## Security and processing

Workers isolate responsiveness, not full security. Use hardened parser/WASM boundaries, restrictive CSP, sanitised inert previews (SVG/HTML/office content), no macros/scripts/external references, bounded CPU/memory/time/recursion/expansion, worker termination and no file-content egress. Test malformed fixtures and decompression bombs. Do not load arbitrary third-party code from users. Pin engines and models; self-host assets or document necessary asset-only requests. Prefer same-origin assets and network-denied processing contexts where possible. Avoid hidden analytics. Publish corresponding source, build scripts and notices for distributed GPL-covered binaries.

Smart routing starts deterministic. Registry declares input/output pairs and runtime-specific capabilities; select paths based on fidelity, not shortest path alone. Warn before significant loss, do not silently fall back to worse quality, cap attempts. Verify output with independent parser or invariant tests; classify unverified outcomes honestly. Keep input bytes and output separate. Queue supports cancellation and bounded concurrency; progress must be based on measured work or marked indeterminate.

## Proactive assistance and correction boundaries

Use operation-specific rules and evidence to distinguish confirmed errors from suspected issues and intentional design choices. Recommendations must explain their basis, uncertainty, affected data and proposed action. Do not present heuristic findings as proven errors. Automatically correct only low-risk issues within the user's authorised operation and documented correction policy; preserve source bytes, provide reversible derived output where feasible, and record changes and independent checks. Require explicit approval for consequential geometry, financial data, document content or other semantic changes, uncertain repairs and out-of-scope operations. Do not silently relax tolerances or hide failed verification. Prefer deterministic domain algorithms; use local AI only where evaluated benefit justifies it. Keep assistance contextual, dismissible and non-intrusive. Apply to verified capabilities progressively, not as a standalone speculative intelligence framework.

## Processing records and reproducibility

Provide versioned, optional processing records for applicable operations through human-readable and structured JSON exports. Capture operation ID and schema version, engine/model/build versions, resolved settings and route, input/output identities (SHA-256 where feasible), applicable units, timings, validation methods and actual outcomes, material changes, warnings, failure or recovery details, and known limits. Use explicit unknown/not-run fields; hashes establish identity, not correctness. Record deterministic parameters/seeds where relevant and distinguish reproducible settings from guaranteed byte-identical output. Do not include document contents, absolute paths, secrets or personal metadata unnecessarily; allow filenames and sensitive metadata to be omitted/redacted in shareable reports. Generate records on-device or in the authorised local runtime; do not upload, log remotely or persist user files/reports by default. Reports are untrusted data when imported. Apply bounded hashing/streaming where feasible, particularly for large inputs. Introduce this contract with the first verified operation, expanding formats as justified rather than creating a separate reporting framework.

## Optional telemetry and community feedback

Default off. Obtain explicit informed opt-in before sending technical events; allow revocation at any time and stop collection/transmission, discard unsent events on withdrawal. Consent is local and does not require an account. Do not infer consent from a file import, agent invocation or ordinary use. The approved telemetry exception permits an isolated diagnostic receiver, not remote file processing. Local processing engines remain network-restricted; a separate consent-gated adapter accepts only structured allowlisted fields. Validate schemas on both client and receiver, reject unknown fields and arbitrary text. Allowed candidates: app/engine version, normalised input/output format, outcome, coarse duration/size buckets, enumerated error and validation categories, coarse browser/runtime family, hardware acceleration availability, operation ID. No document contents, names, paths, hashes, raw error messages, stack traces, URLs with user data, persistent identifiers or fingerprinting. Suppress identifying combinations and rare aggregate groups where feasible. The receiver necessarily sees network metadata such as IP addresses; minimise or disable logging and retention, prohibit profiling, and disclose residual provider handling before activation. Do not claim absolute anonymity. Define documented retention, aggregate reporting, access controls, abuse/rate limits, free-tier caps, failure isolation and a kill switch. Do not transmit before provider, privacy and security review. No costs or provider activation without approval. Technical events must not block operations or create a required network dependency; local MCP/CLI telemetry remains off unless separately consented and explicitly supported.

Use voluntary, user-reviewed sanitised diagnostics for GitHub issues and other feedback; no automatic publication or submission of files. Community contributions follow existing admission, security, licence and release gates. Aggregate findings inform bounded maintenance; no recurring monitoring or scheduled jobs are authorised by this decision.

## Hosting

GitHub for source and CI. Evaluate GitHub Pages and Cloudflare Pages static hosting. GitHub Pages has usage/commercial restrictions; Cloudflare offers custom headers but limits individual assets to 25 MiB. Check current terms, size/bandwidth, base paths, CSP and cross-origin isolation before selecting. No serverless conversion functions under present scope. An optional consent-gated telemetry-only receiver may be evaluated under decision 27; it is not a processing backend. WASM threads/SIMD/WebGPU optional, feature-detected; CPU fallback where feasible.

## Design

Use a curated, understated editorial homepage for the umbrella brand. Design each application around its domain: efficient file conversion, precise CAD inspection, spatial nesting, document-centric OCR review, and structured financial analysis where those applications are approved. Share typography, iconography, navigation, accessibility and interaction conventions without requiring identical layouts. Validate visual decisions against real working workflows; avoid generic SaaS templates, gratuitous ornament, fake previews and controls. Application examples are design directions, not commitments to implement additional apps.

Task-specific UI, understated identity, consistent type/spacing/colour, functional controls, real previews, keyboard and screen-reader support, responsive layouts and localisation-ready text. Brand configuration separate from logic. No artificial dashboards, fake progress or generic AI graphics. Shared design primitives only after genuine reuse.

## Isolated product preview

The first static build uses native HTML/CSS/ES modules and the existing converter contracts; no framework or new app package is justified yet. The directory links only to the functioning CAD converter. The converter imports its selected engine on demand: an asset-only worker receives a route enum and fetches the raw, size-bounded same-origin WASM, then transfers the bytes for SHA-256/pin verification and instantiation in the network-denied processing worker before document dispatch. Document and processing-worker CSP retain connect-src none; only the asset worker response permits same-origin asset retrieval. Worker CSP headers are a required static-host contract, not a deployment decision. No Base64 asset transport or generated public artifacts. Build/test on hosted GitHub runners with locked dependencies, synthetic inputs, no proprietary CAD application execution. Branding tokens provisional.

The [public development preview](https://little-machines-651.pages.dev/) is hosted on Cloudflare Pages Free in project `little-machines`. Direct Upload publishes the GitHub-hosted, tested static build. The host must enforce the exact document, processing-worker and asset-loader policies in `_headers`. HTML meta CSP alone does not enforce ordinary worker response policies. See the [deployment record](IMPLEMENTATION-HANDOVER.md#public-development-preview) for the public source revision and verification.

The GitHub environment `cloudflare-preview` allows only the `agents/product-preview` branch. It stores `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` as environment secrets. Use an expiring token with Pages Edit scope on the selected account. For each reviewed candidate, push an immediate child commit whose only change is `experiments/product-preview/deploy-request.json`, setting `reviewed_candidate` to the full parent SHA. The deployment workflow checks both conditions, builds remotely, checks the licence inventory and corresponding source, runs the browser tests, uploads the verified static output, and inspects the live HTTPS response headers, MIME types, asset hashes and conversion behavior. Retain synthetic screenshot artifacts only. The public preview has no server processing, paid resources or production qualification.

The interface uses compact file intake, content-aware route options, prominent download actions, keyboard-operable native controls and real geometry previews.
