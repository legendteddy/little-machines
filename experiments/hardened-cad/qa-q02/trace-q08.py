# SPDX-License-Identifier: GPL-3.0-or-later
"""Extend Q02 trace on exact current-pin sources; diagnostic only, no repair."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("trace", HERE / "prepare-trace.py")
trace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trace)
WRITER_BLOB = "696191e09fca81883bae5aad655a77d9ecefc5f3"
SECTIONS = ("classes", "tables", "blocks", "entities", "objects", "acds", "thumbnail")

def decoder(raw):
    raw = trace.trace_decoder(raw)
    anchor = b"              klass = &dwg->dwg_class[i];\n              is_entity = dwg_class_is_entity (klass);\n"
    raw = trace.replace_once(raw, anchor, anchor + b"""              fprintf (stderr, "LM_Q08 event=declared-class index=%u class=%d number=%u name=%.96s status=%d\\n",
                       (unsigned)obj->index, i, (unsigned)klass->number,
                       klass->dxfname ? klass->dxfname : "?", error);
""")
    anchor = b"  return realloced ? -1 : error; // re-alloced or not\n"
    return trace.replace_once(raw, anchor, b"""  if (realloced || error)
    fprintf (stderr, "LM_Q08 event=decode-return index=%lu status=%d realloced=%d returned=%d\\n",
             (unsigned long)num, error, realloced, realloced ? -1 : error);
""" + anchor)

def writer(raw):
    if trace.blob(raw) != WRITER_BLOB:
        raise ValueError("Writer source is not the exact pinned blob")
    anchor = b"AFL_GCC_TOOBIG\nEXPORT int\ndwg_write_dxf (Bit_Chain *restrict dat, Dwg_Data *restrict dwg)\n"
    helper = b"""/* Q08 diagnostic-only: log section result without changing it. */
static int
lm_q08_section_status (const char *section, int status)
{
  fprintf (stderr, "LM_Q08 event=writer-section section=%s status=%d\\n",
           section, status);
  return status;
}

"""
    raw = trace.replace_once(raw, anchor, helper + anchor)
    start = raw.index(anchor)
    before, body = raw[:start], raw[start:]
    for section in SECTIONS:
        original = f"dxf_{section}_write (dat, dwg) >= DWG_ERR_CRITICAL".encode()
        traced = f'lm_q08_section_status ("{section}", dxf_{section}_write (dat, dwg)) >= DWG_ERR_CRITICAL'.encode()
        body = trace.replace_once(body, original, traced)
    return before + body

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 trace-q08.py <exact isolated source directory>")
    src = Path(sys.argv[1])
    decode = src / "src/decode.c"
    output = src / "src/out_dxf.c"
    # Check both inputs and both patches before modifying either file.
    a, b = decoder(decode.read_bytes()), writer(output.read_bytes())
    decode.write_bytes(a)
    output.write_bytes(b)
    print("Q08 trace sources prepared; not compiled")

if __name__ == "__main__":
    main()
