# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic fit-point interpolation experiment; not a DWG spline oracle."""
import json
import math
import ezdxf
from ezdxf.math import Vec3, global_bspline_interpolation
from ezdxf.math.parametrize import create_t_vector

def main():
    # Original synthetic, deliberately nonuniform fit-point spacing.
    pts = [Vec3(p) for p in [(0,0,0),(1,2,0),(7,3,0),(8,0,0),(15,1,0)]]
    curves = {}
    residuals = {}
    for method in ("uniform", "chord", "centripetal"):
        curve = global_bspline_interpolation(pts, degree=3, method=method)
        params = list(create_t_vector(pts, method))
        assert len(params) == len(pts)
        error = max(curve.point(t * curve.max_t).distance(p) for t,p in zip(params,pts))
        assert math.isfinite(error) and error < 1e-8, (method, error)
        curves[method] = curve
        residuals[method] = error
    differences = {}
    for left,right in [("uniform","chord"),("chord","centripetal")]:
        a,b = curves[left],curves[right]
        difference = max(a.point(i*a.max_t/2048).distance(b.point(i*b.max_t/2048))
                         for i in range(2049))
        assert math.isfinite(difference) and difference > 0.01
        differences[left+"-vs-"+right] = difference
    print(json.dumps({"kind":"synthetic-interpolation-proxy","ezdxf":ezdxf.__version__,
                      "fit_point_residuals":residuals, "corresponding_parameter_differences":differences,
                      "sample_count":2049, "drawing_units":"synthetic; no manufacturing tolerance",
                      "caveat":"Not actual LibreDWG reconstruction or a Hausdorff-distance test."}))

if __name__ == "__main__":
    main()
