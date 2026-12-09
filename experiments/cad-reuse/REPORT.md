# CAD engine reuse — bounded evaluation result

Status: M0 diagnostic evidence; no adoption or promotion. Integration baseline `1f278e90f8d7dfb86c0d8606403e2644b39c0484`. Exact corrected runner commit [825c5aa](https://github.com/legendteddy/little-machines/commit/825c5aa86604633a01f16226461379aafbae9d61), [run 48268895091](https://github.com/legendteddy/little-machines/actions/runs/48268895091), job 148181293676. Prior craft-dxf evidence: [run 48266051220](https://github.com/legendteddy/little-machines/actions/runs/48266051220). Logs inspected, not merely run conclusions.

## Identity and actual execution

acadrust 0.6.9 registry archive SHA-256 `a0dcab7f550953dff02252a0b941a47918142097d50071311135253f0c5fd84f`; claimed Git revision `468b9d8e317755209020d5d3f2f1c8a76210c47f`. Raw Git blobs compared independently against 414 shipped source/manifest files: 18 exact, 396 CRLF/LF-only differences, zero normalized content changes. The run's raw-byte identity check was overly strict; corrected locally and retested, no second CI execution. Cargo.lock unchanged. Proxy-format-substitution diagnostic API unavailable; recorded explicitly rather than fabricated. Native Rust 1.100.0 and wasm-bindgen 0.2.130; actual Chromium 143.0.7499.4 under restricted CSP, offline, zero conversion-time requests, invalid/oversize rejection and cancellation passed. All 15 native and browser output SHA-256 identities matched in this run. No skipped records, recovered errors or architectural omissions reported; R2000 DXF rewrite diagnostic `invalid-table-adjunct`.

| Operation/profile | acadrust native and browser | craft-dxf (previous native run) |
| --- | --- | --- |
| Simple DWG→DXF | Limited analytic pass | N/A |
| Complex DWG→DXF (R2000/2013/2018) | Output 3/3; blocked 3/3 | N/A |
| Complex DXF rewrite | Output 3/3; additional layer/metadata differences 3/3 | Exact parsed-tag round trip 3/3; shared self-control coverage blocks |
| Synthetic geometry/OCS/paper DXF rewrite | 3/3 independent fixture matches | 3/3 independent fixture matches |
| Synthetic blocks DXF rewrite | Strict mismatch: omitted alignment points become explicit zero in 3 attributes/definitions | Independent fixture match |
| Synthetic DXF→DWG | Geometry/OCS pass distinct pinned libdxfrw; blocks mismatch; paper/objects one audit fix | N/A |

All complex forward model/paper entity counts, revision, units and layout names match references; additional comparator differences include geometry, layer and metadata; R2000 output has 180 audit fixes, 2013/2018 zero. Complex DXF rewrites have zero audit fixes but additional layer/metadata mismatches and block-arc report differences versus reference self-controls. Identical rejection labels alone do not prove fidelity. No gate waived.

Native acadrust probe 7,569,128 bytes; peak RSS 18,460 KiB (DXF rewrite peak 15,272 KiB), 7–45 ms process wall-time. Post-bindgen WASM 5,738,664 bytes, glue 13,077 bytes, browser wall time 68–5,822 ms including transfer and diagnostic handling. craft-dxf native probe 888,272 bytes; peak RSS 10,460 KiB; 2–32 ms; 7/7 exact tag round trips, 4/4 synthetic fidelity passes, wasm32 library build passed, no actual craft-dxf browser execution. Probe sizes include different functionality, not a pure library-size comparison.

## Actual application evidence

Artifact 16267695939, run/commit/tree/recipient/manifest/individual candidate hashes verified against trusted conversion logs; encrypted synthetic-only ciphertext SHA-256 `28712cca75c09dac52e7229a8f362b71647f9b7696c1270000953cb239298faf`. AutoCAD 2027 Core Console X.118.0.0 executable SHA-256 `44d10af0c32fb54c52b3a34751a8e9b7c860448d02089a0f09af68649f72b3e2`. Twelve unique exact inputs (four original controls, four DXF rewrites, four DWGs) all opened and matched Q05 fixture readback, zero audit errors/fixes. Native/browser duplicates verified by hash, not repeated unnecessarily. See [hash-only local application evidence](application-evidence.json). Raw blocks DXF alignment representation differs; application-exported readback matches. Distinct decoder disagreement on blocks/paper objects remains unresolved, not excused by application success. Actual complex reference AutoCAD acceptance, historical WIPEOUT/XDATA defect and broader fidelity/security/licence remain unverified. Approved evidence transport excludes third-party reference derivatives, binaries and raw public artifacts.

## Recommendation

Select craft-dxf as preferred **DXF reuse candidate for further scoped qualification**, not production adoption. Its tag-preserving DXF rewrite evidence is stronger and lighter than acadrust's document serialization. Keep acadrust 0.6.9 as leading DWG conversion Lab candidate (actual native/offline browser output and synthetic AutoCAD acceptance, 2/4 distinct reverse profiles), not a unified accepted CAD engine. Keep existing planar contracts, validators and LibreDWG baseline intact; no new repair effort or engine integration. Selective CADCraft geometry reuse remains source-level only. No production registration, release or architecture adoption authorised.

## Subsequent isolated integration

See [Hybrid CAD Lab implementation](HYBRID-LAB.md) for the successor implementation and actual browser/AutoCAD evidence. The evaluation above remains historical; its release blockers still apply.
