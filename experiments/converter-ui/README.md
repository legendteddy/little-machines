# Local CAD converter lab

Quick Convert handles one file. CAD Workspace accepts a batch with a target, status, cancel and retry controls per file. Smart Mode detects supported file signatures, and each Lab route requires explicit selection. The callable routes are a restricted planar ASCII DXF to SVG export and restricted SVG centreline reconstruction to R2000 DXF. DWG is recognised for discovery only.

Processing stays in the browser. The queue uses one disposable module worker and a 15-second deadline per conversion. Limits are 12 files, 2 MiB per source, 16 MiB across queued sources, 8 MiB per output or preview, and 24 MiB for retained results. Downloads and previews are generated locally. The optional version 2 processing record includes formats, byte counts, operation/version, runtime, settings, warnings and checks. Optional SHA-256 requires a secure context. Runtime readback checks cover the generated DXF revision, units and entity count and the generated SVG structure, viewport and shape count. The record leaves overall fidelity unverified.

For development, serve the experiments directory on a secure local origin with the strict CSP and asset routes in test.py, then open converter-ui/index.html. The integration harness starts its own server. With Node, Python, ezdxf 1.4.4, Playwright 1.57.0 and a corresponding installed browser, run from the repository root.

```sh
node --test experiments/converter-ui/operations.test.mjs
python experiments/converter-ui/test.py --browser chromium
```

The harness also supports chrome, msedge, firefox and webkit. Exact qualification results and outstanding gates are in the [implementation handover](../../docs/IMPLEMENTATION-HANDOVER.md).
