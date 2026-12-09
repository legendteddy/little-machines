"""Diagnose spline representations and audit repairs without altering original outputs."""
import collections
import json
import math
import sys
from pathlib import Path
import ezdxf

def samples(entity, n=2048):
    tool = entity.construction_tool()
    return list(tool.points([tool.max_t*i/n for i in range(n+1)]))

def spline_report(a,b):
    report={'handle':a.dxf.handle,'fields':{}}
    for key in ('degree','flags','knot_tolerance','control_point_tolerance','fit_tolerance','start_tangent','end_tangent'):
        x,y=a.dxf.get(key,None),b.dxf.get(key,None)
        if x!=y: report['fields'][key]=[str(x),str(y)]
    for key in ('control_points','fit_points','knots','weights'):
        x,y=list(getattr(a,key)),list(getattr(b,key))
        report['fields'][key]={'counts':[len(x),len(y)],'exact_equal':all(str(p)==str(q) for p,q in zip(x,y)) and len(x)==len(y)}
    try:
        x,y=samples(a),samples(b)
        f=max(p.distance(q) for p,q in zip(x,y))
        rev=max(p.distance(q) for p,q in zip(x,reversed(y)))
        report.update(max_same_parameter_distance=f,max_reversed_parameter_distance=rev,sample_count=len(x),sampled_match=min(f,rev)<=1e-6)
    except Exception as e:
        report['sampling_error']=type(e).__name__+': '+str(e)
    return report

ref=ezdxf.readfile(sys.argv[1])
out=ezdxf.readfile(sys.argv[2])
original_splines={e.dxf.handle:e for e in out.modelspace().query('SPLINE')}
print(json.dumps({'fixture':sys.argv[1],'raw_splines':[spline_report(e,original_splines[e.dxf.handle]) for e in ref.modelspace().query('SPLINE') if e.dxf.handle in original_splines]}))
audit=out.audit()
categories=collections.Counter((str(f.code),f.message[:160]) for f in audit.fixes)
print(json.dumps({'fixture':sys.argv[1],'audit_errors':len(audit.errors),'audit_fix_count':len(audit.fixes),'audit_categories':[{'code':k[0],'message':k[1],'count':v} for k,v in categories.most_common(15)]}))
# Experimental repair only. Preserve raw source. Never release this output automatically.
path=Path(sys.argv[3])
if path.exists(): raise FileExistsError(path)
out.saveas(path)
reloaded=ezdxf.readfile(path)
second=reloaded.audit()
print(json.dumps({'fixture':sys.argv[1],'repair_roundtrip':{'errors':len(second.errors),'fixes':len(second.fixes)},'postrepair_splines':[spline_report(e,reloaded.entitydb[e.dxf.handle]) for e in ref.modelspace().query('SPLINE') if e.dxf.handle in reloaded.entitydb]}))
