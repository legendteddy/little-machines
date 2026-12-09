# Project charter

Baseline: 2026-12-09. Status: owner-approved product baseline. Milestone status is maintained in ROADMAP.md.

Little Machines is a curated collection of specialised, niche, custom-built applications. Broad conversion coverage belongs to the converter; the ecosystem itself prioritises depth and real professional value. The first application is the universal file converter, beginning with CAD. Existing nesting software is a candidate for later integration, not a migration target today. CAD auditing, document extraction/OCR, spreadsheet auditing, financial reporting and other professional tools remain candidates.

## Non-negotiable product rules

- Browser-first public website with on-device processing, no required file uploads, accounts, personal tracking, ads, artificial quotas, subscriptions or dedicated processing server. Free access; optional donations, sponsorship and commercial support subject to hosting terms. No video conversion. Do not add costs without approval.
- Online website only: no offline/PWA or persistent workspace requirement. Ordinary browser caching is fine; no silent persistent document storage.
- Distinctive, functional, accessible design; no AI-slop naming, marketing, decorative template UI, fake metrics, placeholder controls or shallow features. Brand is provisional.
- Original files are immutable by default. Significant information loss is explained before conversion; invalid outputs are blocked. Never promise universal reversibility.
- Human and agent interfaces expose the same verified operations where runtime permits. Agent skills are instructions, not execution services. No public remote MCP under current static-only scope.
- Open source with actual dependency/asset/model licensing reviewed; preserve repository GPL-3.0 licence. Do not claim unrelated future apps must use this licence.

## Approved planning decisions

1. Universal converter within a curated multi-app ecosystem.
2. Maximise coverage, quality and functionality progressively, with quality gates.
3. Smart Mode by default: detect actual format, choose compatible settings, warn, validate, recover safely.
4. Adaptive hybrid: Quick Convert for ordinary use; task-specific professional workspace.
5. Intelligent queue: single/mixed files, folders, per-file targets, bounded concurrency, cancellation, retry, ZIP output.
6. Hybrid architecture: mature compatible open-source engines and custom adapters where needed.
7. Risk-based validation: verified, warning, failed, unverified; distinguish lossy/reconstructive/extractive/experimental operations.
8. Strategic coverage: demand, feasibility, reliability, professional value. No unsupported claims.
9. Online-only website; no PWA or persistent workspace.
10. Website, Agent Skills, local MCP, CLI, SDK, reviewed plugin system; machine-readable discovery. Evaluate WebMCP separately.

   Owner clarification (2026-12-09): do not pursue ChatGPT/Claude public plugin packaging, platform eligibility or directory submissions. The standalone website remains the core product. Existing platform-neutral local MCP, Agent Skills, CLI, SDK, discovery and reviewed extensibility plans remain in scope under their original gates; these do not require public AI-platform plugin listings. Revisit public plugin distribution only if the owner explicitly reopens it.
11. Free public/open-source model, optional donations, sponsorship and paid support, no ads or user-data monetisation.
12. Adaptive security: least privilege, parser isolation, network restrictions, resource budgets, reviewed dependencies.
13. Continuous QA: independent validators, golden fixtures, round trips where meaningful, differential tests, fuzzing, benchmarks, browser/runtime coverage and release gates.
14. Adaptive processing: deterministic routing first, bounded fallback, no silent quality reduction, explainable recovery and benchmark-based improvements.
15. Autonomous bounded development with owner approval for consequential changes and independent review.
16. Modular on-device AI, starting with OCR when justified; no mandatory cloud AI, large models loaded on demand.
17. Multi-step workflows, templates, conditional logic and agent execution after operations mature; import/export workflow definitions.
18. Adaptive CPU/GPU scheduling and graceful fallbacks; genuine resource/safety limits only.
19. Responsive, accessible, internationalisation-ready interface; English first, WCAG 2.2 AA target, useful SEO pages only for verified capabilities.
20. Bounded lifecycle management: dependency/security checks, regression testing, evidence-led updates, rollback. No indefinite scheduled work without approval.

21. Interconnected specialist applications: independent operation, context-aware recommendations, explicit on-device file transfer and composable workflows. See ARCHITECTURE.md for handoff boundaries.

22. Distinctive umbrella identity with purpose-built application interfaces: curated editorial homepage, domain-specific professional workspaces, consistent shared identity and no generic AI-generated aesthetic. Branding remains provisional.

23. Proactively discover underserved professional problems across industries, investigate existing alternatives, assess unmet needs, local-processing feasibility, verifiable value and sustainable maintenance, and propose specialist applications for owner approval. No application enters development merely because it was suggested. Discovery is bounded to authorised work, not a recurring monitoring task.

24. Risk-based release maturity at application and capability level: Lab, Preview, Stable and Archived. Public experimental access is optional, explicitly labelled and subject to security, privacy, licensing and deployment approval. Stable status requires documented independent validation. Experimental capabilities must not be silently selected by Smart Mode.

25. Professional traceability and reproducibility: optional human-readable and machine-readable processing records with file checksums, engine versions, resolved settings, route, validation evidence, warnings and identified changes. Reproduce operations where deterministic execution is supported; no guarantee of identical outputs otherwise. Reports remain local and are not persistently stored by default.

26. Adaptive proactive assistance: detect and diagnose domain-specific problems, recommend relevant improvements, automatically correct explicitly permitted low-risk errors in derived outputs, and verify and report corrections. Require approval for consequential or uncertain changes, preserve originals, prefer reliable algorithms, and avoid intrusive or repetitive suggestions.

27. Privacy-preserving automatic telemetry after explicit, revocable opt-in; strictly allowlisted technical events, sanitised voluntary diagnostics, no file contents, filenames, checksums, paths, personal tracking or persistent identifiers. No data monetisation. Declining or withdrawing consent must not reduce functionality. Optional telemetry receiver is the sole narrowly scoped exception to static-only service infrastructure; no remote file processing. Free tier preferred; provider activation and any expense require approval. Use aggregate evidence for failure analysis and prioritisation. Support voluntary community feedback and reviewed contributions without automatically expanding scope.

## Application admission test

Real problem and identifiable users; meaningful advantage; domain-informed UX; local feasibility; licence/security review; demonstrable quality; maintainability; interoperable interfaces. Do not build a new app solely because technology exists.

## First converter scope

Prioritise DWG → DXF, DXF inspection, DXF → SVG, SVG → DXF. Investigate DXF → DWG separately; ship only when verified. Initial proof is not a full CAD editor. Later formats include raster images, structured data, spreadsheets, documents/PDF, archives, 3D/engineering, audio, GIS, fonts and other justified categories. Each direction and feature has separate evidence and runtime support. Reverse conversion cannot reconstruct lost information.

## Release policy

Experimental features must be labelled and excluded from production capability discovery unless explicitly marked experimental. Reports describe checks actually run, not absolute correctness. CNC outputs require manufacturing-context review before cutting; no production guarantee. See ROADMAP.md for gates.

## Product development focus (2026-12-09)

The static website and converter experience is available as a [public development preview](https://little-machines-651.pages.dev/) built and tested on GitHub-hosted runners. The [deployment record](IMPLEMENTATION-HANDOVER.md#public-development-preview) contains the exact build and test evidence. Each deployment remains subject to the security, hosting and licence/redistribution gates. Preserve qualified evidence and engine pins. Additional applications, production registration, further proprietary application execution and broad DWG repair require separate approval.
