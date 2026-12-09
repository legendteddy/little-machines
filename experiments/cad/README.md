# M0 CAD fixture baseline

2026-12-09. Disposable experiment, not a shipped conversion capability.

Environment observed: Node v22.16.0, npm 10.9.2, ezdxf 1.4.4. No dwg2dxf executable found. npm view @mlightcad/libredwg-web version license dist.unpackedSize --fetch-retries=0 --fetch-timeout=5000 failed with EAI_AGAIN (DNS lookup of registry.npmjs.org). The engine was not installed or executed. Package version and transitive licence audit remain unresolved. Upstream documentation indicates DWG/DXF reading and write-enabled builds; this is not proof of conversion fidelity.

Reproduce in a Python environment with ezdxf==1.4.4 (development-only dependency; run Python without -O):
```sh
python experiments/cad/cad_fixture.py reference.dxf --generate
python experiments/cad/cad_fixture.py reference.dxf
```

Actual local result: status pass, DXF AC1027, mm, five modelspace entities, 600 x 400 mm closed rectangular profile, zero audit errors and fixes. Two 5 mm diameter drilling circles, one groove line and one reference arc checked against synthetic known coordinates. Generated reference using ezdxf and read it back using ezdxf. This is a baseline self-check, not independent validation of another conversion engine.

Negative test executed locally: read reference with ezdxf, change first CIRCLE radius from 2.5 to 3 mm, save to a separate changed.dxf, then run fixture checker against changed.dxf. It rejected the changed file with AssertionError: Drilling geometry differs.

Only fixture-specific exact checks; no manufacturing tolerance established, no general CAD fidelity guarantees. No private inputs. Next: install pinned WASM candidate in a network-enabled authorised environment, perform separate Node/browser conversion tests using reference fixtures, then verify output with ezdxf and an independent DWG reader as applicable. Consider bounded CI if local package access remains unavailable. No deployment or Codex required at this stage.

Upstream references: https://github.com/mlightcad/libredwg-web and https://github.com/LibreDWG/libredwg/security/advisories
