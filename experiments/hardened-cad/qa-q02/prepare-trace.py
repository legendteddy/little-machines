# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare isolated, uncompiled source-phase diagnostics from the exact baseline.
Only run the generated diagnostic engine on the three pinned public DWG fixtures.
No native status is suppressed; no raw third-party files or binaries are tracked.
"""
import argparse
import hashlib
import shutil
import subprocess
from pathlib import Path

BASELINE = "6978ea5cc2d6e3b118f7888efdf76c45e28530ec"
DECODER_BLOB = "fa50791aa2013b77f32730ba74f04d3a237cfbc3"
FIXTURES = {
    "Line.dwg": "72d554dad8d64089e37355bba2d1f63575ac7c52",
    "example_2000.dwg": "81d301de34b1d155edbfc8806c15eca4ac53c354",
    "example_2013.dwg": "c59dee0d9551502508d03dcd7026a4d1e9ea520f",
    "example_2018.dwg": "8950658a3a8a03ab6e9d0f9ea84f525f17e01c35",
}
HERE = Path(__file__).resolve().parent
LOCAL = HERE / "local"

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def replace_once(data, old, new):
    if data.count(old) != 1:
        raise ValueError("Trace anchor is missing or ambiguous")
    return data.replace(old, new, 1)

def trace_decoder(raw):
    if blob(raw) != DECODER_BLOB:
        raise ValueError("Decoder source is not the exact pinned blob")
    # Log the first variable dispatcher failure before unknown-object fallback.
    anchor = b"          Dwg_Class *klass = NULL;\n\n          /* restart"
    new = b"""          Dwg_Class *klass = NULL;
          fprintf (stderr, "LM_Q02 event=decode-variable-fallback index=%u type=%u class=%d status=%d\\n",
                   (unsigned)obj->index, (unsigned)obj->type, i, error);

          /* restart"""
    raw = replace_once(raw, anchor, new)
    # After the fallback and before hashing, the handle is available if decoded.
    anchor = b"  if (obj->handle.value)\n    { // empty only with UNKNOWN"
    new = b"""  if (error & DWG_ERR_UNHANDLEDCLASS)
    fprintf (stderr, "LM_Q02 event=decode-object-status index=%u handle=%llX type=%u fixedtype=%u name=%.96s status=%d\\n",
             (unsigned)obj->index, (unsigned long long)obj->handle.value,
             (unsigned)obj->type, (unsigned)obj->fixedtype,
             obj->dxfname ? obj->dxfname : "?", error);

  if (obj->handle.value)
    { // empty only with UNKNOWN"""
    return replace_once(raw, anchor, new)

# Only common, post-read refs, not arbitrary class-specific object data.
# Report bounds are explicit; native graph correctness is not assumed.
GRAPH = b"""/* Q02 diagnostic-only graph snapshot for exact public fixtures. */
static void lm_q02_graph(Dwg_Data *dwg) {
    unsigned long count = (unsigned long)dwg->num_objects;
    fprintf(stderr, "LM_Q02 event=graph count=%lu cap=4096\\n", count);
    if (!dwg->object) return;
    for (unsigned long k = 0; k < count && k < 4096; k++) {
        Dwg_Object *obj = &dwg->object[k];
        Dwg_Object_Ref *owner = NULL, *xdic = NULL;
        Dwg_Object_Ref **reactors = NULL;
        unsigned long nr = 0;
        if (obj->supertype == DWG_SUPERTYPE_ENTITY && obj->tio.entity) {
            owner = obj->tio.entity->ownerhandle;
            xdic = obj->tio.entity->xdicobjhandle;
            reactors = obj->tio.entity->reactors;
            nr = obj->tio.entity->num_reactors;
        } else if (obj->supertype == DWG_SUPERTYPE_OBJECT && obj->tio.object) {
            owner = obj->tio.object->ownerhandle;
            xdic = obj->tio.object->xdicobjhandle;
            reactors = obj->tio.object->reactors;
            nr = obj->tio.object->num_reactors;
        }
        fprintf(stderr, "LM_Q02 event=object index=%lu handle=%llX name=%.96s type=%u fixed=%u owner_present=%d owner_code=%u owner_raw=%llX owner_abs=%llX xdic_abs=%llX reactors=%lu\\n",
            k, (unsigned long long)obj->handle.value,
            obj->dxfname ? obj->dxfname : "?", (unsigned)obj->type, (unsigned)obj->fixedtype,
            owner != NULL, owner ? (unsigned)owner->handleref.code : 0,
            owner ? (unsigned long long)owner->handleref.value : 0,
            owner ? (unsigned long long)owner->absolute_ref : 0,
            xdic ? (unsigned long long)xdic->absolute_ref : 0, nr);
        if (reactors)
            for (unsigned long r = 0; r < nr && r < 64; r++)
                if (reactors[r])
                    fprintf(stderr, "LM_Q02 event=reactor from=%llX to=%llX\\n",
                        (unsigned long long)obj->handle.value,
                        (unsigned long long)reactors[r]->absolute_ref);
    }
}
"""

def trace_bridge(raw):
    raw = replace_once(raw, b"EMSCRIPTEN_KEEPALIVE\nint lm_dwg_to_dxf",
                       GRAPH + b"\nEMSCRIPTEN_KEEPALIVE\nint lm_dwg_to_dxf")
    anchor = b'    int read_error = dwg_read_file("/input.dwg", &dwg);\n'
    raw = replace_once(raw, anchor, anchor + b"""    fprintf(stderr, "LM_Q02 event=read-status status=%d\\n", read_error);
    if (read_error == 0 || read_error == DWG_ERR_UNHANDLEDCLASS) lm_q02_graph(&dwg);
""")
    anchor = b"    int error = dwg_write_dxf(&dat, &dwg);\n"
    return replace_once(raw, anchor, anchor + b'    fprintf(stderr, "LM_Q02 event=write-status status=%d\\n", error);\n')

def baseline_file(name):
    return subprocess.check_output(
        ["git", "show", f"{BASELINE}:experiments/hardened-cad/{name}"], cwd=HERE)

def prepare():
    for filename, digest in FIXTURES.items():
        if blob((LOCAL / filename).read_bytes()) != digest:
            raise ValueError("Unverified input: " + filename)
    for label in ["baseline-build", "trace-build"]:
        if (LOCAL / label).exists():
            raise FileExistsError("Refuse to overwrite an existing build: " + label)
    for label in ["baseline-build", "trace-build"]:
        dst = LOCAL / label
        dst.mkdir()
        (dst / "pairs").mkdir()
        for filename in FIXTURES:
            target = dst / ("source.dwg" if filename == "Line.dwg" else "pairs/" + filename)
            shutil.copyfile(LOCAL / filename, target)
        for name in ["build.sh", "convert.c", "probe.mjs", "worker.mjs",
                     "browser.mjs", "runtime-probe.mjs", "reverse-probe.mjs", "reverse-fixture.py"]:
            raw = baseline_file(name)
            if label == "trace-build" and name == "convert.c":
                raw = trace_bridge(raw)
            if label == "trace-build" and name == "build.sh":
                anchor = b'git -C "$src" submodule update --init --recursive --depth 1\n'
                raw = replace_once(raw, anchor, anchor +
                    b'python3 "$here/../../prepare-trace.py" patch-decoder "$src/src/decode.c"\n')
            (dst / name).write_bytes(raw)
        print(label, "prepared, not compiled")

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("prepare")
    patch = sub.add_parser("patch-decoder")
    patch.add_argument("path", type=Path)
    preview = sub.add_parser("preview")
    preview.add_argument("source", type=Path)
    preview.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare()
    elif args.command == "patch-decoder":
        data = trace_decoder(args.path.read_bytes())
        args.path.write_bytes(data)
    elif args.command == "preview":
        with args.destination.open("xb") as out:
            out.write(trace_decoder(args.source.read_bytes()))
        print("Exact pinned decoder trace patch preview written; not compiled.")

if __name__ == "__main__":
    main()
