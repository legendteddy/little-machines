# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic resource, producer and feature-profile checks on the built converter."""
from io import BytesIO
import json
import os
from pathlib import Path
import re
import threading
import time

import fitz
from PIL import Image
import psutil
from playwright.sync_api import expect
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, TextStringObject
from smoke import assert_result

MiB=1024*1024
FILE=4*MiB

def padded(path, size, identity):
    # Benign valid page with a large PDF comment. The supplied bytes determine
    # the exact envelope; this is not a malformed stream or a decompression test.
    def create(padding):
        writer=PdfWriter()
        page=writer.add_blank_page(320,240)
        data=DecodedStreamObject()
        data.set_data((f"% {identity} " + ("x"*padding) + "\n").encode())
        page[NameObject("/Contents")]=writer._add_object(data)
        out=BytesIO()
        writer.write(out)
        return out.getvalue()
    padding=size-1000
    for _ in range(4):
        blob=create(padding)
        if len(blob)==size:
            break
        padding+=size-len(blob)
    assert len(blob)==size and len(PdfReader(BytesIO(blob),strict=True).pages)==1
    path.write_bytes(blob)

def page_count(path, n):
    d=fitz.open()
    for i in range(n):
        page=d.new_page(width=110,height=170)
        page.insert_text((14,35),f"Page {i+1}")
    d.save(path,garbage=4,deflate=True,use_objstms=1)
    d.close()

def memory_samples(stop, readings):
    owner=psutil.Process(os.getpid())
    while not stop.is_set():
        observed=[]
        for child in owner.children(recursive=True):
            try:
                exe=Path(child.exe()).name
                if "chrome" not in exe and "chromium" not in exe:
                    continue
                observed.append(child.memory_full_info().pss)
            except (psutil.Error,AttributeError,PermissionError):
                continue
        if observed:
            readings.append(sum(observed))
        stop.wait(.075)

def qualify(browser, url, root, wasm_max):
    out={}
    context=browser.new_context(accept_downloads=True)
    p=context.new_page()
    net=[]
    p.on("request",lambda r:net.append((r.method,r.url)))
    p.goto(url)
    picker=p.locator("#files")
    status=p.get_by_role("status")
    start=p.get_by_role("button",name="Create PDF")
    preview=p.get_by_role("button",name="Preview first output page")
    down=p.get_by_role("link",name="Download PDF")
    def admit(paths):
        t=time.perf_counter()
        picker.set_input_files(paths)
        expect(status).to_have_text("PDF review ready.",timeout=14000)
        return round((time.perf_counter()-t)*1000)
    def download():
        t=time.perf_counter()
        start.click()
        expect(status).to_have_text("PDF ready to download.",timeout=14000)
        with p.expect_download() as event:
            down.click()
        return round((time.perf_counter()-t)*1000),event.value.path().read_bytes()
    def refuse(paths, pattern):
        picker.set_input_files(paths)
        expect(status).to_have_text(re.compile(pattern,re.I),timeout=14000)
        expect(down).to_be_hidden()
    for name,size in (("below",FILE-1),("at",FILE),("above",FILE+1)):
        padded(root/(name+".pdf"),size,name)
    padded(root/"at2.pdf",FILE,"source two")
    padded(root/"below2.pdf",FILE-1,"second below")
    writer=PdfWriter(clone_from=root/"reportlab.pdf")
    writer.add_outline_item("Required navigation",0)
    writer.write(root/"outline.pdf")
    writer=PdfWriter(clone_from=root/"reportlab.pdf")
    writer.add_attachment("note.txt",b"Meaningful supporting document")
    writer.write(root/"attachment.pdf")
    writer=PdfWriter(clone_from=root/"reportlab.pdf")
    writer.set_page_label(0,1,style="/r")
    writer.write(root/"labels.pdf")
    for n in (99,100,101):
        page_count(root/f"pages-{n}.pdf",n)

    # A third independent producer: Chromium's actual print-to-PDF.
    pn=context.new_page()
    pn.set_content("<main><h1>Printed source</h1><p>Chromium produced these searchable letters.</p></main>")
    pn.pdf(path=root/"printed.pdf",width="152mm",height="218mm",tagged=False,outline=False)
    pn.close()
    out["chromium_print_admit_ms"]=admit(root/"printed.pdf")
    elapsed, data=download()
    out["chromium_print_download_ms"]=elapsed
    assert_result(root,data,[("printed.pdf",0)])
    assert "Chromium produced" in fitz.open(stream=data,filetype="pdf")[0].get_text()

    # Check actual JPEG scan pixels and confirm preview refusal leaves download available.
    scan=fitz.open()
    page=scan.new_page(width=350,height=250)
    pixels=Image.new("RGB",(1100,1000),(212,105,45))
    b=BytesIO()
    pixels.save(b,format="JPEG")
    page.insert_image(page.rect,stream=b.getvalue())
    scan.save(root/"jpeg-scan.pdf",deflate=True)
    scan.close()
    admit(root/"jpeg-scan.pdf")
    preview.click()
    expect(status).to_have_text(re.compile("preview.*limit|resource|encoding|pixel",re.I),timeout=14000)
    _,data=download()
    assert_result(root,data,[("jpeg-scan.pdf",0)])

    refuse(root/"above.pdf","size")
    refuse([root/"at.pdf",root/"at2.pdf",root/"reportlab.pdf"],"size")
    refuse([root/"reportlab.pdf"]*7,"size|file limits")
    for item in ["outline","attachment","labels"]:
        refuse(root/(item+".pdf"),"unsupported")
    for n in (99,100):
        admit(root/f"pages-{n}.pdf")
        p.locator("#pages").fill(f"{n},1")
        _,data=download()
        assert_result(root,data,[(f"pages-{n}.pdf",n-1),(f"pages-{n}.pdf",0)])
    refuse(root/"pages-101.pdf","page count")

    readings=[]
    stop=threading.Event()
    watcher=threading.Thread(target=memory_samples,args=(stop,readings),daemon=True)
    watcher.start()
    p.evaluate("""()=>{window.gaps=[];let last=performance.now();window.pdftimer=setInterval(()=>{const now=performance.now();gaps.push(now-last);last=now;},10)}""")
    time.sleep(.4)
    baseline=readings[:]
    timings=[]
    try:
        for job in ([root/"below.pdf"],[root/"at.pdf"],[root/"below.pdf",root/"below2.pdf"],[root/"at.pdf",root/"at2.pdf"]):
            read=admit(job)
            elapsed,data=download()
            assert len(data)<=8*MiB
            assert_result(root,data,[(f.name,0) for f in job])
            timings.append({"input_bytes":sum(f.stat().st_size for f in job),"pages":len(job),
                            "review_ms":read,"download_ms":elapsed,"download_bytes":len(data)})
        for _ in range(4):
            admit(root/"reportlab.pdf")
            _,data=download()
            assert len(PdfReader(BytesIO(data),strict=True).pages)==2
            picker.set_input_files([])
            expect(down).to_be_hidden()
        gaps = p.evaluate("()=>{clearInterval(pdftimer);return gaps}")
        context.close()
        time.sleep(.5)
    finally:
        stop.set()
        watcher.join(1)
    out.update({"boundary_downloads":timings,"repeat_jobs":4,"max_ui_sample_gap_ms":round(max(gaps)),
        "pss_metric":"Linux summed sampled PSS of Chromium descendants, not a hard peak or allocation guarantee",
        "browser_idle_pss_mib":round(max(baseline)/MiB,1) if baseline else None,
        "browser_sampled_pss_peak_mib":round(max(readings)/MiB,1) if readings else None,
        "after_browser_context_close_pss_mib":round(readings[-1]/MiB,1) if readings else None,
        "pss_samples":len(readings),
        "wasm_max_mib":wasm_max})
    assert net and all(method=="GET" and (rurl.startswith(url) or rurl.startswith("blob:")) for method,rurl in net),net
    out["no_document_requests"]=True
    return out
