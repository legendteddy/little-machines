"""Compare upstream companion DXF against converted DXF; diagnostic, not universal fidelity."""
import collections
import json
import math
import sys
import ezdxf

# Modelspace only. Compare supported geometry by handle, not by entity order.
FIELDS = {
    'LINE': ('start','end','extrusion','thickness'),
    'CIRCLE': ('center','radius','extrusion','thickness'),
    'ARC': ('center','radius','start_angle','end_angle','extrusion','thickness'),
    'LWPOLYLINE': ('elevation','extrusion','const_width'),
    'SPLINE': ('degree','flags'),
    'INSERT': ('name','insert','rotation','xscale','yscale','zscale','extrusion'),
    'ELLIPSE': ('center','major_axis','ratio','start_param','end_param','extrusion'),
    'POINT': ('location','extrusion','thickness'),
}

def normalize(v):
    if isinstance(v,(str,int,float)) or v is None:
        return v
    try:
        return [normalize(x) for x in v]
    except TypeError:
        return str(v)

def same(a,b):
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):
        return math.isfinite(a) and math.isfinite(b) and math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-6)
    if isinstance(a,list) and isinstance(b,list):
        return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b

def geometry(e):
    t=e.dxftype()
    result={k:normalize(e.dxf.get_default(k)) for k in FIELDS[t]}
    if t=='LWPOLYLINE':
        result.update(closed=e.closed,points=normalize(e.get_points('xyseb')))
    if t=='SPLINE':
        result.update(control=normalize(e.control_points),fit=normalize(e.fit_points),knots=normalize(e.knots),weights=normalize(e.weights))
    return result

# numpy scalar and array values are converted to ordinary lists/numbers.
def read(path):
    doc=ezdxf.readfile(path)
    audit=doc.audit()
    return doc, list(doc.modelspace()), {'errors':len(audit.errors),'fixes':len(audit.fixes)}

ref,re,ra=read(sys.argv[1])
out,oe,oa=read(sys.argv[2])
rc=collections.Counter(e.dxftype() for e in re)
oc=collections.Counter(e.dxftype() for e in oe)
om={e.dxf.handle:e for e in oe}
checked=collections.Counter()
mismatch=collections.Counter()
missing=collections.Counter()
layer_mismatch=0
for e in re:
    other=om.get(e.dxf.handle)
    t=e.dxftype()
    if other is None or other.dxftype()!=t:
        missing[t]+=1
        continue
    if e.dxf.layer!=other.dxf.layer:
        layer_mismatch+=1
    if t in FIELDS:
        checked[t]+=1
        left,right=geometry(e),geometry(other)
        if not all(same(left[k],right[k]) for k in left):
            mismatch[t]+=1
report={'fixture':sys.argv[1],'reference_audit':ra,'output_audit':oa,'reference_units':ref.units,'output_units':out.units,'reference_types':dict(rc),'output_types':dict(oc),'reference_layers':sorted(x.dxf.name for x in ref.layers),'output_layers':sorted(x.dxf.name for x in out.layers),'checked_geometry_by_type':dict(checked),'geometry_mismatches':dict(mismatch),'missing_or_changed_type_by_handle':dict(missing),'matched_handle_layer_mismatches':layer_mismatch}
report['status']='limited_checks_match' if not (any(ra.values()) or any(oa.values()) or ref.units!=out.units or rc!=oc or missing or mismatch or layer_mismatch or report['reference_layers']!=report['output_layers']) else 'differences_require_review'
print(json.dumps(report,sort_keys=True))
