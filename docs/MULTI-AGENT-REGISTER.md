# Multi-agent task and ownership register

Coordinator-owned live record. Owner relays assignments and handovers; full dispatch prompts are in chat only. Read the assigned implementation baseline, not duplicated coordination snapshots. All 27 approved decisions remain binding. M0 active, M1 unqualified, production manifest empty. No main merge, public deployment, paid services, native distribution or new app admission authorised.

## Current checkpoint — 2026-12-09

Integration branch: `lab/cad-qualification` at `1f278e90f8d7dfb86c0d8606403e2644b39c0484` (remote verified). Main remains `cbd92460f1d6d1429cefb455749db20f9c19a68d`; original CAD foundation remains `6978ea5cc2d6e3b118f7888efdf76c45e28530ec`. Documentation cleanup `49bef7e683251571abdf94135eeee322cdc66c21` preserved. Q06–Q08 baseline `bb955d3dca65de80568960f47098bbc25f456aa7` unchanged; all submitted heads exactly one commit ahead/zero behind that baseline, 32 distinct changed files, no ownership overlap, all three dedicated worktrees clean. Reviewed and merged Q07, Q08, Q06 in detached coordinator worktree COORD-review-batch02; conflict-free, then fast-forwarded COORD-CAD-QUALIFICATION and pushed. No changes to other worktrees, manifest, licence or approved decisions. See [previous immutable checkpoint](https://github.com/legendteddy/little-machines/blob/de6717c4ccc565d57ceb1f2d4c00ab602e6c2488/docs/MULTI-AGENT-REGISTER.md) for Batch 1 and cleanup evidence; [independent CAD-01–08 review](https://github.com/legendteddy/little-machines/blob/682c6a1f57f26bef7394ce273749399167b6b4df/docs/CAD-FOUNDATION-REVIEW.md). Previous task assignments are closed to further edits.

| Task | Accepted exact commit | Disposition |
|---|---|---|
| CAD-Q01 | 56a002ba452f43f202d9fcc81acfc8ded6632a23 | Integrated limited comparator; no general fidelity |
| CAD-Q02 | 4d75a04c996daac48a31e852e2d3e9fedfd93b0e | Integrated experimental diagnostics |
| CAD-Q03 | 78a8be3c5e1de57e762fb02d750e72b787243a42 | Integrated Lab contracts |
| CAD-Q04 | f5cc9de42ab6f9ade93afb3394917e6644afbb1b | Integrated security review; CAD-03 open |
| CAD-Q05 | a5d02cd4922b8291e8dde8a53c385801dcf3b8b7 | Integrated independent QA harness |
| CAD-Q06 | b94a3369e3861204195c22703f6ce84235c66037 | Integrated, accepted with conditions; runner operational, qualification fails honestly |
| CAD-Q07 | 6b1566e2fd014dbee2bda4433becfbf15c6e722d | Integrated, accepted; Q05-F01/F02 resolved within tested scope |
| CAD-Q08 | 32c1e60463bacff868757732fe13b03cd2df8c86 | Integrated, accepted with conditions; preparation only, actual extended trace/candidate unrun |

### Verified evidence and open gates

- Coordinator on exact integrated head: Node 26.13.1, Python 3.12.10, ezdxf 1.4.4. Q01 27 tests plus unchanged generated schema/profile; Q02 12 simulations and 3 trace tests; Q03 14 tests and 4 independent fixtures; Q05 10 unit tests and 9 planar negatives; Q07 6 layout positives, 14 negatives, mm/in AutoCAD controls; Q08 4 preparation tests. Q08 prepared inputs/source copied read-only into coordinator's ignored directory; identity tests passed. No native compile locally.
- Q05 actual application gate on exact integrated head passed, AutoCAD 2027 Core Console X.118.0.0, executable SHA256 44d10af0c32fb54c52b3a34751a8e9b7c860448d02089a0f09af68649f72b3e2. Corrected output 4824 bytes SHA256 9f24d51fabdf3dcb45ba02e00141ef1f98c9db3cfaa8561bd32da7752abf33cf; actual readback SHA256 a90fd9fc35bd524b332ca8cc5b0abe8f2aa0a3e74bbc3817afffb0a2fd74df9b, zero audit errors/fixes, log SHA256 48cabec598d490fe0c2b551fec1347dbafad7a1691df76c4a498860bc71bf3ef. Evidence directories COORD-batch02-planar-evidence and COORD-batch02-q07-evidence outside worktree. Both original planar P0 defects corrected in scoped tests; ordinary blocks conservatively rejected, incomplete layouts rejected, overall fidelity unverified. Other CAD apps and native Safari unqualified.
- Q06 original portable run [48255784963](https://github.com/legendteddy/little-machines/actions/runs/48255784963): contracts passed, old planar regression failed and hosted application blocked. Native run [48255784888](https://github.com/legendteddy/little-machines/actions/runs/48255784888), job 148137030381, actual logs inspected: 13 runtime regressions passed, exact current control WASM SHA256 91c2d5e27ef24ca3ceea529253c72daafedc9510e2c840954bbafc8f75845eeb; trace WASM a2e67f1f385ec17a89ec4fa15356049d74a9793197aaa2dab44ac679fce4dc84. Actual first fallback class index 13/type 513/handle 2DF, unknown object, owner dictionary C, decode status4 before writer; all three references rejected/no output. Declared class ACDBASSOCPERSSUBENTMANAGER remains companion-supported hypothesis. Native CAD-01 open; three complex drawings blocked. Reverse original simple fixture passes pinned libdxfrw, but expanded geometry/OCS/blocks semantic mismatch and paper/objects audit fix (0/4 accepted). Encoder vs decoder causality unproven; exact generated DWG application evidence absent. CAD-04 remains open.
- Integrated CI [48259091326](https://github.com/legendteddy/little-machines/actions/runs/48259091326): contracts and portable planar jobs passed, actual logs inspected; hosted application job fails explicitly because unavailable (separate local gate passed). [DXF/SVG 48259091284](https://github.com/legendteddy/little-machines/actions/runs/48259091284) and [SVG/DXF 48259091485](https://github.com/legendteddy/little-machines/actions/runs/48259091485) passed with logs inspected. UI run [48259091431](https://github.com/legendteddy/little-machines/actions/runs/48259091431) completed successfully, actual job logs inspected; native run [48259091408](https://github.com/legendteddy/little-machines/actions/runs/48259091408) in progress at last observation; no native final verdict claimed. No second heavy native run while current runner active. Q07 agent reported five browser environments; coordinator has not independently rerun that full matrix. Q06 branch protection not configured; application-evidence integration and Q07/Q08 additional regression triggers remain open.
- Native pin `014fa3d19e0f0728400d27820d2322d057322050`; sole cleared comparison candidate GNU LibreDWG 0.15 beta `a8f182c481137408f413fed77194ef3e1d40c193`, common ancestor `ffe471511e8a2a01c75e9ee77a3a33e85f76500d`. Q08 [report](https://github.com/legendteddy/little-machines/blob/32c1e60463bacff868757732fe13b03cd2df8c86/experiments/hardened-cad/qa-q02/REPORT-Q08.md) and [runner recipe](https://github.com/legendteddy/little-machines/blob/32c1e60463bacff868757732fe13b03cd2df8c86/experiments/hardened-cad/qa-q02/RUN-Q08.md) prepared, not compiled. Candidate release config requires compatible plotutils; conditional mmap path may conflict with experimental filesystem adapter. Native safety/containment, advisory/provenance/licence/rights, spline and resource gaps remain P0. No candidate adoption or release. Source/fixture bytes stay authorised and isolated; no public artifacts/binaries/raw third-party drawings. Current engine pin unchanged.

## Next task register

All new assignments use exact baseline `1f278e90f8d7dfb86c0d8606403e2644b39c0484`; create separate branch and dedicated worktree only after recipient verifies origin, baseline, paths and clean status. Worktree root `C:\Users\thoma\Documents\Little-Machines-Worktrees`; dedicated name equals task ID. Primary clone `C:\Users\thoma\Documents\Little Machines`. READY means prepared for owner relay, not running.

| Task | Agent | State | Branch | Dependency |
|---|---|---|---|---|
| CAD-Q09 | LM-A05 | READY | agents/cad-q09-independent-qualification | Planar independent verification can start; native exact-byte validation waits for authorised outputs from Q11 |
| CAD-Q11 | LM-A06 | READY | agents/cad-q11-native-runner | First inspect final integrated CI, wait for native serial group idle before any new heavy build; execute Q08 recipes |
| CAD-Q12 | LM-A02 | READY | agents/cad-q12-native-resolution | Source-level investigation can start; native changes and new actual builds depend on Q11 evidence and coordinated runner |
| CAD-Q10 | LM-A04 | PROPOSED (HOLD) | TBD | Final advisory/rights/redistribution/containment review after native comparison |

### Exclusive writable paths

| Task | Paths |
|---|---|
| CAD-Q09 | New files only in `experiments/qa/cad-q09/**`; existing Q05/Q07 harness and implementation read-only |
| CAD-Q11 | `.github/workflows/**` and `experiments/qa/ci-q06/**`; Q08 preparation scripts read-only; no native, planar or independent oracle edits |
| CAD-Q12 | `experiments/hardened-cad/qa-q02/**`; existing convert.c, build.sh, worker.mjs, browser.mjs, probe.mjs, runtime-probe.mjs, reverse-probe.mjs within hardened-cad only for evidence-backed bounded baseline changes; existing engine pin unchanged; no CI, Q05/Q09 harness, reverse-fixture.py, comparator, UI or planar edits |
| Coordinator | Integration branch and central documentation/register |

Serial native runner group controlled by Q11; Q12 supplies requirements and diagnoses, Q09 independently validates. Owner relays all coordination. Any cross-task path change requires explicit reallocation. Current-pin and sole candidate remain separate. No release without actual independent qualification, security/licence clearance and owner approval. Gate failures/missing evidence never waived; no unverified artifacts delivered. Preserve source branches; coordinator reviews actual diffs and tests, integrates accepted scope, and updates this compact register. Historical record retained by immutable commit links, not duplicated prompts.
