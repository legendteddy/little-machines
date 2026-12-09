# CAD-Q01 / LM-A01 handover (2026-12-09)

**Disposition:** ready for coordinator review as a bounded Lab comparator/evidence change, not a promotion decision. CAD-02's three demonstrated false-pass cases are fixed in the tested scope; comparator-side CAD-04/CAD-07 interface and tests are supplied. Full document and DWG fidelity remain blocked. M0 active, M1 unqualified, production manifest empty.

## Isolation and ownership

Repository legendteddy/little-machines. Exact original implementation baseline: `6978ea5cc2d6e3b118f7888efdf76c45e28530ec`. Immutable review: `682c6a1f57f26bef7394ce273749399167b6b4df:docs/CAD-FOUNDATION-REVIEW.md`. Read coordinator register remotely on coordination/chatgpt-review; did not merge it. Reviewed baseline agent, charter, architecture, roadmap, feasibility, handover and manifest records. Worktree preflight: primary main at cbd92460f1d6d1429cefb455749db20f9c19a68d, clean; existing Codex CAD worktree at exact baseline. Origin matched repository, baseline object was a commit, task branch/path absent locally and branch absent remotely. Created only dedicated branch `agents/cad-q01-fidelity-gates` and worktree `C:\Users\thoma\Documents\Little-Machines-Worktrees\CAD-Q01` from exact baseline, initially clean. No changes to another worktree, central register, common docs, native bridge/pin, UI, planar modules, workflows or production manifest. Final commit and remote verification supplied separately in owner-relayed handover.

Changed only owned compare_paired.py, release_gate.py, test_release_gate.py and new files in qa-q01/. Isolated ignored .venv contains development dependencies, public inputs and derived raw outputs. No external input drawing, output DXF, WASM binary or package committed.

## Implementation and contract

* **Implemented and verified:** ordered type/property correspondence in each named model, paper and block space. Handle renumbering itself is not a mismatch; ownership and references checked within each document. Stored order is conservative: reordered and representation-different equivalents may be rejected. Nested block definition content and headers compare exactly, to avoid scale amplifying local tolerances. Check named INSERT, transform, array, extrusion, reference existence and cyclic/excessively nested graph. Attached attributes, nonzero block flags, external references and extensions remain unchecked/blocking.
* **Implemented and verified:** eight parsed entity classes and explicit common properties including invisibility, color, true color, lineweight, linetype, scale, transparency, paper flag and shadow/plot enums; mandatory parsed fields, polyline xyseb/flags, spline degree/flags/control/fit/knots/weights and basic payload checks. Missing mandatory LINE endpoint found to yield zero ezdxf audit errors/fixes; independently exercised and now blocked. Unsupported classes/properties or nonfinite values block. Exact bulged vertices, exact spline representation, angles, flags, directions and scale factors. No curve reconstruction or world-space equivalence claim.
* **Implemented and verified:** absolute diagnostic component tolerance 1e-6 mm for selected length fields (same prior absolute threshold in mm), no coordinate-relative allowance; inch conversion 25.4 mm/unit. Only explicit DXF units 1 and 4 supported. Unitless, absent, unsupported, or different unit codes block. This is **not** an approved CNC/manufacturing tolerance. Header and metadata comparisons are exact and conservative, so revision changes may also block.
* **Implemented but not fully verified beyond tested scope:** exposed header variables (excluding writer bookkeeping), layer/linetype records, named table/default object representations, layout metadata, block record/header links and standard dictionary ownership. Unsupported custom records, additional objects, complex linetypes, unresolved references, extension data and malformed metadata block. Raw tag completeness, all object graphs, true rendered/plot semantics and all header/metadata effects are not established; parsed/serialized representation only. Reject promotion, even when limited checks match.
* **Implemented and verified:** report schema_version 2 / coverage_profile cad-q01-ordered-dxf-v1. Required exact nonnegative integer audit errors and fixes for both files; empty/partial/malformed audit, legacy reports, bad/absent coverage, inconsistent counters, missing spaces, unknown units, no entity evidence, malformed JSON (including duplicate keys/nonfinite constants) and known mismatches block. Scope inventories and per-space checked/unchecked/mismatch counts and reasons reconcile with root counters. The gate validates evidence structure and consistency, not report authenticity.
* Comparator CLI unchanged: `python experiments/cad/compare_paired.py REF.dxf OUT.dxf` emits JSON, exit 0 for a completed diagnostic comparison including mismatches; exit 2 on argument/read/comparison failure. The independent gate `python experiments/cad/release_gate.py < report.json` emits status/reasons and exits 0 only on limited checks match, 2 on any block. No release verdict. Legacy root fields retained; deprecated missing_or_changed_type_by_handle now represents unmatched source position/type, matched_handle_layer_mismatches ordered-pair layer changes, geometry_mismatches includes common semantics. Older report versions must be regenerated, not grandfathered. Q06 must ensure every mandatory gate actually runs and failures are not masked.
* Machine-readable artifacts: coverage-profile.json and evidence.schema.json generated by contract.py; exact parity checked. JSON Schema describes structural report shape; runtime gate adds relational checks and strict Python types. Error envelopes intentionally fail schema. Evidence summaries and hashes: evidence.json, generated by reproduce_evidence.py. No private drawings used.

## Actual evidence

Windows Git 2.56.1.windows.1, Python 3.12.10, uv 0.13.5, pinned ezdxf 1.4.4. Isolated uv environment packages: fonttools 4.69.1, numpy 2.5.5, pyparsing 3.3.3, typing-extensions 4.16.0. System Python 1.4.5 ezdxf was used for initial smoke only (7 baseline tests passed); all required final results use 1.4.4.

From the task worktree root:

```powershell
uv venv --no-cache --python 3.12 .venv
uv pip install --no-cache --python .venv/Scripts/python.exe ezdxf==1.4.4
& .venv/Scripts/python.exe -m unittest discover -s experiments/cad -p test_release_gate.py -v
& .venv/Scripts/python.exe -m unittest discover -s experiments/cad/qa-q01 -p 'test_*.py' -v
& .venv/Scripts/python.exe experiments/cad/qa-q01/contract.py
& .venv/Scripts/python.exe experiments/cad/qa-q01/reproduce_evidence.py --public-dir .venv/qa-q01-public --wrapper-dir .venv/qa-q01-wrapper --output experiments/cad/qa-q01/evidence.json
```

Final tests: **7/7 existing regressions and 20/20 new test methods pass (27 total)**, including additional subtests. Identical eight-class synthetic DXFs pass in R2000/R2004/R2018; negative visibility, large-coordinate, units, handle renumbering plus changed geometry, order, common semantics, missing mandatory endpoint, bulges/width/closed flags, spline payloads, nested blocks/transform/owner/cycle, layer/header/layout/custom objects, unsupported data, empty drawing, audit/schema and real CLI failures. Intermediate regression failures (old schema assumptions, unexported in-memory header defaults, default viewport ownership and missing unsaved spline flags) corrected by required version/profile checks, standard metadata handling and testing serialized fixtures rather than incomplete template docs. Final suites passed; no weakened defect assertion. Raw fixture hash initially appeared different under Windows autocrlf filtering; git hash-object --no-filters matched exact upstream blob. An oversized remote command failed spawn EPERM; separate file writes succeeded.

Reproduction script extracted the complete baseline comparator and gate with git show at the immutable implementation SHA; ran each using actual generated R2000 mm DXFs. Identical: baseline/current gate exits 0/0. Invisible 0 -> 1: 0/2. Endpoint 1e9+10 -> 1e9+10.5 mm: 0/2. Both audited 0 errors/0 fixes. Empty output audit: 0/2. Missing endpoint case additionally exercised in suite with 0 errors/0 fixes, now unchecked and blocked. These are synthetic expectation checks and actual baseline regression reproductions, not an independent agent review.

### Public companion diagnostics (experimental, failed qualification)

Pinned source revision 014fa3d19e0f0728400d27820d2322d057322050; all six raw upstream fixture Git blob hashes verified against baseline workflow (see reproduce_evidence.py and evidence.json). No fixture redistribution. Downloaded into ignored .venv/qa-q01-public. Used the unchanged historical paired-probe.mjs copied into isolated .venv/qa-q01-wrapper, npm.cmd 11.20.0, node v26.13.1, @mlightcad/libredwg-web@0.9.10 installed with --no-save --ignore-scripts --no-audit --no-fund and isolated npm cache. No native source build or candidate pin change. Sequential subprocess timeout 45 seconds per conversion. WASM SHA256 64317592ad0e319524a59192a66e782b5194fa84ba079a85dd9dbf0238d7d3f2 (7,878,939 bytes). Non-hardened historical wrapper diagnostic, not the strict native bridge.

| Public pair | Reference self gate exit | Raw wrapper exit | Converted DXF audit errors/fixes | Converted gate exit |
| --- | --- | --- | --- | --- |
| 2000 | 2 | 0 | 0/183 | 2 |
| 2013 | 2 | 0 | 0/3 | 2 |
| 2018 | 2 | 0 | 0/3 | 2 |

Each output has observed mismatches in checked ARC (1), ELLIPSE (1), LWPOLYLINE (2), many unsupported/unchecked entities and metadata. Both public splines are now explicitly unchecked (unsupported representation/properties), not declared matched and not reconstructed. These are DXF-companion representation differences, not proven DWG source loss or manufacturing errors. Public self matches blocked by unsupported content. Historical wrapper success is not native bridge qualification. Actual hashes and detailed reasons recorded in evidence.json; raw outputs remain local under ignored .venv/qa-q01-public/<recorded run directory>. No blanket audit repair or source modification. Prior hardened status-4 failures remain unresolved.

## CI commands for coordinator (proposed, not implemented)

Existing workflows' push filters exclude this agent branch. No CI run or manual dispatch, no new workflow or paid runner. Coordinator Q06 owns integration/CI. On exact integrated commit, use checkout with baseline object available (fetch-depth 0 or explicit safe fetch):

```bash
python3 -m venv .venv
.venv/bin/pip install --disable-pip-version-check ezdxf==1.4.4
.venv/bin/python -m unittest discover -s experiments/cad -p test_release_gate.py -v
.venv/bin/python -m unittest discover -s experiments/cad/qa-q01 -p 'test_*.py' -v
.venv/bin/python experiments/cad/qa-q01/contract.py
git diff --exit-code -- experiments/cad/qa-q01/coverage-profile.json experiments/cad/qa-q01/evidence.schema.json
git cat-file -e 6978ea5cc2d6e3b118f7888efdf76c45e28530ec^{commit}
.venv/bin/python experiments/cad/qa-q01/reproduce_evidence.py
```

Use Python without -O; commands above require no external fixtures for synthetic cases. For public paired comparison, verify pinned blobs before reading and use --public-dir and optional --wrapper-dir as described above. Require successful comparator execution for claimed qualified cases, gate exit 0 for positive and 2 for intentional negative; do not confuse diagnostic JSON exit 0 with fidelity success. On shell with pipefail use separate report file and gate; no ignored exit codes for claimed qualified routes. Pin transitive dependencies in integration after platform validation. Q02/Q05 should rerun against accepted integrated schema and exact independent outputs, not rely on legacy reports. Q06 must add mandatory gate/path coverage and regression injection; no workflow edits by Q01.

## Remaining blockers and decisions

* **Blocked:** broad DWG fidelity, complex native status-4, spline reconstruction, complete object graph and raw tag fidelity, independent world-space curve/CAD application import, browser/device/security/licensing/production release. Comparator is local development tool; ezdxf is independent of LibreDWG, not an independent truth source for companion equivalence. A matching parsed DXF is not proof of original DWG. No parser hardening or fuzz/resource qualification claimed; the wrapper diagnostic used only pinned public files.
* **Proposed, not implemented:** independent reviewer reruns the branch; coordinator integrates accepted schema, enforces mandatory CI with correct triggers, reruns Q02/Q05 output/oracles and documents supported subset. Do not waive unchecked evidence or automatically reconstruct/drop unsupported entities. Q04 owns advisory/redistribution review, Q02 native diagnostics, Q03 operation contracts, Q05 independent oracle/CAD application compatibility, Q06 integration/CI.
* Routine architectural choices made within assignment: conservative ordered matching instead of fuzzy reordering, explicit mm/inch subset, exact nonlinear/transform/block representation, metadata restrictions, schema v2 with legacy root aliases, separate diagnostic/gate exit codes, no full-fidelity claim. No owner approval needed for these bounded Lab fixes; coordinator acceptance is required before integration. Owner approval required for manufacturing tolerances, expanded product/release/security/privacy/licensing/cost decisions. Preserve GPL-3.0; no third-party raw fixtures or binaries in commit, no dependency pin changes to shared source, no deployment, public distribution, telemetry, private drawings or background work.
