# R2000 DWG export experiment

The separate C export uses dxf_read_file and dwg_write_file. It requires an explicit R2000 source revision, checks the parsed source and target fields separately, rejects nonzero engine statuses and withholds output on failure. A genuine R2013 fixture and an input without a declared revision both return status 2 and zero output.

Node and offline strict-CSP Chromium exported a synthetic R2000 mm drawing with a line, circle, closed four-vertex lightweight polyline and circular arc. Chromium produced a 5,407-byte AC1015 DWG. A fresh LibreDWG worker read it back and ezdxf validated the resulting DXF. Independently, the stand-alone dwg2dxf tool from libdxfrw commit d68fb1ed937ad2a74a54f6208277ec10a1b031b0 decoded that browser-produced DWG. The resulting DXF had all four expected entities, layer assignments and mm units, with zero ezdxf audit errors or fixes. The independent workflow step is diagnostic, so use its geometry verdict in the logs to evaluate the result. [Actions run 48238174753](https://github.com/legendteddy/little-machines/actions/runs/48238174753)

This remains a fixture-specific Lab result. Other CAD application imports, richer geometry and semantics, larger drawings and untrusted-input security are open. The converter interface and capability registry have no callable DWG operation.
