# SPDX-License-Identifier: GPL-3.0-or-later
"""Source-dispatch and reference DXF proxy. NOT DWG class-order or geometry truth."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import ezdxf

PINNED_CLASSES = "854f747ad46fde449e40d7146a43a20c77e48c70"
PAIRS = {2000: "70a2c625227cae86ab28254f0754538a7259cb16",
         2013: "e8c0f7254b02c3e036d6ceacbbbfaa60b9d06563",
         2018: "589fbe42143b6d3e6796c9fc389c521f5d346ad2"}

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def pinned(path, expected):
    raw = path.read_bytes()
    if git_blob(raw) != expected:
        raise ValueError(f"Unverified raw Git blob: {path.name}")
    return raw

def dxf_attr(entity, name):
    return entity.dxf.get(name, None) if entity.dxf.is_supported(name) else None

def chain(doc, entity):
    out, seen = [], set()
    for _ in range(16):
        if entity is None:
            return out, "missing-owner"
        handle = dxf_attr(entity, "handle")
        owner = dxf_attr(entity, "owner")
        if handle in seen:
            return out, "cycle"
        seen.add(handle)
        out.append({"handle": handle, "type": entity.dxftype(), "owner": owner})
        if owner in (None, "0"):
            return out, "root-or-absent"
        entity = doc.entitydb.get(owner)
    return out, "depth-limit"

def dispatch_candidates(source):
    # Source text proxy: compile-time aliases/macros may differ; no inference of order.
    rules = {}
    pattern = r"\b((?:DEBUGGING|UNHANDLED)_CLASS(?:_DXF|_CPP)?)\s*\(ACTION,\s*(\w+)(?:,\s*(\w+))?\s*\)"
    for kind, name, alias in re.findall(pattern, source):
        rules[(alias or name).upper()] = {"macro": kind, "name": name}
    return rules

def main(directory):
    rules = dispatch_candidates(pinned(directory / "classes.inc", PINNED_CLASSES).decode())
    for year, expected in PAIRS.items():
        path = directory / f"example_{year}.dxf"
        pinned(path, expected)
        doc = ezdxf.readfile(path)
        candidate_classes = []
        for cls in doc.classes.classes.values():
            name, cpp = cls.dxf.name, cls.dxf.cpp_class_name
            rule = rules.get(name.upper()) or rules.get(cpp.upper())
            if not rule:
                continue
            instances = []
            for e in doc.entitydb.values():
                if e.is_alive and e.dxftype().upper() == name.upper():
                    owner_chain, terminal = chain(doc, e)
                    instances.append({"chain": owner_chain, "terminal": terminal})
            candidate_classes.append({"dxf_class": name, "cpp_class": cpp, **rule,
                                      "instances": instances})
        # Audit after graph capture, because audit can mutate entities.
        audit = doc.audit()
        print(json.dumps({"kind": "reference-DXF-proxy", "year": year,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "ezdxf": ezdxf.__version__,
            "candidate_classes": candidate_classes, "audit_errors": len(audit.errors),
            "audit_fixes": len(audit.fixes), "actual_dwg_class_order": None,
            "caveat": "Companion class declarations/owner chains are not original DWG evidence."}))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    main(parser.parse_args().directory)
