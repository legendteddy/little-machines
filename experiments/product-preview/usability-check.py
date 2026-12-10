# SPDX-License-Identifier: GPL-3.0-or-later
"""Paired browser evidence for the integrated preview. Does not publish."""
import argparse
import csv
import json
import psutil
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import median
from threading import Thread
from urllib.parse import urlsplit
from tempfile import TemporaryDirectory
import fitz
from io import BytesIO
from playwright.sync_api import sync_playwright, expect
from xlsxwriter import Workbook


def serve(root):
    rules={}
    for line in (root/"_headers").read_text().splitlines():
        if line.startswith("/"):
            path=line
            rules[path]={}
        else:
            key,value=line.strip().split(": ",1)
            rules[path][key]=value
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*a,**kw):
            super().__init__(*a,directory=root,**kw)
        def do_GET(self):
            self.route=urlsplit(self.path).path
            if self.route in rules:
                super().do_GET()
            else:
                self.send_error(404)
        def end_headers(self):
            for key,value in rules.get(self.route,{}).items():
                self.send_header(key,value)
            super().end_headers()
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    return server,f"http://127.0.0.1:{server.server_port}"


def sample_pdf(path):
    with fitz.open() as d:
        for n in range(1,5):
            page=d.new_page(width=200+n*10,height=300)
            page.insert_text((20,80),f"PDF benchmark source page {n}")
            page.set_rotation(90 if n==3 else 0)
        d.save(path,deflate=True)


def record(page, dest, axe):
    for name,w,h in (("desktop",1280,900),("tablet",768,1024),("mobile",390,844)):
        page.set_viewport_size({"width":w,"height":h})
        assert page.evaluate("innerWidth")==w
        horizontal=page.evaluate("document.documentElement.scrollWidth")
        assert horizontal==w,(name,horizontal,w)
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=dest.with_name(dest.name+"-"+name+".png"),full_page=True)
        if axe:
            if not page.evaluate("typeof axe!=='undefined'"):
                page.evaluate(axe.read_text())
            data=page.evaluate("""async()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});return {passes:r.passes.length,violations:r.violations.map(v=>v.id),incomplete:r.incomplete.map(v=>v.id)}}""")
            dest.with_name(dest.name+"-"+name+"-a11y.json").write_text(json.dumps(data))
            assert not data["violations"],(name,data)


def browser_pss():
    values=[]
    for child in psutil.Process().children(recursive=True):
        try:
            if any(name in Path(child.exe()).name for name in ("chrome","chromium")):
                values.append(child.memory_full_info().pss)
        except (psutil.Error, AttributeError):
            pass
    return round(sum(values)/1024**2,1) if values else None


def worksheet_read_recovery(page):
    stream=BytesIO()
    with Workbook(stream) as book:
        for name in ("Original","Second"):
            book.add_worksheet(name).write("A1",name)
    page.locator("#source").set_input_files({"name":"read-test.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":stream.getvalue()})
    sheet=page.locator("#workbook-sheet")
    expect(sheet).to_have_value("0")
    page.evaluate("""()=>{const read=File.prototype.arrayBuffer;File.prototype.arrayBuffer=function(){if(this.name==='read-test.xlsx')return Promise.reject(Error('Synthetic read failure'));return read.call(this);}}""")
    sheet.select_option("1")
    expect(page.locator(".job")).to_have_attribute("data-state","failed")
    expect(page.locator(".job-status")).to_contain_text("Unable to read the local file")
    expect(sheet).to_be_enabled()


def measure(browser, origin, fixture, dest, candidate=False, axe=None):
    ctx=browser.new_context(accept_downloads=True,viewport={"width":1280,"height":900})
    page=ctx.new_page()
    requests=[]
    page.on("request",lambda r:requests.append((r.method,r.url)))
    converter=origin+"/converter/"
    app=converter+"pdf-pages/"
    ready=[]
    for _ in range(4):
        page.goto(converter)
        expect(page.locator("html")).to_have_attribute("data-ready","true")
        perf=page.evaluate("""()=>{const nav=performance.getEntriesByType('navigation')[0];return {dom_ms:Math.round(nav.domContentLoadedEventEnd),js_entries:performance.getEntriesByType('resource').filter(e=>e.name.endsWith('.mjs')).length}}""")
        ready.append(perf)
    assert not any("/pdf-pages/" in url or url.endswith(".wasm") for _,url in requests)
    record(page,dest/"converter",axe)
    page.set_viewport_size({"width":1280,"height":900})
    if candidate:
        available=page.get_by_role("navigation",name="Converter tools")
        expect(available).to_be_visible()
        expect(available.get_by_role("link",name="File Converter")).to_have_attribute("aria-current","page")
        # Dropping a batch in Quick Convert must not replace a current selection.
        inp=page.locator("#source")
        inp.set_input_files({"name":"keep.csv","mimeType":"text/csv","buffer":b"id,name\r\n01,one\r\n"})
        expect(page.locator(".target")).to_have_value("table-tsv")
        with page.expect_download() as export:
            page.locator("#convert").click()
            page.locator("#download").click()
        assert list(csv.reader(export.value.path().read_text().splitlines(),delimiter="\t"))==[["id","name"],["01","one"]]
        page.evaluate("""()=>{const dt=new DataTransfer();for(const n of ['a.csv','b.csv'])dt.items.add(new File(['a,b\\nc,d'],n));document.querySelector('#drop-zone').dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));}""")
        expect(page.locator("#intake-note")).to_contain_text("No files were changed")
        expect(page.locator(".inspect")).to_have_text("keep.csv")
        expect(page.locator("#download")).to_be_visible()
        worksheet_read_recovery(page)
        available.get_by_role("link",name="PDF pages").click()
    else:
        page.get_by_role("link",name="PDF pages",exact=True).click()
    assert page.url==app
    assert not any(url.endswith(".wasm") for _,url in requests)
    # Cold starts and warm operations use the same selected PDF per run.
    idle_pss=browser_pss()
    page.locator("#files").set_input_files(fixture)
    s=page.get_by_role("status")
    expect(s).to_have_text("PDF review ready.",timeout=13000)
    page.locator("#pages").fill("3,1")
    page.get_by_role("button",name="Preview first output page").click()
    expect(s).to_have_text("Page preview ready.",timeout=13000)
    page.get_by_text("Page size and rotation").click()
    times=[]
    pss=[]
    with fitz.open(fixture) as original:
        for _ in range(5):
            result=page.evaluate("""async()=>{const s=document.getElementById('status');const t=performance.now();let maxGap=0,last=t;const timer=setInterval(()=>{const now=performance.now();maxGap=Math.max(maxGap,now-last);last=now;},10); const wait=new Promise((resolve,reject)=>{const id=setTimeout(()=>{observer.disconnect();clearInterval(timer);reject(Error('copy did not complete'));},14000);const observer=new MutationObserver(()=>{if(s.textContent==='PDF ready to download.'){clearTimeout(id);clearInterval(timer);observer.disconnect();resolve({ms:performance.now()-t,max_gap_ms:maxGap});}});observer.observe(s,{childList:true,characterData:true,subtree:true});});document.getElementById('start').click();return wait;}""")
            times.append(result)
            m=browser_pss()
            if m is not None:pss.append(m)
            with page.expect_download() as out:
                page.get_by_role("link",name="Download PDF").click()
            with fitz.open(stream=out.value.path().read_bytes(),filetype="pdf") as actual:
                assert len(actual)==2
                for i,n in enumerate((2,0)):
                    a,b=actual[i],original[n]
                    assert (a.rotation,tuple(a.cropbox),a.get_text())==(b.rotation,tuple(b.cropbox),b.get_text())
                    assert a.get_pixmap().samples==b.get_pixmap().samples
    wasm=sum(u.endswith("/qpdf-core.wasm") for _,u in requests)
    loader=sum(u.endswith("/prototype-assets.worker.js") for _,u in requests)
    if candidate:
        assert (wasm,loader)==(1,1),(wasm,loader)
        page.locator("#pages").fill("9")
        expect(page.locator("#pages")).to_have_attribute("aria-invalid","true")
        expect(s).to_contain_text("outside")
        expect(page.get_by_role("link",name="Download PDF")).to_be_hidden()
        page.locator("#pages").fill("3,1")
        expect(page.locator("#pages")).to_have_attribute("aria-invalid","false")
        page.get_by_role("button",name="Create PDF").click()
        expect(s).to_have_text("PDF ready to download.",timeout=13000)
    page.get_by_role("button",name="Preview first output page").click()
    expect(s).to_have_text("Page preview ready.",timeout=13000)
    record(page,dest/"pdf",axe)
    assert all(method=="GET" and (url.startswith(origin+"/") or url.startswith("blob:")) for method,url in requests),requests
    ctx.close()
    cleaned_pss=browser_pss()
    return {"navigation":ready,"wasm_requests_after_five_exports":wasm,"asset_worker_starts":loader,
            "copy_runs_ms":[round(t["ms"],1) for t in times],"median_copy_ms":round(median(t["ms"] for t in times),1),
            "max_ui_timer_gap_ms":round(max(t["max_gap_ms"] for t in times),1),
            "browser_pss_idle_mib":idle_pss,"browser_pss_sampled_max_mib":max(pss,default=None),
            "browser_pss_after_context_close_mib":cleaned_pss}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path);p.add_argument("after",type=Path,nargs="?")
    p.add_argument("--evidence",type=Path,required=True);p.add_argument("--exe");p.add_argument("--axe",type=Path)
    a=p.parse_args()
    a.evidence.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as d,sync_playwright() as pw,pw.chromium.launch(executable_path=a.exe) as browser:
        fixture=Path(d)/"specimens.pdf"
        sample_pdf(fixture)
        data={"browser":browser.version}
        for label,root in (("before",a.before),("after",a.after)):
            if not root:continue
            target=a.evidence/label
            target.mkdir(exist_ok=True)
            server,origin=serve(root)
            try:data[label]=measure(browser,origin,fixture,target,label=="after",a.axe)
            finally:server.shutdown()
        (a.evidence/"comparison.json").write_text(json.dumps(data,indent=2))
        print("USABILITY_COMPARISON",json.dumps(data),flush=True)

if __name__=="__main__":main()
