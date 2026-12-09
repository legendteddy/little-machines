# Multi-agent task and ownership register

Coordinator-owned source of truth for task status, exclusive ownership, integration evidence and unresolved gates. Full agent dispatch prompts are provided in chat only, not stored in the repository. All 27 approved project decisions remain binding; owner manually relays assignments and handovers.

## Current checkpoint — Batch 1 review and integration

Documentation-only cleanup: current integration head is `49bef7e683251571abdf94135eeee322cdc66c21` (six Markdown files only). Q06–Q08 assigned implementation baseline remains `bb955d3dca65de80568960f47098bbc25f456aa7`; no changes to their ownership, scope or acceptance gates. Future assignments use the latest verified baseline. Read AGENTS.md, PROJECT.md and ROADMAP.md at the applicable baseline; retrieve only relevant architecture, risks, source/tests and task reports. Full dispatch prompts stay in chat. Original evidence remains accessible by immutable links. Main and original CAD foundation are unchanged.

2026-12-09. Main remains cbd92460f1d6d1429cefb455749db20f9c19a68d; lab/cad-foundation remains 6978ea5cc2d6e3b118f7888efdf76c45e28530ec. Agent heads and exact baseline verified remotely: all five one commit ahead, no behind/divergence, 38 distinct assigned changed files, no overlap/out-of-scope paths, no new push CI runs on the five heads. Thomas local worktree list/status verified all five clean. Coordinator created detached review worktrees under C:\Users\thoma\Documents\Little-Machines-Worktrees\COORD-review-batch01 and separate integration worktree COORD-CAD-QUALIFICATION; no other worktree touched. Existing Q04 research repo read-only. Node 26.13.1, Python 3.12.10, ezdxf 1.4.4 from existing read-only venv (no changes to agent installations; PYTHONDONTWRITEBYTECODE=1). Exact component and integrated tests executed locally.

| Task | Remote exact commit | Verdict | State / remaining gate |
|---|---|---|---|
| CAD-Q01 | 56a002ba452f43f202d9fcc81acfc8ded6632a23 | ACCEPTED scoped diagnostic comparator | INTEGRATED; not general fidelity or CNC qualification |
| CAD-Q02 | 4d75a04c996daac48a31e852e2d3e9fedfd93b0e | ACCEPTED WITH CONDITIONS experimental evidence only | INTEGRATED prototypes; native execution BLOCKED |
| CAD-Q03 | 78a8be3c5e1de57e762fb02d750e72b787243a42 | ACCEPTED WITH CONDITIONS Lab contract/inspection | INTEGRATED; planar P0 and final browser CI open |
| CAD-Q04 | f5cc9de42ab6f9ade93afb3394917e6644afbb1b | ACCEPTED scoped review report | INTEGRATED evidence, CAD-03 open |
| CAD-Q05 | a5d02cd4922b8291e8dde8a53c385801dcf3b8b7 | ACCEPTED WITH CONDITIONS QA harness | INTEGRATED; native positive dual oracle not run |

Independent coordinator tests on submitted commits and then exact integrated tree: Q01 Python 7+20=27 passed; regenerated profile/schema identical. Q02 Node 12 simulation passed; initial textual suite 2 pass/1 error due to missing ignored decoder; copied exact decoder blob from task's retained research to coordinator workspace, verified raw Git hash fa50791aa2013b77f32730ba74f04d3a237cfbc3; rerun 3/3 passed. No native compile/runtime. Q03 Node 14 passed, Python independent operation fixtures 4 passed. Q05 Python unittest 10 passed with pinned ezdxf 1.4.4; planar QA failed in both baseline and integrated runs, exact 556-byte DXF SHA256 faa6858426a4a1fa85c2869e28a7f533c5c374238b155efb829d55d79211ef73 passed ezdxf audit (0 errors/0 fixes) but real AutoCAD 2027 Core Console rejected APPID table line 56 / error 53. Nonactive named paper-space geometry accepted and silently omitted, exact 174-byte SVG SHA256 4ee0068dfe543e8b876a547c545411858a7735e850101abb7f558ee278054e06. Both failures reproduced on integrated request v2, not historical only. Other eight negative planar cases rejected. Both promoted to P0 release blockers for affected planar routes; likely incomplete R2000 symbol tables vs proven exact cause, and ENTITIES-only parse neglects nonactive layout BLOCKS. No browser suite rerun by coordinator yet, no native runtime, CI, exhaustive advisory mapping or full source/fixture rights qualification. Integrated tests are component and targeted QA, not complete integration qualification.

Batch 1 integration checkpoint (before documentation cleanup): lab/cad-qualification at bb955d3dca65de80568960f47098bbc25f456aa7, pushed and verified clean remote. All five merges conflict-free, original commits preserved (merge-only tip f07f60eed8f6af4cb264036682176685452a6d1a). Coordinator explicitly reclaimed Q05 planar driver for compatibility-only change: import/use SCHEMA_VERSION in request at experiments/qa/cad-q05/planar.mjs; two-line change committed at bb955d3dca65de80568960f47098bbc25f456aa7; no acceptance assertion changed. Q03 v2 request/response, v3 records now used. Production manifest, licence, AGENTS unchanged. No main or original Lab merge. Historical agent paths now closed to original tasks except reallocated explicitly below; no automatic continuing work.

Candidate screening: coordinator independently read Q04 research Git refs and confirmed tag 0.15 peeled SHA a8f182c481137408f413fed77194ef3e1d40c193 and fork common ancestor ffe471511e8a2a01c75e9ee77a3a33e85f76500d. Selected fix ancestry for 854231bbe6972d450e36b42d4eaa1f01480ce906, 6cc3c9affc2ed7c61db571114ce46aff76d5215a, 80238a20041fc9c5724869a5613a929a446c0d5d absent current pin (exit 1), present candidate (exit 0). Not exhaustive proof of vulnerability reachability or all fixes. Candidate approved for one isolated comparison only under Q08; current pin unchanged, no adoption. CAD-03 P0 remains. Partial source retrieval, fixture rights, corresponding-source, transitive licences, actual binary reachability, sanitizer/fuzz/resource/online egress testing open. Q02 native environment blocker WSL/emcc; use bounded free Actions runner under Q06 rather than repair shared system. Historical native CI had no downloadable artifacts; no public distribution of native binaries/third-party fixtures.

## Batch 2 task register

| Task | Agent | Status | Baseline | Branch | Dependency |
|---|---|---|---|---|---|
| CAD-Q06 | LM-A06 | READY | bb955d3dca65de80568960f47098bbc25f456aa7 | agents/cad-q06-integration-ci | Can start immediately; controls all workflows |
| CAD-Q07 | LM-A03 | READY | bb955d3dca65de80568960f47098bbc25f456aa7 | agents/cad-q07-planar-compatibility | Can start immediately; independent AutoCAD regression |
| CAD-Q08 | LM-A02 | READY | bb955d3dca65de80568960f47098bbc25f456aa7 | agents/cad-q08-native-qualification | Prepare immediately; actual heavy execution waits for Q06 runner; one candidate cleared |
| CAD-Q09 | LM-A05 or other independent QA | PROPOSED (HOLD) | Refresh after accepted Q07/Q08 | TBD | Verify corrected planar outputs and exact native dual oracle; final tree |
| CAD-Q10 | LM-A04 or other independent security reviewer | PROPOSED (HOLD) | Refresh after native comparison | TBD | Advisory closure, SBOM, rights and corresponding-source qualification |

Q06 and Q07 can proceed immediately; Q08 preparation can run concurrently, native builds serial via Q06 only after ready. Q06 workflows exclusive, Q07 planar engines/adapter exclusive, Q08 native exclusive. Q09/Q10 remain held. Agent branches/worktrees require recipient preflight. Coordinator reviews and merges only accepted changes into lab/cad-qualification, reruns mandatory tests on final integrated tree, retains native and planar blockers until actual evidence. Q06 task authorisation is reassigned to LM-A06 for CI files only; coordinator retains branch integration. No overlapping paths. If Q06/Q08 interface mismatch occurs, owner relays requirement and coordinator reassigns. Candidate comparison is cleared, not substitution. All 27 decisions unchanged; M0 active/M1 unqualified; no production release.

### Exclusive writable paths (Batch 2)

All paths outside the following allocations are read-only. Worktree root: `C:\Users\thoma\Documents\Little-Machines-Worktrees`; primary repository: `C:\Users\thoma\Documents\Little Machines`. Dedicated worktree name equals task ID.

| Task | Writable paths |
|---|---|
| CAD-Q06 | `.github/workflows/`; new files under `experiments/qa/ci-q06/` |
| CAD-Q07 | `experiments/dxf-svg/**`, `experiments/svg-dxf/**`; `experiments/converter-ui/operations.mjs`, `experiments/converter-ui/operations.test.mjs`, `experiments/converter-ui/qa-q03/build-identity.mjs`, `experiments/converter-ui/README.md` (necessary compatibility and build-identity changes only); new files under `experiments/qa/cad-q07/` |
| CAD-Q08 | `experiments/hardened-cad/qa-q02/**`; `experiments/hardened-cad/convert.c`, `experiments/hardened-cad/build.sh`, `experiments/hardened-cad/worker.mjs`, `experiments/hardened-cad/browser.mjs`, `experiments/hardened-cad/probe.mjs`, `experiments/hardened-cad/runtime-probe.mjs`, `experiments/hardened-cad/reverse-probe.mjs` (evidence-supported bounded baseline fixes only; current pin unchanged; candidate build files confined to qa-q02) |
| Lead Coordinator | Integration branch and this register |

## Integration protocol

Verify exact baseline, origin, exclusive branch/worktree, ancestry, changed paths, actual tests and CI evidence before acceptance. No modifications to another agent's workspace, force-pushes, or shared mutable build directories. Agents commit and push only their assigned branches; coordinator integrates accepted changes and retests the final tree. Status tracks verified evidence, not assumed execution. Unsupported results and missing mandatory evidence fail closed. Preserve production manifest and release boundaries. No native exposure, main merge, paid resources, deployment or distribution without required approval. Independent review: [CAD foundation review](CAD-FOUNDATION-REVIEW.md).
