# Hybrid CAD Lab implementation

9 December 2026. Isolated branch agents/cad-reuse-evaluation, based on 36c0cbdf2d14c0c7624451f607f9c1069e68ef67. M0 only; no release or production registration.

## Run locally

From this worktree root, with Rust 1.100.0 and the wasm32-unknown-unknown target, Python 3, and wasm-bindgen CLI 0.2.130:

    python experiments/cad-reuse/build-assets.py --bindgen PATH_TO_WASM_BINDGEN --engine craft
    python experiments/cad-reuse/build-assets.py --bindgen PATH_TO_WASM_BINDGEN --engine acadrust
    python -B experiments/cad-reuse/lab_server.py --port 8765

The second build is optional for DXF work. On the tested Windows host use --toolchain 1.100.0-x86_64-pc-windows-gnu if MSVC tooling is absent. Assets stay in ignored dist/; never publish them. Open http://127.0.0.1:8765/?hybrid=1, enable the Lab checkbox and explicitly select a route. The server binds loopback, serves only allowlisted static assets, denies external connections via CSP, and is not a public server. Stop it with Ctrl+C.

## Design and qualification

Pinned craft-dxf handles typed tag parsing and ASCII/binary serialization; exact engine reparse is required before returning bytes. R2000-R2018 listed revisions, ASCII text only, canonical binary envelope; reject trailing data, ambiguous binary EOF, malformed values, unsupported encoding and oversized inputs. Tag preservation is not a semantic validator. No preview or invented bounds/counts for rewrite routes. acadrust has separate experimental encode/decode routes; diagnostic summaries and bounded notes accompany output; reported skips/recovery/omissions or reverse writer diagnostics fail closed. Proxy substitutions remain unavailable at this version. Both remain explicitly unverified per file. Existing planar/inspection routes stay intact, including Q09-F01 common-header ownership fix (misplaced and duplicate owners rejected, reactor references accepted, missing-owner error contract preserved). CADCraft geometry replacement deferred because there is no demonstrated reduction in complexity without requalifying the existing planar invariants.

Existing request/result v2 and record v3 retained. Explicit hybrid UI opt-in, manual Lab selection, no fallback. Engine assets are loaded and hash-checked before source dispatch; offline conversion uses no network requests. CSP allows only self scripts and WASM compilation, connect-src none. One disposable worker, 15 s deadline, 2 MiB input, 8 MiB output, 24 MiB retained results, 200,000 craft tags and actual 256 MiB maximum WASM linear memory per engine (not total browser heap). No deployment, production manifest, or LibreDWG changes.

## Actual verification

See [hash-only evidence](hybrid-evidence.json). Windows Chrome 158.0.8127.108, ezdxf 1.4.4 and actual AutoCAD 2027 Core Console X.118.0.0. Both engines built with locked Rust dependencies and bindgen 0.2.130. Post-bindgen craft WASM 337,906 bytes, acadrust 5,738,770 bytes; exact SHA-256 and inspected memory sections in evidence. Bindgen warned about stripped target_features; actual browser instantiation passed, broader browser/device coverage not established.

18/18 hybrid cases passed plus four ownership regressions. Nine independent exact ordered typed tag comparisons, zero audit errors/fixes and matching synthetic fixture fields before and after AutoCAD import/export: four profiles ASCII to ASCII, four ASCII to binary, one independently written binary to ASCII. One experimental DWG encode/decode geometry fixture passed AutoCAD and separate DXF geometry checks; not a fresh distinct DWG decoder qualification. Five malformed/resource cases, actual worker termination/retry, explicit UI binary download and offline network checks passed. Existing Node contract tests 14/14; unchanged Q05 planar analytic/AutoCAD and Q07 layout/real mm/in readbacks passed. Existing Chrome UI suite passed including simulated timeout/cancellation and retry; expected connection-abort during worker teardown produced a server warning. Initial harness CRLF mismatch corrected by normalizing line framing only; the complete final run passed. Initial Q07 missing-owner error regression corrected without modifying the independent test. No new hosted CI run (avoid redundant broad DWG evaluation).

Reproduce:

    python -B experiments/cad-reuse/hybrid-test.py .local/hybrid-qa-new --browser chrome --dwg --acad "C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe"
    node --test experiments/converter-ui/operations.test.mjs experiments/converter-ui/dxf-inspect.test.mjs
    python -B experiments/converter-ui/test.py --browser chrome
    python -B experiments/qa/cad-q07/planar_regressions.py .local/hybrid-q07-new --acad "C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe"
    python -B experiments/qa/cad-q05/planar_qa.py .local/hybrid-q05-new --acad "C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe"

Use new evidence directories each run. The test harness and private server share the same asset allowlist. Prior complex CAD and distinct decoder blockers from REPORT.md remain in force. DXF revision, encoding, complex reference, adversarial binary, resource exhaustion and cross-browser qualification are incomplete; synthetic passing evidence is not universal compatibility. Retain independent acceptance gates unchanged.

## Attribution

Little Machines remains GPL-3.0 under the existing LICENSE. craft-dxf and craft-codepage originate from ArtCraft Team and craft-libs contributors, copyright 2026, MIT OR Apache-2.0: https://github.com/storytold/craft-libs/tree/dac0a27ac63fc7e77d78a94a0485466e6c3771a3 (upstream NOTICE, LICENSE-MIT, LICENSE-APACHE and ATTRIBUTION.md). Cargo.lock pins source and transitive package identities. acadrust 0.6.9 is MPL-2.0, registry archive SHA-256 a0dcab7f550953dff02252a0b941a47918142097d50071311135253f0c5fd84f; upstream identity and ACadSharp MIT attribution described in REPORT.md and upstream notices. No vendored source or public generated binary distribution in this change. Complete dependency/notice and release-license review remains a gate.

## Successor product preview

The isolated product-preview branch replaces Base64 asset delivery with bounded raw WASM through an asset-only loader worker. The historical AutoCAD evidence above remains unchanged; the hosted workflow runs portable browser/fixture checks without invoking proprietary software. See docs/ARCHITECTURE.md for the delivery boundary. Static product build and tests are under experiments/product-preview; no hosted publication or engine artifacts.
