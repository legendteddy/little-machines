# PDF engine feasibility, not a release candidate

Based on product preview checkpoint `32cd0274a5aa3c49c6522ceba16080a28440657d`. This test harness has no arbitrary document input and is never packaged by the release builder. It does not modify the release request or public runtime.

## Engine observations

- [QPDF 12.4.3](https://qpdf.readthedocs.io/en/stable/cli.html#page-selection) can copy pages into a fresh catalog in the requested order without rendering them. Its browser WASM probe uses the two hash-checked core files from WASM Zoo 0.1.2, not the upstream browser wrapper (which creates a blob worker and fetches its WASM from the document window). Core, loader, and worker policies all work without JS eval. The widest tested download was 9,691 bytes. The 2,200,791-byte WASM and 63,423-byte glue are probe sizes, not product performance.
- [pdf-lib 1.17.1](https://pdf-lib.js.org/) is a smaller MIT page copier (525,099 bytes for the pinned minified browser bundle). Its JavaScript parser does not give this project a fixed Wasm linear-memory ceiling, and selecting it would require qualifying independent parser/resource controls before rendering or copying untrusted inputs.
- [PDF.js 6.5.438](https://mozilla.github.io/pdf.js/) is an Apache-2.0 PDF reader/renderer, not a page-copying substitute. The minified main and worker files total 1,746,199 bytes before image, font or CMap assets. Evaluate small bounded, on-demand thumbnails separately; never put untrusted PDFs in active browser embeds or add a network exception for a document processor.
- QPDF copy is the leading candidate. The tested build permits up to 512 MiB of linear memory, which is **not** a suitable small-device budget. Use a reproducibly rebuilt, smaller maximum with measured limits, pinned source, build scripts and retained notices. Also account separately for JS/MEMFS allocations, stream decoding, structural inspection, result size and browser rendering. A dedicated Worker reduces visible blocking but does not establish resource containment.
- The packaged probe identifies QPDF 12.4.3 (Apache-2.0), Emscripten 6.0.8 with zlib 1.3.2 and IJG libjpeg 9f, and the MIT distribution wrapper. No binary or font is committed in this experiment. A product build needs exact source, rebuild recipes, actual upstream notices, corresponding-source verification and review of every additional dependent asset. AGPL MuPDF is used only by an independent hosted test, not shipped in the application.

The Chromium 143 probe downloaded extraction and merge outputs. Strict pypdf independently verified the page counts. MuPDF checked the page order, PDF box coordinates, rotation, extracted text, image/font counts and byte-identical RGBA rendering at 72 dpi against the original pages (two producers; embedded Chinese glyphs, vector and transparent shape, mixed sizes and one scan-like bitmap). The sample worker's self-fetch was blocked even though the test harness could fetch its known synthetic fixtures. A font fallback is not a valid CJK embedding test; use Noto Sans CJK in the hosted job. Linux Chromium lab totals were 72 and 69 ms for extraction and merging of two small sources, not a throughput/peak-memory benchmark.

## Remaining before product qualification

Bound source count/bytes, individual streams and image pixel cost, parser errors/nesting/object count, page count, total output, and buffer growth; reject malformed, encrypted, signed and interactive inputs. Inspect all reachable objects and fail if copying would drop document-level meaning, including outline destinations, annotations, links, labels, forms, optional content and tagged logical structure. Disclose removal of ordinary document properties, not important page resources. Do not enable preview before successful admission and safety checks. Keep the existing converter and deployment gates intact.

## Isolated workflow prototype

The unpublished prototype accepts local files via the real browser picker. It supports extraction ranges, merge order via keyboard-operable buttons, output page count and bounded geometry review. It refuses documents with unapproved catalog features, annotated/interactive content, encryption, external streams, unsupported filters, excessive geometry or image resources. It discloses ordinary document-property omission before output. QPDF parses without repair and copies into a new catalog, then a second structure pass checks the downloaded document's geometry/count/order. Independent fixture comparisons are necessary to verify the identity of pages with equal geometry. Known limits are conservative and not yet a complete allowlist for all streams and page features.

The exact-source build passed in [hosted run 48537582969](https://github.com/legendteddy/little-machines/actions/runs/48537582969), with 16 MiB initial / 96 MiB maximum declared Wasm linear memory. The separate five-browser experiment in the same run exercised the 512 MiB vendor probe, **not** the capped workflow. The combined workflow now rebuilds and hashes the capped engine before testing it. Combined JS + Wasm core size is 2,264,214 bytes. The experimental profile permits up to 6 sources, 4 MiB per file, 8 MiB aggregate and result, 100 pages, 4 MiB structural index, and a 12-second worker job deadline. Peak process memory has not been established; Wasm linear memory does not include copies in JS, MEMFS, or rendering.

PDF.js 6.5.438 modern build failed on Chromium 143 because `getOrInsertComputed` was unavailable. The 1,865,360-byte legacy pair rendered a 227 × 360 thumbnail of one rotated synthetic page under a no-network worker policy in 182 ms, but reported a missing standard-font data warning. This is renderer feasibility, not an approved thumbnail path. The first prototype exposed geometry only. The current isolated experiment also has a one-page preview, described below. Keep untrusted PDF thumbnail rendering gated until decoding, intermediate surfaces, fonts, browser compatibility and deadline cleanup are qualified. Do not treat the size of a final thumbnail canvas as a bound on decoder cost.

The Chinese glyph issue is reproducible without changing the application: identical Chromium DOM text `中文頁面 工程` showed boxes with a font configuration containing only DejaVu and showed all six characters when system Noto Sans CJK was made available. Chromium reported Noto Sans CJK for the six ideographs. Also verified embedded CJK text and RGBA in the PDF fixture independently. This supports fixing hosted screenshot font coverage rather than adding a product font. It does not prove what fonts were installed during every historical capture.

### Qualification boundary

[Hosted prototype run 48538153172](https://github.com/legendteddy/little-machines/actions/runs/48538153172) rebuilt the exact 96 MiB cap engine; Chromium 143, Chrome 159, Edge 158, Firefox 144 and Playwright WebKit 26 each independently verified extraction and merge downloads, annotation rejection, input limit, cancellation/retry, keyboard reorder and asset-only network requests. Small fixed-engine synthetic smoke totals were 64–111 ms for extraction and 66–99 ms for merging. Playwright WebKit is not actual Safari. Full browser product Canvas glyph and accessibility compatibility still need a user workflow review.

An additional local Chromium test used a 4,110,212-byte, uncompressed 1,170 × 1,170 RGB bitmap fixture. Independently rendered pixels matched the downloaded output; review took 246 ms, conversion 327 ms, longest observed gap on a 10 ms UI timer 25 ms. That local run used the vendor comparison binary, not the capped hosted binary, and is not evidence about peak process memory.

As an alternative renderer, the MIT `@hyzyla/pdfium` 3.0.1 wrapper produced a 135 × 215 RGBA result from the rotated fixture under Node in 65 ms. Its packaged binary alone is 5,298,237 bytes and declares a 2 GiB linear-memory maximum (17 MiB initial). A smaller cap, broader runtime and complete upstream notices would require different build evidence; it is not adopted. PDF.js legacy also rendered the synthetic page inside a single disposable module worker with bounded OffscreenCanvas allocations, 36 ms after bytes arrived in Chromium. Both are isolated render probes. Neither qualifies decoding arbitrary user PDFs. The preferred next proof is to bound decoded source streams before passing a single normalized page to a no-network thumbnail worker, then validate glyph fidelity and cancellation across browsers. Keep the original QPDF output path independent of preview normalization.

The existing converter assets, source packaging, deployment workflow and release request are unchanged on this branch. This isolates the prior regression gates, not evidence that an integrated PDF feature passes those gates. Before requesting a deployment, add actual integrated extraction/merge download comparisons to the protected verification workflow and require exact PDF JS/Wasm/worker and corresponding-source bytes, while retaining every existing gate.

### One-page preview experiment

A separate, on-demand path normalizes only the first chosen output page in QPDF. The derived PDF is capped at 2 MiB during writes, and a second QPDF inspection rejects remaining stream filters and images over a one-million-pixel aggregate budget. The original loss-preserving output path does not use this normalized derivative. A separate no-network PDF.js legacy worker disables annotations, XFA, eval, external resource retrieval and font injection, then renders at a maximum edge of 360 px. OffscreenCanvas allocations through the supplied factory have a one-million-pixel single surface and two-million-pixel live aggregate ceiling; source images and font processing still need broader qualification. The two hash-checked PDF.js assets, 1,865,360 bytes together, load only if the preview button is selected. Peak process memory remains unmeasured. Failure to preview does not change the conversion or substitute different output.


The opt-in local integration assembles the standard converter and adds its PDF Pages link and return navigation without adding PDF assets to the default build. Test via the exact CSP rules on loopback, never a plain static server. It deliberately does not prepare the third-party corresponding-source bundle or opt in to the protected publication workflow. The hosted job exercises both the independent engine/prototype path and the real built link, and verifies no PDF asset requests before selecting it.

A [read-only gate draft](verify-assets.py) checks exact served PDF asset bytes, canonical origin, critical CSP directives, WASM MIME, and agreed corresponding-source archive bytes/CRC. Loopback exercises actual policies and allows testing before the source archives exist. Outside loopback it fails closed without source archives. A reviewed source inventory and exact archive contents are still required before attaching this gate to the protected workflow.

Pinned renderer source is [Mozilla PDF.js v6.5.438](https://github.com/mozilla/pdf.js/tree/0a4153349dc473ba950fc17941c5ca7eda43c1de) and the two served minified legacy files are from the hash-checked registry tarball (Apache-2.0). QPDF's official v12.4.3 source and the exact Emscripten, zlib and IJG source revisions and checksums are listed in `build-capped.sh`. Neither the PDF.js auxiliary font/CMap/worker-Wasm assets nor the PDFium or PyMuPDF dependencies are shipped by this local integration. Before release, retain the exact upstream licence/notice texts, rebuild inputs, relevant bundled-native attribution, and complete matching source alongside the project GPL source; verify the resulting manifest and archives separately from asset hashes.

## Verified integrated checkpoint

Runtime candidate `bdf8eee08f1a33ba697f106a3de914e669af5a2d` passed [hosted run 48539581339](https://github.com/legendteddy/little-machines/actions/runs/48539581339). Each browser passed both actual download routes, the offscreen thumbnail check, annotation/size/structural-index rejection, reorder, cancellation/retry and asset-only request checks. Independent pypdf and MuPDF comparisons verified the fixture pages. The separate Chromium test exercised the opt-in built converter link, return link, download and lazy loading. No deployment occurred.

| Browser | Version | Extract / merge, synthetic smoke ms |
| --- | --- | ---: |
| chromium | 143.0.7499.4 | 61 / 63 |
| chrome | 159.0.8154.58 | 70 / 62 |
| edge | 158.0.4370.61 | 84 / 68 |
| firefox | 144.0.2 | 148 / 94 |
| webkit | 26.0 | 79 / 75 |

At this checkpoint the asset/source gate was loopback-only. The later qualified and protected public release is recorded below. No actual Safari or physical-device qualification is claimed.

## Unpublished release candidate

- Exact candidate: `c87dc88aea5b9907258e7c81a576919125a893b5`. Hosted runtime: `735bf3561d1d07e1d06cb492f4399fdcad314b8a`. [Full integrated regression](https://github.com/legendteddy/little-machines/actions/runs/48542176156) passed all existing hybrid/planar CAD, raster, CSV/TSV/JSON, XLSX export/import and PDF checks. The final delta is packaging/audit only; no served runtime code changed. The 96 MiB QPDF build and PDF.js pin were verified byte-for-byte against the final local candidate and the exact source-plus-notices packaging verified independently. The source verification rejected a mismatched revision and tampered notices.
- [Hosted captures and measurements](https://github.com/legendteddy/little-machines/actions/runs/48542176156/artifacts/16406005247) at 1280, 768 and 390 px. Native keyboard reorder, independent downloads and error recovery passed. Scoped axe gave 28 passes, no violations at each width in the final loopback check; not an accessibility certification.
- pypdf and MuPDF independently compared actual downloads to source pages: order, dimensions, media/crop boxes, rotation, searchable CJK and Latin text, font/image counts and pixel equality for tested outputs. Fixtures include ReportLab, PyMuPDF and Chromium printing, mixed geometry and JPEG scans. Chromium may emit an orphan page index in untagged output; support is limited to nonnegative integer page indices without a structure tree, not tagged PDFs. Bookmarks, attachments, page labels, annotated, encrypted and malformed files were refused without output. More local checks also rejected tagged PDFs, links and form/signature fields and preserved a JPEG scan when its thumbnail exceeded the preview limits.
- Hosted inputs just below/at 4 MiB per file and 8 MiB aggregate passed, with above-boundary cases refused. 99 and 100 page sources passed; 101 refused. Near-limit jobs downloaded in 394–418 ms. The observed longest 10 ms timer gap was 23 ms under those tests. Sampled Linux Chromium-process proportional set size was 235.1 MiB idle, 344.0 MiB maximum observed, and 187.5 MiB after the tested context closed. These are process measurements, not a hard browser peak. QPDF's 96 MiB cap applies only to a Wasm instance; total memory includes JS, rendering and the browser processes. Four repeat jobs and picker reset were exercised. No document network requests were observed.
- Source-map audit found the npm `core-js` runtime embedded in the PDF.js legacy files. The final candidate verifies core-js 3.51.0 against the PDF.js lockfile and packages its exact MIT source and notice. Corresponding source includes QPDF, Emscripten and native ports, the PDF.js build/source inputs and the project's exact preferred-form sources and scripts. Non-build PDF.js PDF fixtures are excluded from its curated corresponding-source archive. The protected workflow has strict origin, manifest, source and actual download checks behind the exact one-file approval request and explicit PDF opt-in. It was not executed against public Pages. The predeployment tests qualify only this bounded static-PDF profile; no actual Safari, physical-device or arbitrary-PDF compatibility claims.

| Linux browser | Exact tested version | Small-fixture extract / merge (ms) |
| --- | --- | ---: |
| chromium | 143.0.7499.4 | 90 / 82 |
| chrome | 159.0.8154.58 | 97 / 94 |
| edge | 158.0.4370.61 | 102 / 89 |
| firefox | 144.0.2 | 208 / 133 |
| webkit | 26.0 | 95 / 88 |

This qualification preceded owner approval and publication. Future deployments still require separate approval and live HTTPS validation.

## Public release status

The public development preview now serves the qualified PDF extract/merge workflow. See the [verified deployment, exact revision and live qualification evidence](../../docs/IMPLEMENTATION-HANDOVER.md#pdf-utilities-verified-public-preview). The feasibility and candidate sections above are historical records; the sandbox probe is not the published product.
