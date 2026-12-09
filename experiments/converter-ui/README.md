# Local CAD converter lab (CAD-Q03 contract)

M0 Lab only. Quick Convert handles one file; CAD Workspace accepts a batch with per-file target, status, cancel and retry. Smart Mode detects content but has no automatic Lab routes. Explicit Lab opt-in and manual operation selection are required. DWG remains discovery-only. The root production manifest is unchanged.

## Supported operation profiles

| Operation ID | Input profile | Output | Loss |
| --- | --- | --- | --- |
| dxf-svg | ASCII AC1015, AC1018, AC1021, AC1024, AC1027, AC1032; mm/in; narrow planar model-space LINE, CIRCLE, ARC, LWPOLYLINE subset; consistent layout ownership and empty paper layouts required | Generated SVG centrelines | Lossy |
| svg-dxf | Restricted ASCII XML SVG subset, explicit mm/in dimensions, uniform viewBox, line/circle/unrounded rectangle/polygon/polyline/absolute M L A Z circular paths; no arbitrary transforms or scripts | R2000 AC1015 ASCII DXF, mm, lower-left viewport coordinates | Reconstructive |
| dxf-inspect | Bounded ASCII DXF group envelope and top-level ENTITIES records; same listed revision headers, missing revision explicitly unknown; unsupported declared revision rejects | JSON metadata (schema 1) | Extractive |

Accepted revision headers are not evidence of full version compatibility. DXF inspection reports the revision, raw INSUNITS code, recognised mm/in units or null, section names, counts by record type, types outside the planar conversion subset, unrecognised sections and warnings. Missing metadata is null; units other than 1/4 are unknown, never inferred. Requires ENTITIES and complete section/EOF envelope; a valid empty ENTITIES section is allowed. Does not validate geometry of arbitrary entities, expand blocks, classify model/paper layouts, check visibility, validate all header values or object graphs. Counts include top-level sequence/control records, so are not a complete drawing entity census. No inspection preview; JSON download only. Binary/non-ASCII DXF and malformed envelopes reject.

## Versioned JavaScript interface

Import from operations.mjs; Node and browser module worker use the same operation code. Registry entries in operations export stable IDs, operation schema version 2, accepted profiles, runtime, maturity, loss, resource policy and exact source blob identities. routesFor(format, runtime, {includeLab:true}) is discovery only; false/default yields no Lab operations. The browser uses a single-use worker. The root production manifest is not a registry for these experiments.

Request (all fields required, no extra fields; raw ArrayBuffer, not a filename or URL):

    {
      schemaVersion: 2,
      operation: "dxf-svg" | "svg-dxf" | "dxf-inspect",
      bytes: ArrayBuffer,
      includeLab: true,
      checksum: boolean
    }

Call await runOperation(request, "node" | "browser-worker", {signal}) where the third argument is optional and signal is an AbortSignal for direct callers. No network or filesystem access by this module. On success:

    {
      schemaVersion: 2, format: "svg" | "dxf" | "json",
      mime: "image/svg+xml" | "application/dxf" | "application/json",
      output: Uint8Array, preview: Uint8Array | null,
      bounds: [minX,minY,maxX,maxY] | null,
      entityCount: integer,
      record: ProcessingRecordV3
    }

SVG output and preview share one Uint8Array. DXF output has a separate generated SVG preview; bounds are DXF mm. Forward SVG bounds are source drawing units; inspection has null bounds/preview and entityCount means top-level records. validateResult(result, request, expectedInputBytes, runtime) checks the response envelope, route and evidence, and rechecks generated preview structure. Worker response is {result} or {error, record}. Invalid response envelopes or checks withhold the output; no fallback route.

ProcessingRecordV3: schemaVersion 3 (breaking change from baseline record version 2), outcome "success", operation, operationSchemaVersion 2, engine, build (exact Git source blob IDs of applicable engines/validator/inspector plus adapter, worker, UI; worker/UI source provenance is included even on Node), runtime, maturity "lab", loss, settings {checksum,target}, input/output {format,bytes,sha256?}, elapsedMs, validation {status:"unverified",checks,coverage,evidence}, details (route-specific engine/inspection report). The evidence object has inspectionEnvelope, dxfReadback and svgStructure keys, each null if not applicable; non-null evidence identifies performed checks, counts, revision/units, bounds/viewport or viewBox/physical scale and whether non-arc extents were checked. These are invariant checks, not independent per-file equivalence. Hashes are optional and require crypto.subtle (secure browser context); they identify bytes, not correctness.

runOperation rejects on errors; problem(error) returns {category,code,message} with enumerated categories (resource, unsupported, invalid-input, validation, runtime, internal, cancelled). Use failureRecord(request,runtime,error,{phase,inputBytes,elapsedMs}) to create a version 3 failure record; validateFailureRecord checks it for a known operation. The browser produces one downloadable local failure record for operation failure, validation failure, deadline or cancellation; retries clear old results/records. Unknown requests may have null route/build identity. Failure record outcome is "failure", output null, input expectedFormat/bytes/sha256:null (hash unavailable), phase, structured error, validation status failed, empty checks and null evidence (no successful evidence retained). This does not claim every check was attempted. Intake items never submitted to an operation do not have processing records. No source names/paths or raw exceptions in normal operation diagnostics. Records are not persisted or transmitted by the app.

## Validation and resource policy

Shared generated-only SVG validator is an inert parser, exact generator root/group/attribute ordering and SVG namespace, no arbitrary XML, child namespaces, event handlers, styles, external references, comments, text or scripts. Accepts only finite bounded circles and explicit absolute M/L/A/Z paths with circular arc grammar, flags, radius/chord checks, viewport/physical scale/stroke checks, shape count, geometry containment including circular cardinal extrema and non-arc extent agreement with reported bounds. It runs in Node and worker, and UI rechecks the preview before creating Blob URLs. Only validated generated bytes are rendered as an img (not inserted as SVG DOM). It is deliberately not a general SVG sanitizer. Arc extrema are checked for containment, not complete source/target equality. Floating-point allowances are numerical, not manufacturing tolerances.

DXF output is independently parsed by the metadata inspector and existing separate forward reader: R2000, mm, count and allowed output record types, matching per-type counts, supported planar numeric geometry, finite ordered bounds within declared physical SVG viewport, generated preview structural/numeric checks. Reject invalid, nonfinite, degenerate, or out-of-viewport output, including mutations that preserve revision/units/count. A within-viewport geometric substitution can still escape invariants; independent per-file geometry equivalence remains unverified. Independent synthetic readback tests use ezdxf and analytic expectations, not a general same-engine round trip.

Browser budgets: 12 files, 2 MiB per input, 16 MiB queued sources, 8 MiB per output or preview, 24 MiB retained successful results including records, one disposable worker, 15 s per file including read/worker/result acceptance. On cancellation/deadline terminate worker, abort FileReader where active, revoke old result URLs, ignore stale callbacks and retry in fresh worker. Small failure records bounded by queue count. Inspector caps 200,000 group pairs, 64 sections and 10,000 ENTITIES records; generated preview caps 10,000 shapes and 10,000 path segments per shape. Output size is checked after engine creation (not a heap cap); engine-specific limits still apply, including readback bounds. These additional conservative limits can reject previously accepted very large/complex files. No automatic fallback. Main-thread acceptance is synchronous and not preemptible; deadline checks discard late output before/after acceptance. Direct Node parser is synchronous and not time/memory-isolated; AbortSignal is checked before/after parse and after hashing, not mid-parser. An integrating caller must supply an isolated process/worker deadline for hard cancellation. No measured peak memory/device guarantee or manufacturing tolerance.

No runtime dependencies added. No native route, native pin change, production registry change, telemetry, upload, persistence, licence change or deployment.

## Reproduce qualification

Use Node, Python, ezdxf==1.4.4, playwright==1.57.0 and corresponding installed browsers. On Windows the task used a dedicated venv; commands below use python from your isolated environment. Run from repository root except planar suites, whose relative imports require their respective working directories.

    node --test experiments/converter-ui/operations.test.mjs experiments/converter-ui/dxf-inspect.test.mjs
    python experiments/converter-ui/qa-q03/fixture-readback.py
    python experiments/converter-ui/test.py --browser chromium
    python experiments/converter-ui/test.py --browser chrome
    python experiments/converter-ui/test.py --browser msedge
    python experiments/converter-ui/test.py --browser firefox
    python experiments/converter-ui/test.py --browser webkit

    cd experiments/dxf-svg
    python test.py
    python browser-test.py
    cd ../svg-dxf
    python test.py
    python browser-test.py
    python roundtrip.py

The integration harness starts its own loopback server with the existing strict CSP and explicit asset allowlist. It verifies local downloads, hashes, independent readback, inspection, failure records, limits, keyboard/mobile layout, cancellation/retry and simulated stale callbacks, timeout and restricted network. WebKit is not native Safari. Exact local evidence is in qa-q03/REPORT.md; existing baseline CI was not re-run on this task branch. Coordinator Q06 must include the new inspection suite and independent fixture script in its integration gate. Regenerate qa-q03/build-identity.mjs source blob IDs after changes to operations.mjs, worker.mjs or app.mjs, and update engine/validator/inspector blob IDs when those files change. Node contract tests check these against git hash-object.

## CAD-Q07 compatibility correction

SVG to DXF now writes complete tested R2000 standard document scaffolding and explicit model-space owners. DXF to SVG checks the block/layout ownership graph before exporting and rejects active/nonactive paper geometry and unsupported block definitions. Missing or ambiguous graph information fails closed. The unchanged independent Q05 harness and additional real AutoCAD 2027 mm/in fixtures pass; this does not upgrade overall validation from unverified or authorise release. Request/result v2 and record v3, manual Lab selection, CSP and local-only processing remain unchanged. See ../qa/cad-q07/REPORT.md for evidence and limitations.

## Hybrid CAD Lab (isolated opt-in)

See [Hybrid CAD Lab](../cad-reuse/HYBRID-LAB.md) for local-only pinned craft-dxf and experimental acadrust worker routes, build/run instructions, verification and remaining limitations. Existing planar routes and release policy are unchanged.
