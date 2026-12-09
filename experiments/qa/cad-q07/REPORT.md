# CAD-Q07: planar compatibility correction

**Agent:** LM-A03. **Disposition:** both scoped P0 regressions corrected and qualified on the tested synthetic fixtures; ready for independent Lead Coordinator review, not merged. M0 remains active; M1 remains unqualified.

Repository: legendteddy/little-machines. Exact baseline: bb955d3dca65de80568960f47098bbc25f456aa7. Exclusive branch: agents/cad-q07-planar-compatibility. Dedicated worktree: CAD-Q07, created at baseline after checking origin, inventory, branch/path absence and coordinator register. Mandatory baseline documents, Q03/Q05 reports, independent review and relevant engines/tests reviewed. No changes to other worktrees or branches; no Q05 harness changes, shared CI edits, native code, comparator, central documents, production registrations, deployment, private drawings or new runtime dependencies.

## Verified corrections

- **Q05-F01:** Baseline unchanged harness reproduced 556-byte AC1015 output SHA-256 faa6858426a4a1fa85c2869e28a7f533c5c374238b155efb829d55d79211ef73 and real AutoCAD Core Console exit 53 (APPID table read error). ezdxf had nevertheless reported zero audit errors/fixes. Corrected writer retains R2000 and mm output, preserving supported geometry and lower-left viewport origin semantics. Emits standard VPORT, LTYPE, LAYER, STYLE, VIEW, UCS, APPID, DIMSTYLE and BLOCK_RECORD tables, standard owned records, ACAD app registration, model/paper block records, empty BLOCK/ENDBLK pairs, named-object dictionary and linked model/paper LAYOUT objects. Entity handles start at 0x100 with model-space ownership; HANDSEED exceeds emitted handles. Standard structural tag data based on synthetic ezdxf 1.4.4 R2000 control, reduced to default infrastructure, without library code or input-specific metadata. Tested structure is sufficient, not a proof that every default record is individually necessary. Removing APPID, BLOCK_RECORD or OBJECTS separately from the same corrected Q05 fixture reproduced real exit 53; APPID removal specifically reproduced the APPID-table diagnostic. These diagnostic mutations were isolated, not shipped. See evidence.json.
- **Q05-F02:** Unchanged baseline harness reproduced silent nonactive paper-space omission with SVG SHA-256 4ee0068dfe543e8b876a547c545411858a7735e850101abb7f558ee278054e06. New forward parser checks ownership and consistency across BLOCK_RECORD, BLOCKS, OBJECTS, named-object/layout dictionaries, LAYOUT and ENTITIES. Rejects active and nonactive paper-space geometry (including owner-only identification) explicitly, unsupported ordinary blocks even when unused, unexpected model block content, dangling, missing, duplicate and contradictory relationships. Valid empty named paper layouts remain accepted. Does not expand blocks or silently infer ambiguous ownership. Model-only supported planar scope preserved. Legacy incomplete files and ordinary block definitions now reject conservatively.
- Adapter changes limited to accurate scope/error text and regenerated source blob identities. Operation v2, processing record v3, explicit manual Lab route, local-only worker processing, CSP and unverified overall fidelity retained. Documentation synchronized only in allocated engine/adapter paths.

## Qualification

All final commands below returned exit 0. Python commands used isolated .local/venv/Scripts/python.exe, with ezdxf 1.4.4 and Playwright 1.57.0. Git 2.56.1.windows.1; Node v26.13.1; Python 3.12.10; uv 0.13.5. Existing locally installed browsers, no shared mutable package environment.

| Command (from root unless specified) | Actual result |
| --- | --- |
| python experiments/qa/cad-q05/planar_qa.py .local/final-q05 --acad "C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe" | Unmodified Q05: real import/re-export, independent geometry checks, nine negative cases rejected, zero audit errors/fixes, exit 0 |
| python experiments/qa/cad-q07/planar_regressions.py .local/focused-v2 --acad "C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe" | Six empty/named-layout positives (R2000/R2013/R2018; mm/in), 14 explicit negatives, two real CAD mm/in readbacks including both signed bulges, independent geometry and audit checks, exit 0 |
| python experiments/qa/cad-q07/browser_paper.py | Actual Chromium Lab UI active Layout1 and nonactive QA_NAMED rejection, failure records, no stale/downloadable geometry, restricted network, exit 0 |
| node --test experiments/converter-ui/operations.test.mjs experiments/converter-ui/dxf-inspect.test.mjs | 14/14 pass, 0 fail/skip, exact Git blob assertions |
| python experiments/converter-ui/qa-q03/fixture-readback.py | Four synthetic actual-operation fixtures, independent analytic geometry and metadata, forward/reverse mm/in, zero audit errors/fixes |
| python experiments/dxf-svg/test.py | Two scale/geometry positives and 14 rejection cases |
| python experiments/dxf-svg/browser-test.py | Six signed bulge cases, closing arc, malformed and degenerate rejection, offline worker, zero observed network requests |
| python experiments/svg-dxf/test.py | 10 geometry and 20 rejection cases |
| python experiments/svg-dxf/browser-test.py | Same 10 geometry and 20 rejection cases, offline worker and zero observed network requests |
| python roundtrip.py (working directory experiments/svg-dxf) | Two limited physical geometry and translation cases (mm/in) |
| python experiments/converter-ui/test.py --browser chromium | Seven integration groups pass, Chromium 143.0.7499.4 |
| same --browser chrome | Seven integration groups pass, Chrome 158.0.8127.108 |
| same --browser msedge | Seven integration groups pass, Edge 158.0.4370.61 |
| same --browser firefox | Seven integration groups pass, Firefox 144.0.2 |
| same --browser webkit | Seven integration groups pass, Playwright WebKit 26.0 (not native Safari) |

Baseline command used .local/baseline as evidence directory, exited 1 as expected. Baseline and final Q05 harness files identical to baseline Git blobs. During development, initial incomplete writer still failed real CAD import; intermediate structural corrections and tests were refined before the final pass. One initial Edge run failed simulated timeout recovery; unchanged final suite rerun passed, with a local HTTP socket-abort diagnostic during cancellation. Do not claim the browser test is immune to timing fluctuations. All final browser suites reported restricted network and worker assets.

Actual CAD application: installed AutoCAD 2027 Core Console, version X.118.0.0 (UNICODE), executable SHA-256 44d10af0c32fb54c52b3a34751a8e9b7c860448d02089a0f09af68649f72b3e2. Final Q05 writer generated 4,824-byte DXF, SHA-256 9f24d51fabdf3dcb45ba02e00141ef1f98c9db3cfaa8561bd32da7752abf33cf. AutoCAD exit 0, readback SHA-256 78872be1e018af744d6057379ab6a492fdd2e72793ea4015d4059df0a672cb55, console log SHA-256 75bafe6bf629a66122d8bd202193e5a9928efda5b77fc98297d54fde05b89b78. Both generated and readback DXF independently audited with zero errors or fixes. Supported forward Q05 output unchanged at SHA-256 07aeb6fb0114cbf7c508af2ff4a079e14b7804f7b6ee1f8c9939c699b0e02a89. Full input/output/readback/log hashes, operation records, negative results, exact source blobs and ablation diagnostics in evidence.json. Generated synthetic references and AutoCAD re-export may contain nondeterministic metadata, so source/readback hashes can change across independent runs. Raw evidence remains task-local in ignored .local; no binaries or drawings committed.

## Scope and remaining limitations

Not full R2000/R2018 or general CAD interoperability certification; real import demonstrated only for the specific Q05 and focused mm/in synthetic cases on this AutoCAD version. No proof of mathematically smallest valid DXF. No broad block expansion, paper-space conversion, arbitrary metadata/object validation, manufacturing tolerance certification or arbitrary input fidelity. Same-engine round trip is limited supplemental evidence; independent ezdxf and real AutoCAD are the stronger checks. Native Safari and other CAD applications not verified. No hard heap cap or actual mid-parser interruption proof added. Overall result records intentionally remain unverified. No paid services, production deployment or release; GPL-3.0 preserved. No other P0 findings are claimed closed.

## Handover

Coordinator should independently inspect the exclusive diff, verify exact commit/ancestry and evidence.json blob identities, rerun Q05 and Q07 in an isolated environment, then integrate only on coordinator approval. Q06 can add the new fixture checks to qualification CI, keeping actual AutoCAD evidence separate from runners where AutoCAD is unavailable; no shared workflow changes here. Existing Q05 criteria must not be relaxed. Keep M0 active and M1 unqualified. No self-merge.
