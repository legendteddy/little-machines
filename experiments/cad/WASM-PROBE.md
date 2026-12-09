# M0 WASM probe — experimental branch

Candidate: @mlightcad/libredwg-web 0.9.10 (upstream package metadata reports GPL-3.0; distribution obligations and actual installed dependencies still require review). Local npm DNS failed again. A bounded GitHub Actions probe tests Node execution only. It is not deployment or a remote processing service; no private files, no credentials persisted, no schedule. Workflow restricted to this lab branch. No production capabilities added.

Public test fixture is retrieved at runtime from upstream commit 014fa3d19e0f0728400d27820d2322d057322050, test/test-data/2000/Line.dwg, verified against Git blob 72d554dad8d64089e37355bba2d1f63575ac7c52. The upstream Line.txt is an AutoCAD listing reporting the line coordinates used in validate_line.py. No binary fixture is redistributed in this repository. Check is limited to one line and rounded reference coordinates, not a manufacturing tolerance or broad fidelity proof. Synthetic DXF read smoke check uses five known entities.

Documentation: https://mlightcad.com/libredwg-web/docs/classes/libredwg.LibreDwg.html (dwg_write_dxf); upstream package and raw binding declarations at the pinned source commit. The raw declaration exposes dwg_write_dxf, dwg_read_file and dxf_read_file; no dwg_write_file was found. Reverse DWG export remains unproven, may need a separately built wrapper.

Run status: prepared; inspect workflow run and logs for actual evidence. No browser test, malformed-input test, DWG export test or production security validation yet.
