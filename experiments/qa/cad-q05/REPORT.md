# CAD-Q05 — independent compatibility and QA

Date: 2026-12-09. Agent LM-A05. Baseline 6978ea5cc2d6e3b118f7888efdf76c45e28530ec. Branch agents/cad-q05-compatibility-qa. Ready for review with open failures and blocked native qualification; M0/Lab only. No changes outside this directory.

## Decision and findings

**FAILED, confirmed CAD-05/08 compatibility:** exact 556-byte output of baseline SVG→DXF operation (SHA-256 faa6858426a4a1fa85c2869e28a7f533c5c374238b155efb829d55d79211ef73) passed ezdxf 1.4.5 audit and analytic geometry, but AutoCAD 2027 Core Console discarded the drawing with exit 53. Actual log: "Error in APPID Table", "DXF read error on line 56", "Invalid or incomplete DXF input -- drawing discarded." Log SHA-256 bbe1e18abc309a80767bef14790856319b28c33a2d86cfd19c7d2521f75edc34. Line 56 is ENDSEC, after the sole LAYER table. Writer experiments/svg-dxf/svg-dxf.mjs:93 emits only LAYER in TABLES. Missing/incomplete symbol tables are a likely cause, not a verified complete repair diagnosis. Do not claim AutoCAD compatibility from ezdxf. Request coordinator assign writer fix and rerun exact application import; not within Q05 ownership.

**FAILED, confirmed CAD-05 scope enforcement:** nonactive named paper layout QA_SHEET contains a LINE and CIRCLE; model space contains one LINE with XRECORD. Baseline DXF→SVG accepted the source, returned only the model LINE, and labelled validation unverified. Source SHA-256 0f7552fc8d9b19b939c4f547f0cbfc977fd88bc2216cfa085cb3737f98fa262f; returned 174-byte SVG SHA-256 4ee0068dfe543e8b876a547c545411858a7735e850101abb7f558ee278054e06. Baseline dxf-svg.mjs:63 reads ENTITIES only and line 71 tests space within those records; nonactive paper-space geometry can reside in BLOCKS. This violates declared paper-space rejection, not merely an intended loss warning. Request coordinator assign shared parser or preflight fix; preserve this negative regression and also test active/inactive paper, layouts and block definitions. No threshold relaxation.

**IMPLEMENTED AND VERIFIED, fixture QA:** four original synthetic R2000 mm profiles, exact field comparison (no manufacturing tolerances), independent ezdxf read/audit, explicit spaces/blocks, layer fields, entity owners, nested attached attributes, extension dictionary and XRECORD owner/payload, signed bulges/widths, nondefault extrusion/elevation/thickness. Four positive serialized fixture checks, analytic bulges and OCS point, 17 semantic negative mutations (8 geometry, 2 OCS, 4 block, 3 paper/object), nine decoder-failure cases and three mandatory/CAD-failure cases in 10 unittest methods. All methods passed. Simulated subprocess outcomes are explicitly mocks, not decoder evidence. Initial harness ATTRIB owner mismatch was corrected by serializing the generated expected document before inspecting ownership (writer assigns owner to INSERT during serialization). No change to shared comparator.

**IMPLEMENTED AND VERIFIED, independent CAD application on DXF controls:** separate local AutoCAD Core Console opened each exact original synthetic DXF, exported R2000 ASCII DXF at 16 decimal digits, exit 0; all four outputs pass fixture-specific semantic comparison with zero ezdxf audit errors/fixes. No interactive CAD session modified. This tests actual CAD engine import and validation of the fixture oracle, not native DXF→DWG. It does not establish whole-document fidelity: AutoCAD adds default object metadata; checks cover the explicit synthetic entity graph, layout membership, layer fields and extension object, not default/system dictionaries, plot settings, arbitrary objects, all attributes or semantic equivalence of arbitrary transformations.

**IMPLEMENTED BUT NOT FULLY VERIFIED, native gate:** reverse_qa.py invokes actual caller-supplied pinned libdxfrw dwg2dxf executable with timeout, exact SHA identity and asserted source pin d68fb1ed937ad2a74a54f6208277ec10a1b031b0. Requires valid bounded AC1015 file, successful oracle exit and nonempty readback, unchanged source/output hashes and explicit fixture check. cad_import.py mandatory additionally runs independent CAD application import on same DWG and requires checked R2000 DXF readback. Missing files, wrong pins/hash, failed/missing oracle results, timeout, wrong geometry and CAD failure are negative tests. CLI nonzero on failure; no workflow masking. A caller-supplied pin/hash does not prove executable provenance, which must be independently reviewed. Neither gate promotes release; no same-engine result is counted as independent. Actual libdxfrw and combined positive DWG gate not run, no native build or generated native output in isolated worktree. Previous native run 48238174753 artifacts API returned total_count=0. Do not borrow Q02's mutable builds or start heavy parallel build. Native exact output for all four profiles is blocked pending integration and approved isolated build/decoder artifacts. No new native qualification.

## Evidence and hashes

Tool versions: Windows Git 2.56.1.windows.1; Python 3.12.10, ezdxf 1.4.5 (installed, differs from CI 1.4.4; rerun pinned at integration), Node 26.13.1, Playwright 1.65.2 (installed, not baseline pin 1.57.0); AutoCAD 2027 installed version 26.0.60.0, Core Console X.118.0.0, executable SHA-256 44d10af0c32fb54c52b3a34751a8e9b7c860448d02089a0f09af68649f72b3e2. No dependency installs/updates or new costs.

Synthetic controls, source SHA-256 / AutoCAD export SHA-256 / console log SHA-256:
- geometry: bf9f22dde2fcebe339e10e3c4acccd10adecdf6bedbc42146cd36c5cceff05b1 / bedd9d06a80af5b3ba7ab5e5b983e9305af21bd111e65c68c8677380bd5bc8fe / 3cbba7e2da0aa4e770edb8300fd4e9184b47bfe044327327024a1529306d7db9
- ocs: 919d0b2146cd5ff5563f675a6967afe022f6c23029c4fc279a438b69d36cfbc2 / 3db14f07577ad557de9fd2bfc0879ab4d85fcdf733dce14e83caa0b61db775c1 / 0d5673c06f323aa45ca842fdbd147d668904467051eecffdefd5d621372276ad
- blocks: a8af0d183e2890be0504f4f5d5fa23e469fb9b10f7c522479756df4d0c2da8f9 / e0d8bd236061a0f52cebf94a3001077750a6eb2c48bc5b80b1256848be7908f5 / 80ddd233e67d7873b24509751e28ab102b084ff6912042caf7b5d3a7217a323e
- paper_objects: a0e44071f0bd636b2795e92593ed6667c37c2bd410cc01225fa7063118ab799d / 147e08539e0d25d7d73ae63aee24dece7f443c99ec2d8a6c3fe6cf1db06f30fd / ef7fa5895ad76c42e2c811e8278676bf92ba4b99f97f4f7e7b8f9aa4c37e1124

Files/logs locally retained under ignored .local/ (no external binaries, logs, personal paths or drawings committed). Generated DXF timestamps/metadata can change hashes between runs; listed hashes identify actual run bytes, not promised deterministic files.

Planar Node: two positive fixtures with independent analytic DXF checks and XML SVG checks passed, both route records correctly unverified. SVG input SHA 713b36b5b6456e3f3418a7e83c992b3b2e0ae520e1fe4d0a7512005b4e976c0b; exact DXF above. DXF input SHA 61bb7d9e97a2400908c1a55613831f9153d2ea610c746431f2a56d9e4a33f0f9; 206-byte SVG SHA 07aeb6fb0114cbf7c508af2ff4a079e14b7804f7b6ee1f8c9939c699b0e02a89. Eight negatives reject (width, nonplanar, blocks, truncated, script, malformed SVG, oversized, unavailable DWG route); one negative fails (paper). Actual AutoCAD failure above. Overall planar command failed; tests intentionally remain failing until authorised shared fixes.

Baseline Node operations tests 4/4 pass. Baseline UI suite passed six groups each in Chrome 158.0.8127.108 and Edge 158.0.4370.61: Quick Convert/hash, batch/cancel/retry, limits, simulated mobile reflow/keyboard, simulated stall, restricted network/assets. Chromium launch failed because current Playwright headless-shell-1255 was not installed. No new browser install. Local Firefox/WebKit not run; previously reported CI evidence is historical not new verification. Native Safari, actual mobile devices, native mid-parser cancellation, adversarial memory, real browser peak memory, native malformed input and network observation remain unqualified. No CI run initiated by this task (existing workflows target Lab branches); earlier runs are diagnostic evidence, not mandatory qualification.

## Reproduce

From repository root, use an existing isolated Python environment. Commands shown with python executable alias; Windows installed Python312 used by actual runs. Set PYTHONDONTWRITEBYTECODE=1. Run from the QA directory for unit tests and fixture generation:

    python -m unittest -v test_reverse_qa
    python reverse_qa.py generate .local/new-fixtures
    python cad_import.py readback .local/new-fixtures/geometry.dxf "<installed accoreconsole.exe>" .local/new-geometry-acad.dxf .local/new-geometry.log
    python reverse_qa.py check geometry .local/new-geometry-acad.dxf

Repeat readback/check for ocs, blocks, paper_objects. From QA directory:

    python planar_qa.py .local/new-planar-run --acad "<installed accoreconsole.exe>"

Expected baseline failure (nonactive paper acceptance and AutoCAD rejection). From root:

    node --test experiments/converter-ui/operations.test.mjs
    python experiments/converter-ui/test.py --browser chrome
    python experiments/converter-ui/test.py --browser msedge

Proposed integration with actual native browser-generated DWG, distinct verified binary and approved output directory, one command per fixture from QA directory:

    python cad_import.py mandatory geometry .local/new-fixtures/geometry.dxf "<exact native output.dwg>" "<pinned dwg2dxf.exe>" "<accoreconsole.exe>" "<isolated evidence directory>" --decoder-sha "<verified binary SHA256>" --build-pin d68fb1ed937ad2a74a54f6208277ec10a1b031b0

Repeat for all four profiles; record native source/build/runtime identity, source and exact output SHA256, decoder build attestation, CAD version, logs, actual exit and explicit coverage. Do not use self-roundtrip DXF as independent output. No output, nonzero status, audit changes, or unsupported entity/object behavior are blockers, not allowed exceptions. If AutoCAD or distinct decoder is unavailable mandatory status is blocked; do not mask failure. Fixture exact checks are intentionally stricter than a rounded numerical comparator; planar arc comparison absolute 1e-12 is a synthetic numerical check only, not a manufacturing tolerance.

## Handover

Q01: rerun accepted semantic and audit gates, reconcile fixture profile evidence; Q02: provide approved independently built native outputs/current-pin statuses in isolated evidence; Q03/coordinator: fix two confirmed planar failures with ownership reassignment if shared engines require changes; Q04: provenance/advisory/rights review (original fixtures only; AutoCAD proprietary local testing, no distribution); Q06: mandatory non-masked fixture gate in integration, pin dependencies, rerun exact integrated tree. No release, main merge, native pin change, workflow modification, new app, deployment, telemetry, costs, public plugin or private drawing. No owner approval needed for this scoped QA; coordinator assignment needed for shared parser/writer changes and actual native build resources, owner approval required for release/distribution or consequential scope/tolerance decisions. Do not label CAD-04 closed.
