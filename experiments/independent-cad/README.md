# Independent DWG decoder probe (M0)

A bounded native Linux test of LibreCAD/libdxfrw at d68fb1ed937ad2a74a54f6208277ec10a1b031b0 (upstream README: GPL-2.0-or-later, C++17, CMake >=3.28, DWG support experimental). This is a distinct decoder from LibreDWG, not an assumption of correctness. No application distribution, no browser-support claim, no private data.

The workflow fetches pinned source, compiles the native dwg2dxf CLI, then compares a simple LINE fixture against the existing independent coordinate check and the three paired multi-entity DWG/DXF references against the existing limited comparison script. Original drawings are never changed. Failures are retained individually; a successful diagnostic job is not an assertion of conversion fidelity. Source and fixtures are fetched only during CI. A finite timeout bounds compilation and each conversion. No deployment or recurring schedule.

Acceptance for this investigation: actual native execution, output parsing, comparison of geometry and semantics where covered, precise failure reporting. Unverified/missing fields and audit fixes remain release blockers. If this decoder disagrees with LibreDWG, seek an independent source oracle; do not automatically select whichever output looks better or copy reference geometry into user files.
