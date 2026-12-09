# CAD evidence index

This is an evidence index, not an active assignment or live status document. The [coordination register](https://github.com/legendteddy/little-machines/blob/coordination/chatgpt-review/docs/MULTI-AGENT-REGISTER.md) is authoritative for current qualification status, exact integrated commit, acceptance verdicts and open blockers. Read only the evidence relevant to the assigned work.

| Evidence | Location |
| --- | --- |
| Original CAD foundation milestone | [Immutable handover](https://github.com/legendteddy/little-machines/blob/bb955d3dca65de80568960f47098bbc25f456aa7/docs/IMPLEMENTATION-HANDOVER.md) |
| Earlier feasibility research and failed experiments | [Immutable experiment history](https://github.com/legendteddy/little-machines/blob/bb955d3dca65de80568960f47098bbc25f456aa7/docs/FEASIBILITY.md) |
| Independent foundation review (CAD-01–08) | [Original review](https://github.com/legendteddy/little-machines/blob/682c6a1f57f26bef7394ce273749399167b6b4df/docs/CAD-FOUNDATION-REVIEW.md) |
| Q01 comparator and evidence | [Report](../experiments/cad/qa-q01/REPORT.md) |
| Q02 native diagnostics | [Report](../experiments/hardened-cad/qa-q02/REPORT.md) |
| Q03 operation contracts and inspection | [Report](../experiments/converter-ui/qa-q03/REPORT.md) |
| Q04 security and licensing | [Report](agent-reports/CAD-Q04.md) |
| Q05 independent compatibility QA | [Report](../experiments/qa/cad-q05/REPORT.md) |

All source reports, fixture identities, test commands, known limitations and historical CI links remain preserved. Inspect actual code, current test outcomes and original CI logs before relying on historical claims. No evidence index or prior handover authorises additional work, deployment or promotion.

## Public development preview

The [Little Machines development preview](https://little-machines-651.pages.dev/) was verified on 2026-12-09. The deployed source is [`005354aac8418ac8b6885d9f1cc43b88d2e17fc5`](https://github.com/legendteddy/little-machines/commit/005354aac8418ac8b6885d9f1cc43b88d2e17fc5), the one-file approval commit for candidate `f2f7d715516ac83188f547069c11a60be99506ae`. The [original checkpoint run](https://github.com/legendteddy/little-machines/actions/runs/48316605494), [candidate run](https://github.com/legendteddy/little-machines/actions/runs/48320423275) and [exact-candidate deployment and live verification](https://github.com/legendteddy/little-machines/actions/runs/48321236758) passed. The candidate update sets a descriptive HTTP user agent for the live verifier after Cloudflare rejected Python's default identifier with error 1010.

- The [licence and corresponding-source page](https://little-machines-651.pages.dev/licenses/) serves the exact project source, the locked dependency inventory and the notices. The build packaged 59 locked packages, including 57 unmodified registry packages and two Git crates. The served build-source notice identifies the deployed approval commit.
- The hosted Chromium 143.0.7499.4 test compared live response CSP, `X-Content-Type-Options`, content types and bytes with the assembled site. Both WASM files matched their expected SHA-256 hashes. A deliberately modified Craft WASM response was rejected before input processing, and retry with the genuine bytes succeeded. The test also checked the missing-asset response and observed zero external requests.
- Synthetic live checks exercised DXF to SVG with a rendered geometry preview and ASCII DXF to binary DXF with independent ezdxf readback. The [live screenshot artifact](https://github.com/legendteddy/little-machines/actions/runs/48321236758/artifacts/16293794185) contains full-page captures at desktop (1280 × 900), tablet (768 × 1024) and mobile (390 × 844) viewports. GitHub retains the artifact for seven days.
- The [credential-free browser matrix](https://github.com/legendteddy/little-machines/actions/runs/48322270775) pinned the same deployed source and passed in Chrome 158.0.8127.88, Edge 158.0.4370.45, Firefox 144.0.2 and Playwright WebKit 26.0 on Linux. Each browser opened the native picker using Enter, downloaded planar SVG and DXF inspection JSON, reconstructed a centreline SVG as DXF, and completed an experimental R2000 DXF–DWG–DXF round trip with independent geometry readback. Apple Safari and physical mobile and tablet devices remain untested.
- The scoped axe audit reported zero violations in the tested screens and left colour contrast for manual review. The routes remain laboratory capabilities. Production and CNC fidelity require separate qualification.

### Refinement deployment follow-up (2026-12-10)

The sample/queue improvement candidate `fef5c81871df0e7ba2a68ed43f2023a8e6473c7c` passed [hosted verification](https://github.com/legendteddy/little-machines/actions/runs/48325533846). The [deployment run](https://github.com/legendteddy/little-machines/actions/runs/48415640817) successfully uploaded `8f64c3e517d35df1bd335dbfba5e8ee07a5f2fb5`, but failed post-upload byte verification at `/converter/` after matching the checked WASM hashes and response policies. The mismatch's cause is unconfirmed; this upload is not accepted as a verified public revision. The original verified deployment record remains above. The next candidate adds bounded complete-sweep retries with mismatch diagnostics, without relaxing acceptance or changing hosting infrastructure.

The drawing viewer checkpoint `c8825da488ef679f049c73f93e0f53b6e2b9229b` passed [hosted qualification](https://github.com/legendteddy/little-machines/actions/runs/48417246240). [Protected deployment and live verification](https://github.com/legendteddy/little-machines/actions/runs/48418105075) passed for `440e5d310000571619fc457972c8b693466f6710`. The first actual live byte sweep passed (retry lines earlier in the log are policy self-tests). The prior `8f64c3e` canonical HTML subsequently matched its exact build bytes; the original one-off mismatch did not preserve its received bytes or cache headers, so its cause cannot be assigned conclusively. The gate still requires an exact complete sweep and fails immediately on response-policy mismatches. See the [actual desktop, tablet and mobile screenshots](https://github.com/legendteddy/little-machines/actions/runs/48418105075/artifacts/16341593282). The scoped axe review reported no violations and left colour contrast for manual review.
