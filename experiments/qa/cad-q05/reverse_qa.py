"""Original synthetic, exact-value, fixture-specific CAD QA; not a release gate."""
import argparse
import hashlib
import io
import json
import subprocess
from pathlib import Path
from collections import Counter
import tempfile
import ezdxf

PIN = "d68fb1ed937ad2a74a54f6208277ec10a1b031b0"
BASELINE = "6978ea5cc2d6e3b118f7888efdf76c45e28530ec"
CASES = ("geometry", "ocs", "blocks", "paper_objects")
FIELDS = {
    "LINE": ("start", "end", "extrusion", "thickness"),
    "CIRCLE": ("center", "radius", "extrusion", "thickness"),
    "ARC": ("center", "radius", "start_angle", "end_angle", "extrusion", "thickness"),
    "LWPOLYLINE": ("elevation", "extrusion", "const_width", "thickness"),
    "INSERT": ("name", "insert", "rotation", "xscale", "yscale", "zscale", "extrusion",
               "row_count", "column_count", "row_spacing", "column_spacing"),
    "ATTDEF": ("tag", "text", "insert", "height", "rotation", "extrusion", "flags", "style",
               "align_point", "halign", "valign"),
    "ATTRIB": ("tag", "text", "insert", "height", "rotation", "extrusion", "flags", "style",
               "align_point", "halign", "valign"),
}

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def require(ok, why):
    if not ok:
        raise ValueError(why)

def generate(case):
    d = ezdxf.new("R2000")
    d.units = 4
    d.layers.new("QA", dxfattribs={"color": 3})
    m = d.modelspace()
    a = {"layer": "QA"}
    if case == "geometry":
        m.add_line((0, 0), (32, 16), dxfattribs=a)
        m.add_circle((8, 8), 4, dxfattribs=a)
        m.add_arc((16, 16), 4, 45, 225, dxfattribs=a)
        m.add_lwpolyline([(0, 0, 1, 2, .5), (16, 0, 2, 1, -1),
                          (16, 16, 0, 0, .25)], format="xyseb", close=True, dxfattribs=a)
        m.add_lwpolyline([(32, 0), (48, 8)], dxfattribs={**a, "const_width": 2})
    elif case == "ocs":
        m.add_circle((4, 8, 2), 4, dxfattribs={**a, "extrusion": (0, 1, 0), "thickness": 2})
        m.add_arc((12, 16, 3), 2, 0, 90, dxfattribs={**a, "extrusion": (0, 0, -1)})
        m.add_lwpolyline([(0, 0, .5), (8, 0, -1), (8, 8, 0)], format="xyb",
                         dxfattribs={**a, "extrusion": (0, 1, 0), "elevation": 4})
        m.add_line((0, 0, 2), (8, 16, 4), dxfattribs=a)
    elif case == "blocks":
        b = d.blocks.new("QA_CHILD", base_point=(2, 4))
        b.add_line((2, 4), (10, 4), dxfattribs=a)
        b.add_attdef("CODE", (2, 6), text="DEFAULT", height=2, dxfattribs=a)
        outer = d.blocks.new("QA_PARENT", base_point=(0, 0))
        child = outer.add_blockref("QA_CHILD", (8, 16), dxfattribs={**a, "rotation": 90})
        child.add_attrib("CODE", "NESTED", (6, 16), dxfattribs={**a, "height": 2, "rotation": 90})
        i = m.add_blockref("QA_PARENT", (32, 64), dxfattribs={**a, "xscale": 2, "yscale": .5,
                                                              "rotation": 90})
        j = m.add_blockref("QA_CHILD", (16, 32), dxfattribs=a)
        j.add_attrib("CODE", "DIRECT", (16, 34), dxfattribs={**a, "height": 2})
    elif case == "paper_objects":
        line = m.add_line((0, 0), (16, 8), dxfattribs=a)
        p = d.layouts.new("QA_SHEET")
        p.add_line((4, 8), (32, 16), dxfattribs=a)
        p.add_circle((12, 12), 4, dxfattribs=a)
        # Owner/target relationship is checked by semantic target, not literal handle.
        xdict = line.new_extension_dict()
        record = xdict.add_xrecord("QA_RECORD")
        record.reset([(1, "QA_PAYLOAD"), (90, 17)])
    else:
        raise ValueError("unknown case")
    return d

def normalized(v):
    if isinstance(v, (str, int, float)) or v is None:
        return v
    return [normalized(x) for x in v]

def entity(e, d, layout_owner):
    kind = e.dxftype()
    require(kind in FIELDS, "unsupported entity: " + kind)
    require(e.dxf.owner == layout_owner, "entity owner mismatch")
    data = {f: normalized(e.dxf.get_default(f)) for f in FIELDS[kind]}
    data.update(type=kind, layer=e.dxf.layer, invisible=e.dxf.get_default("invisible"),
                color=e.dxf.get_default("color"), linetype=e.dxf.get_default("linetype"))
    if kind == "LWPOLYLINE":
        data.update(closed=e.closed, points=normalized(e.get_points("xyseb")))
    if kind == "INSERT":
        require(e.dxf.name in d.blocks, "unresolved block")
        # ATTRIB owner is the INSERT for this ezdxf serialization profile.
        data["attributes"] = sorted((entity(x, d, e.dxf.handle) for x in e.attribs),
                                    key=lambda x: x["tag"])
    if e.has_extension_dict:
        dictionary = e.get_extension_dict().dictionary
        require(dictionary.dxf.owner == e.dxf.handle, "extension dictionary owner mismatch")
        require(set(dictionary.keys()) == {"QA_RECORD"}, "unknown extension entry")
        record = dictionary["QA_RECORD"]
        require(record.dxftype() == "XRECORD" and record.dxf.owner == dictionary.dxf.handle,
                "extension record type/owner mismatch")
        data["extension"] = [(t.code, normalized(t.value)) for t in record.tags]
    return data

def snapshot(d):
    # Audit before comparison: never allow silent repairs.
    audit = d.audit()
    require(not audit.errors and not audit.fixes,
            "audit errors/fixes: %d/%d" % (len(audit.errors), len(audit.fixes)))
    require(d.dxfversion == "AC1015", "unexpected DXF version")
    require(d.units == 4, "unexpected units")
    def space(s):
        return sorted((entity(e, d, s.block_record_handle) for e in s),
                      key=lambda e: json.dumps(e, sort_keys=True, allow_nan=False))
    spaces = {s.name: space(s) for s in d.layouts}
    blocks = {b.name: {"base": normalized(b.block.dxf.base_point),
                       "flags": b.block.dxf.flags, "entities": space(b)}
              for b in d.blocks if not b.is_any_layout}
    return {"spaces": spaces, "blocks": blocks,
            "layers": {l.dxf.name: [l.dxf.color, l.dxf.flags, l.dxf.linetype, l.dxf.get_default("plot"), l.dxf.get_default("lineweight")] for l in d.layers}}

def check(case, path):
    require(0 < Path(path).stat().st_size <= 16 * 1024 * 1024, "DXF size")
    buffer = io.StringIO()
    generate(case).write(buffer)
    buffer.seek(0)
    expected = snapshot(ezdxf.read(buffer))
    actual = snapshot(ezdxf.readfile(path))
    require(actual == expected, "fixture semantic mismatch: " + case)
    return {"case": case, "dxf_sha256": sha(path), "audit_errors": 0, "audit_fixes": 0,
            "status": "fixture-fields-match", "coverage": case, "full_document_fidelity": False}

def independent_decode(case, source, dwg, decoder, decoder_sha, build_pin, output_dir):
    """Execute the actual distinct decoder; no supplied DXF or same-engine shortcut.
    Caller must independently attest executable provenance; hash/pin are not an attestation.
    A passing result is diagnostic only until CAD application and other release gates pass.
    """
    require(build_pin == PIN, "unexpected independent decoder pin")
    require(sha(decoder) == decoder_sha, "decoder identity mismatch")
    check(case, source)
    require(0 < dwg.stat().st_size <= 16 * 1024 * 1024, "DWG size")
    with dwg.open("rb") as f:
        require(f.read(6) == b"AC1015", "DWG revision")
    source_hash, dwg_hash = sha(source), sha(dwg)
    with tempfile.TemporaryDirectory(dir=output_dir) as tmp:
        recovered = Path(tmp) / "decoded.dxf"
        result = subprocess.run([str(decoder.resolve()), str(dwg.resolve()), "-o", str(recovered)],
                                capture_output=True, timeout=45, check=False)
        require(result.returncode == 0, "oracle exit: " + str(result.returncode))
        require(recovered.is_file() and 0 < recovered.stat().st_size <= 16 * 1024 * 1024,
                "oracle missing/invalid output")
        require(sha(source) == source_hash and sha(dwg) == dwg_hash, "source/output modified")
        evidence = check(case, recovered)
        return {**evidence, "source_sha256": source_hash, "dwg_sha256": dwg_hash,
                "decoder_sha256": decoder_sha, "decoder_pin_claim": build_pin,
                "oracle_exit": 0, "status": "diagnostic-independent-decoder-match",
                "promotion": "blocked-pending-provenance-and-cad-application"}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="op", required=True)
    g = sub.add_parser("generate")
    g.add_argument("directory", type=Path)
    c = sub.add_parser("check")
    c.add_argument("case", choices=CASES)
    c.add_argument("file", type=Path)
    r = sub.add_parser("decode")
    r.add_argument("case", choices=CASES)
    for name in ("source", "dwg", "decoder", "output_dir"):
        r.add_argument(name, type=Path)
    r.add_argument("--decoder-sha", required=True)
    r.add_argument("--build-pin", required=True)
    a = p.parse_args()
    if a.op == "generate":
        a.directory.mkdir(parents=True, exist_ok=True)
        for case in CASES:
            path = a.directory / (case + ".dxf")
            require(not path.exists(), "refuse overwrite")
            generate(case).saveas(path)
            print(json.dumps(check(case, path)))
    elif a.op == "check":
        print(json.dumps(check(a.case, a.file)))
    else:
        print(json.dumps(independent_decode(a.case, a.source, a.dwg, a.decoder, a.decoder_sha,
                                            a.build_pin, a.output_dir)))

if __name__ == "__main__":
    main()
