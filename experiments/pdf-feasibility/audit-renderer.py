# SPDX-License-Identifier: GPL-3.0-or-later
"""Do not mistake the PDF.js distribution licence for all bundled code."""
import json
import re
import sys
import tarfile

def audit(distribution):
    with tarfile.open(distribution,"r:gz") as tar:
        counts={}
        for n in ("pdf.mjs","pdf.worker.mjs"):
            item=tar.getmember("package/legacy/build/"+n+".map")
            if not item.isfile() or item.size>24*1024*1024:
                raise ValueError("Unbounded renderer source map")
            with tar.extractfile(item) as stream:
                sources=json.load(stream)["sources"]
            modules=[re.split(r"/node_modules/",s)[-1] for s in sources if "/node_modules/" in s]
            if not modules or any(not m.startswith("core-js/") for m in modules):
                raise ValueError(f"Unreviewed bundled renderer dependency: {n}")
            counts[n]=len(modules)
    print("PDF.js 6.5.438 legacy source maps identify only core-js among bundled npm modules:",counts)
    return counts

if __name__=="__main__":
    audit(sys.argv[1])
