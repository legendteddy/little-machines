# Narrow WebAssembly CAD bridge

This experiment builds the LibreDWG fork at commit 014fa3d19e0f0728400d27820d2322d057322050 with Emscripten 6.0.0 and emsdk commit d223ae73c6998296e3ab27cf81dc2c2c9fd383de. The narrow C bridge uses fixed in-memory paths, rejects nonzero library read/write statuses and compiles without Embind or dynamic JavaScript execution. The browser harness uses a disposable worker, a 2 MiB input limit and a 16 MiB return limit. WASM linear memory starts at 64 MiB and can grow to 256 MiB. Those limits and the logged heap size apply to linear memory. Browser process memory still needs measurement.

The simple public DWG fixture passed Node and strict-CSP Chromium checks with independent ezdxf validation of the DXF. Three complex forward fixtures still return DWG_ERR_UNHANDLEDCLASS and produce zero output. The browser [reverse experiment](REVERSE.md) uses a separate entry point. See the [implementation handover](../../docs/IMPLEMENTATION-HANDOVER.md) for the exact run evidence and outstanding security, compatibility and licensing work.

The bounded branch-specific GitHub workflow builds and tests on a standard runner. The build and test products stay on the runner.
