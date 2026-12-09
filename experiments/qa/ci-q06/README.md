# CAD-Q06 qualification infrastructure

Scope: M0 Lab only; no production registration or engine replacement. Baseline
`bb955d3dca65de80568960f47098bbc25f456aa7`; original comparator/native recipe
`6978ea5cc2d6e3b118f7888efdf76c45e28530ec`.

## Gate matrix

- Portable: Q01 27 tests, schema/profile regeneration and historical false-pass
  reproduction; Q03 14 tests and four independent operation fixtures; Q02
  12 simulation and three source trace tests; Q05 10 independent QA tests.
  A separate portable planar job runs the existing Q05 regression unchanged.
- Hosted native: standard ubuntu-24.04, exact current engine pin and Emscripten
  recipe, Playwright 1.57.0, ezdxf 1.4.4, distinct libdxfrw pinned to
  d68fb1ed937ad2a74a54f6208277ec10a1b031b0. Requires 13 strict-CSP browser
  runtime cases, independent browser DWG readback, four Q05 synthetic Node
  encoder/distinct-reader checks, and control/trace reproduction of status 4.
  A Node-generated DWG is not a browser result. If the current bridge/build
  differs from the immutable control, compile the original separately.
- Application: hosted job intentionally fails as BLOCKED because AutoCAD is not
  installed. The separate mandatory local executable gate must run against the
  exact clean committed tree, recording file identities, actual CAD completion
  evidence and exit status. No self-hosted runner is registered or presumed.
  Never interpret hosted portable/decoder success as application compatibility.
  To make the hosted application check pass requires coordinator-approved
  authenticated external evidence integration or an actual authorised runner.
- Native application compatibility remains blocked until exact native output
  bytes can be tested with the distinct decoder and real application using
  Q05 cad_import.py mandatory. Do not publish WASM, raw external drawings or
  their derivatives; no CI artifact upload. Synthetic Node outputs are not
  a substitute for actual browser outputs or comprehensive object fidelity.

## Local application gate (PowerShell, isolated environment)

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$commit = git rev-parse HEAD
& .local/venv/Scripts/python.exe experiments/qa/ci-q06/application-gate.py .local/application-check --commit $commit --acad 'C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe'
```

Q07 corrected the two scoped planar defects. The local gate now runs both Q05
and Q07 actual application checks, produces a commit/tree-bound evidence manifest,
and fails if any expected nonempty readback/log is missing. This unsigned local
record is not a hosted attestation. The native mandatory CLI still requires
actual same-byte DWG output and verified libdxfrw executable provenance.

## Runner coordination

Pushes to Q06 or the integration branch on relevant paths trigger bounded
portable and native jobs. No schedules, paid runners, or deployment. Native
workflow group `cad-native-serial`, cancel-in-progress false; use the same
group for any later coordinator-approved Q08 runner execution. GitHub may
replace a pending job with a newer pending job; do not queue competing pushes.
Q11 adds a one-task-branch bounded workflow using the Q08 prepared recipes and
the same serial group. Run only after the native group is idle. The current pin
and sole approved candidate remain distinct; the candidate stage requires prior
control/trace/containment/runtime evidence. Failed independent fidelity gates
remain failed, including when later diagnostic steps execute. No concurrent heavy native builds;
the owner/coordinator should arrange final integration ordering and run only
the final relevant tree. Native builds are serial within the job, two make
threads, bounded wall time. No caches or shared mutable installations.

Direct dependency versions preserved; resolved transitive versions are logged
rather than claimed fully locked. Historical independent CAD/wrapper experiments
remain diagnostic (their complex fixture failures are not qualification).
The historical hardened browser reverse oracle is now mandatory. CI job results
are not branch protection configuration; the coordinator owns integration and
release decisions. Keep CAD-01/03/04 and M1 blocked until evidence warrants
separate review. GPL-3.0 retained; no distributed binaries, external fixtures,
private drawings, telemetry or manufacturing tolerances.

## Q11 exact-byte handoff

`q11-runner.py` executes the prepared control, diagnostic and candidate in
fresh task-local directories. Raw runtime logs remain in ephemeral scratch;
public logs contain statuses, selected traces, hashes and measured Node/WASM
metrics. Browser total memory is not inferred. The portable workflow runs Q08
preparation and Q07 layout cases; the existing UI workflow runs Q07 browser
rejection. No automatic candidate adoption or release.

`q11-envelope.py` permits only the original synthetic input DXFs and actual
synthetic Node/browser DWGs, with a commit/tree/run-bound manifest and per-file
SHA-256/size, explicit missing cases, engine/recipe and decoder identities.
It seals the bundle using RSA-3072 recipient certificate and AES-256-GCM CMS.
The recipient DER SHA-256 is pinned in the script. The locally verified private
key never leaves the restricted owner workspace. Only the exact ciphertext
file may enter the public-repository artifact service (three-day retention).
No raw outputs, upstream drawings, engines, private logs or keys are uploaded.
Q09 must authenticate/decrypt locally, verify each manifest hash against the
actual bytes and CI run/commit, and perform independent readback and actual CAD
checks. Missing/decryption-failed evidence blocks qualification. The encrypted
bundle is an unverified diagnostic, not a deliverable or proof of compatibility.
