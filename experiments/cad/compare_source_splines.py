"""Compare engine DWG read path with DXF output and separate reference."""
import json
import math
import sys
import ezdxf

def points(xs):
    return [tuple(float(p[k]) for k in ('x','y','z')) if isinstance(p,dict) else tuple(map(float,p)) for p in xs]

def diff(a,b):
    if len(a)!=len(b): return {'counts':[len(a),len(b)],'match':False}
    d=max((abs(float(x)-float(y)) for x,y in zip(a,b)),default=0.0)
    return {'max_abs_difference':d,'match':math.isfinite(d) and d<=1e-6}

def flatten(xs):
    return [v for p in xs for v in p]

source=json.load(open(sys.argv[1]))
reference=ezdxf.readfile(sys.argv[2])
converted=ezdxf.readfile(sys.argv[3])
for s in source:
    handle=str(s['handle']).upper()
    report={'handle':handle}
    for label,doc in [('reference',reference),('converted',converted)]:
        e=doc.entitydb.get(handle)
        if not e or e.dxftype()!='SPLINE':
            report[label]={'missing':True}
            continue
        report[label]={
            'degree_match':s['degree']==e.dxf.degree,
            'flags':[s['flags'],e.dxf.flags],
            'control_points':diff(flatten(points(s['controlPoints'])),flatten(points(e.control_points))),
            'fit_points':diff(flatten(points(s['fitPoints'])),flatten(points(e.fit_points))),
            'knots':diff(s['knots'],list(e.knots)),
            'weights':diff(s['weights'],list(e.weights))}
    print(json.dumps({'fixture':sys.argv[2],'source_path_comparison':report}))
