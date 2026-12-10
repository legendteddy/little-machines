# SPDX-License-Identifier: GPL-3.0-or-later
"""Hosted UI qualification, using independent Python csv parsing and real downloads."""
import argparse
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import time
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import ezdxf
from PIL import Image
from playwright.sync_api import expect, sync_playwright

# Independent generator and parser; records with zero fields are distinct from one empty field.
def reference(raw, delim):
    return list(csv.reader(StringIO(raw.decode("utf-8-sig"),newline=""),delimiter=delim,strict=True))

def fixture(rows, delim, bom=False, ending="\r\n"):
    out=StringIO(newline="")
    csv.writer(out,delimiter=delim,lineterminator=ending).writerows(rows)
    return (b"\xef\xbb\xbf" if bom else b"")+out.getvalue().encode()

def file(raw, name):
    return {"name":name,"mimeType":"application/octet-stream","buffer":raw}

def run(origin, flavor, output, include_json=False):
    rows=[["ID","Name","Name","","Notes"],["000123","中文","  spaced  ","2026-12-10","1.230"],
          ["123456789012345678901","a,b","c\td",'quote "inside"',"line 1\r\nline 2"],
          ["=1+2","  @formula","-003",'<script>unsafe</script>',"😄"],
          [],[""],["a",""],["001","\ufeffliteral","\nline"]]
    source_csv=fixture(rows,",",True)
    source_tsv=fixture(rows,"\t",False)
    assert reference(source_csv,",")==rows and reference(source_tsv,"\t")==rows
    external,errors=[],[]
    output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw,TemporaryDirectory() as td:
        browser=({"chrome":lambda:pw.chromium.launch(channel="chrome"),"edge":lambda:pw.chromium.launch(channel="msedge"),
                  "chromium":pw.chromium.launch,"firefox":pw.firefox.launch,"webkit":pw.webkit.launch}[flavor])()
        ctx=browser.new_context(accept_downloads=True, service_workers="block",viewport={"width":1280,"height":900})
        ctx.set_default_timeout(9000)
        requests=[]
        def route(r):
            if r.request.url.startswith(origin+"/") and r.request.method=="GET" and not r.request.post_data:
                requests.append(r.request.url);r.continue_()
            elif r.request.url.startswith("blob:"+origin+"/"):r.continue_()
            else:external.append(r.request.url);r.abort()
        ctx.route("**/*",route)
        ctx.add_init_script("""(()=>{
          const W=window.Worker, a=window.delQA={workers:0,high:0,urls:new Set(),stages:[],cancel:'',frames:0,worst:0};
          let t=performance.now();setInterval(()=>{const n=performance.now();a.worst=Math.max(a.worst,n-t);t=n;},16);
          const animation=()=>{a.frames++;requestAnimationFrame(animation);};requestAnimationFrame(animation);
          window.Worker=class extends W{
            constructor(...v){super(...v);this.tracked=String(v[0]).endsWith('delimited.worker.mjs');
              if(this.tracked){
                a.workers++;a.high=Math.max(a.high,a.workers);
                this.addEventListener('message',({data:d})=>{
                  if(d.kind==='progress'){
                    a.stages.push(d.stage);
                    if(a.cancel===d.stage){a.cancel='';document.querySelector('#cancel').click();}
                  }
                });
              }
            }
            terminate(){if(this.tracked){this.tracked=false;a.workers--;}return super.terminate();}
          };
          const make=URL.createObjectURL.bind(URL),drop=URL.revokeObjectURL.bind(URL);
          URL.createObjectURL=(v)=>{const u=make(v);a.urls.add(u);return u;};
          URL.revokeObjectURL=(u)=>{a.urls.delete(u);return drop(u);};
        })();""")
        page=ctx.new_page()
        page.on("pageerror",lambda e:errors.append(str(e)))
        base=origin+"/converter/"
        page.goto(base)
        expect(page.locator("html")).to_have_attribute("data-ready","true")
        assert not any("delimited." in r for r in requests)
        val=lambda code:page.evaluate("()=>"+code)
        def upload(raw,name):
            began=time.perf_counter()
            page.locator("#source").set_input_files(file(raw,name))
            expect(page.locator(".job-status")).not_to_have_text("Detecting format…",timeout=12000)
            return round((time.perf_counter()-began)*1000,1)
        def choose(source):
            disclosure=page.locator("#data-settings")
            if disclosure.get_attribute("open") is None:disclosure.locator("summary").click()
            page.locator("#data-source").select_option(source)
        def save(selector,name):
            with page.expect_download() as dl:page.locator(selector).click()
            path=Path(td)/name
            dl.value.save_as(path)
            return path.read_bytes()
        def convert(to, expected):
            started=time.perf_counter()
            page.locator("#convert").click()
            expect(page.locator(".job")).to_have_attribute("data-state","done",timeout=11000)
            expect(page.locator("#result-summary")).to_contain_text("record order checked")
            visible=round((time.perf_counter()-started)*1000,1)
            got=save("#download","out."+to)
            assert not got.startswith(b"\xef\xbb\xbf")
            assert reference(got,"," if to=="csv" else "\t")==expected
            report=json.loads(save("#report","report.json"))
            assert report["output"]["bytes"]==len(got)
            assert report["counts"]["records"]==len(expected)
            return got, visible, report
        upload(source_csv,"records.txt")
        expect(page.locator(".target")).to_have_value("table-tsv")
        expect(page.locator("#loss")).to_contain_text("potentially formula-like cells")
        expect(page.locator("#data-risks")).to_contain_text("different field counts")
        expect(page.locator("#data-preview")).to_contain_text("000123")
        expect(page.locator("#data-preview")).to_contain_text("<script>unsafe</script>")
        assert page.locator("#data-preview script").count()==0
        page.locator("#data-header").focus()
        page.keyboard.press("Space")
        expect(page.locator("#data-header")).to_be_checked()
        assert page.get_by_role("columnheader",name="Name",exact=True).count()==2
        expect(page.locator("#allow-lab")).not_to_be_checked()
        tsv,_,_=convert("tsv",rows)
        if flavor=="chromium":
            for name,w,h in (("desktop",1280,900),("tablet",768,1024),("mobile",390,844)):
                page.set_viewport_size({"width":w,"height":h})
                actual=page.evaluate("innerWidth")
                assert actual==w and page.evaluate("document.documentElement.scrollWidth")<=w,(name,actual)
                if name=="mobile":
                    grid=page.locator("#data-table-wrap")
                    grid.focus()
                    expect(grid).to_be_focused()
                    assert grid.evaluate("e=>e.scrollWidth>e.clientWidth")
                    page.keyboard.press("ArrowRight")
                    # Use the locator's isolated evaluation, not wait_for_function's string eval.
                    for _ in range(30):
                        if grid.evaluate("e=>e.scrollLeft")>0:break
                        time.sleep(.03)
                    assert grid.evaluate("e=>e.scrollLeft")>0,"ArrowRight did not scroll the focused preview"
                    grid.evaluate("e=>e.scrollLeft=0")
                    page.locator("#details-heading").focus()
                    page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=str(output/("table-"+name+".png")),full_page=True,animations="disabled")
            page.set_viewport_size({"width":1280,"height":900})
        upload(source_tsv,"wrong-extension.csv")
        expect(page.locator(".target")).to_have_value("table-csv")
        independent_csv,_,_=convert("csv",rows)
        upload(tsv,"roundtrip.tsv");convert("csv",rows)
        upload(independent_csv,"roundtrip.csv");convert("tsv",rows)
        upload(b"one,two\tthree\n","ambiguous.txt")
        expect(page.locator(".job-status")).to_contain_text("Choose comma or tab")
        expect(page.locator("#convert")).to_be_disabled()
        choose("tsv");convert("csv",[["one,two","three"]])
        choose("csv");convert("tsv",[["one","two\tthree"]])
        upload(b'one\n','column.csv');choose("csv");convert("tsv",[["one"]])
        upload(b'','empty.tsv');choose("tsv");result,_,_=convert("csv",[]);assert result==b""
        upload(b'\xef\xbb\xbf','bom.csv');choose("csv");convert("tsv",[])
        for raw,reason in [(b"bad,\xff","Invalid UTF-8"),(b"a,\x00\n","NUL"),(b'a,"broken',"Unclosed quoted field"),
                           (b'a,"b"tail',"closing quote"),(b'one,two\rnext,record',"lone CR"),
                           (b'x'*65537,"65,536"),(b'x,'*256+b'x',"256 fields"),
                           (b'a,b\n'*50001,"50,000"),(b'x,'*250+b'x\n'+(b'x,'*250+b'x\n')*1000,"250,000")]:
            upload(raw,"malformed.csv")
            if "Choose comma or tab" in page.locator(".job-status").inner_text():choose("csv")
            expect(page.locator(".job-status")).to_contain_text(reason)
            expect(page.locator("#convert")).to_be_disabled()
        page.locator("#source").set_input_files(file(b"0"*2097153,"oversize.csv"))
        expect(page.locator("#intake-note")).to_contain_text("2 MiB")
        expect(page.locator("#convert")).to_be_disabled()
        # Empty binary/JSON files are not part of this converter.
        upload(b'{"a":1,"b":2}',"data.json")
        if page.locator(".job-status").inner_text()!="Format not recognised":
            expect(page.locator(".job-status")).to_contain_text("array of row arrays")
        expect(page.locator("#convert")).to_be_disabled()
        print("DELIMITED_DIALECT",flavor,"both directions, ambiguity, empty and malformed",flush=True)

        # ~2 MiB, ~37k rows, exact external ordering check; cancel at two real worker phases.
        original=["000000","中文","  significant  ",'comma,tab\t',"-001"]
        per_row=fixture([original],",")
        repeat=(2097152-128)//len(per_row)
        assert repeat<50000 and repeat*5<=250000,(repeat,len(per_row))
        big=per_row*repeat
        preview_ms=upload(big,"near-limit.csv")
        expect(page.locator("#data-stats")).to_contain_text("records")
        assert page.locator("#data-preview tbody tr").count()==12

        for stage in ("parsing","serialising"):
            page.evaluate("(stage)=>{delQA.cancel=stage}",stage)
            page.locator("#convert").click()
            expect(page.locator(".job")).to_have_attribute("data-state","cancelled",timeout=10000)
            expect(page.locator("#download")).to_be_hidden()
            assert val("delQA.workers")==0 and val("delQA.stages.at(-1)") in (stage,"serialising"),(stage,val("delQA.stages"))
            # Retry once and download, then reload the same input for the next phase.
            val("(delQA.worst=0)")
            frames_before=val("delQA.frames")
            at_preview=time.perf_counter()
            page.locator(".retry").click()
            expect(page.locator(".job")).to_have_attribute("data-state","done",timeout=13000)
            ready_stats={"conversion_to_result_ms":round((time.perf_counter()-at_preview)*1000,1),
                         "max_timer_gap_ms":round(val("delQA.worst"),1),"animation_frames":val("delQA.frames")-frames_before}
            assert reference(save("#download","retried.tsv"),"\t")==[original]*repeat
            assert val("delQA.workers")==0
            if stage=="parsing":upload(big,"near-limit.csv")
        report=json.loads(save("#report","large-report.json"))
        batch_stats={"input_bytes":len(big),"records":repeat,
                     **ready_stats,
                     "workers_after_retry":val("delQA.workers"),"peak_count_observed":val("delQA.high")}
        page.locator(".remove").click()
        assert val("delQA.urls.size")==0
        print("DELIMITED_LIMITS",flavor,batch_stats,flush=True)

        dxf=ezdxf.new("R2000");dxf.units=4;dxf.modelspace().add_line((0,0),(100,50));dxf.saveas(Path(td)/"test.dxf")
        img=BytesIO();Image.new("RGBA",(12,8),(220,75,2,160)).save(img,"PNG")
        page.goto(base);page.locator("#workspace").click()
        page.locator("#source").set_input_files([file(source_csv,"records.csv"),file(img.getvalue(),"raster.png"),
                                                file((Path(td)/"test.dxf").read_bytes(),"drawing.dxf")])
        items=page.locator(".job")
        expect(items.nth(0).locator(".target")).to_have_value("table-tsv")
        expect(items.nth(1).locator(".target")).to_have_value("image-webp")
        expect(items.nth(2).locator(".target")).to_be_disabled()
        page.locator("#allow-lab").check();items.nth(2).locator(".target").select_option("dxf-svg")
        at=time.perf_counter();page.locator("#convert").click()
        expect(page.locator("#queue-count")).to_contain_text("3 complete",timeout=16000)
        batch_ms=round((time.perf_counter()-at)*1000,1)
        try:zip_bytes=save("#download-zip","mixed.zip")
        except Exception as failure:raise AssertionError(page.locator("#zip-status").inner_text()) from failure
        with ZipFile(BytesIO(zip_bytes)) as archive:
            assert archive.testzip() is None
            assert archive.namelist()==["records-converted.tsv","raster-converted.webp","drawing-converted.svg"]
            assert reference(archive.read(archive.namelist()[0]),"\t")==rows
            for i,n in enumerate(archive.namelist(),1):
                assert archive.read(n)==save(f".job:nth-child({i}) .job-download",f"entry-{i}")
        assert not external and not errors,(external,errors)
        result={"browser":flavor,"version":browser.version,"directions":"2/2 plus independent round trips",
                "large_preview_ready_ms":preview_ms,"large_worker_ms":report["timings"],"limits":batch_stats,
                "mixed_batch_ms":batch_ms,"external_requests":len(external)}
        if include_json:
            page.goto(base)
            structured=[rows[0],*rows[1:],["__proto__","constructor","prototype","false","null"],
                        ["0007","900719925474099312345","𠀀","a\n b","\u0001"]]
            for src,sep in (("csv",","),("tsv","\t")):
                upload(fixture(structured,sep,True),"source."+src)
                page.locator(".target").select_option("table-json")
                expect(page.locator("#loss")).to_contain_text("Every field becomes a JSON string")
                page.locator("#convert").click()
                expect(page.locator(".job")).to_have_attribute("data-state","done")
                got=save("#download","data.json")
                assert not got.startswith(b"\xef\xbb\xbf") and json.loads(got)==structured
                rec=json.loads(save("#report","structured.json"))
                assert rec["output"]["representation"]=="array-of-string-arrays"
                expect(page.locator("#data-preview")).to_contain_text("<script>")
                assert page.locator("#data-preview script").count()==0
                assert val("Object.prototype.polluted===undefined")
            if flavor=="chromium":
                for name,w,h in (("desktop",1280,900),("tablet",768,1024),("mobile",390,844)):
                    page.set_viewport_size({"width":w,"height":h})
                    assert page.evaluate("innerWidth")==w and page.evaluate("document.documentElement.scrollWidth")<=w
                    page.screenshot(path=str(output/("json-"+name+".png")),full_page=True,animations="disabled")
                page.set_viewport_size({"width":1280,"height":900})
            first=b"\xef\xbb\xbf"+json.dumps(structured,ensure_ascii=False,indent=1).encode()
            for to,result_sep in (("csv",","),("tsv","\t")):
                upload(first,"neutral.txt")
                expect(page.locator(".job-status")).to_contain_text("Tabular JSON")
                page.locator(".target").select_option("table-"+to)
                expect(page.locator("#loss")).to_contain_text("potentially formula-like")
                raw,_,_=convert(to,structured)
                assert reference(raw,result_sep)==structured
                upload(raw,"roundtrip."+to)
                page.locator(".target").select_option("table-json")
                page.locator("#convert").click()
                expect(page.locator(".job")).to_have_attribute("data-state","done")
                assert json.loads(save("#download","roundtrip.json"))==structured
            upload(b"[]","empty.json")
            empty,_,_=convert("csv",[]);assert not empty
            upload(b'','empty.tsv');choose("tsv")
            page.locator(".target").select_option("table-json");page.locator("#convert").click()
            expect(page.locator(".job")).to_have_attribute("data-state","done")
            assert json.loads(save("#download","empty.json"))==[]
            rejet=[
                (b'[["__proto__",{"polluted":"yes"}]]',"must be strings"),
                (b'{"a":"1","a":"2"}',"array of row arrays"),
                (b'[{"__proto__":{"polluted":"yes"}}]',"array of row arrays"),
                (b'[[null]]',"must be strings"),(b'[[true]]',"must be strings"),
                (b'[[1234567890123456789012345]]',"must be strings"),
                (b'[[["nested"]]]',"must be strings"),
                (b'[["a",]]',"must be strings"),(b'["a"]',"array of row arrays"),
                (b'[["\\uD800"]]',"Unpaired Unicode"),(b'[["\\uDC00"]]',"Unpaired Unicode"),
                (b'[["\\u0000"]]',"NUL"),(b'[["x\xff"]]',"Invalid UTF-8"),
                (b'[["broken',"Unclosed JSON string"),(b'[]junk',"Unexpected content"),
                (b'[["'+b'a'*65537+b'"]]',"65,536"),
                (b'['*12000+b']'*12000,"must be strings"),
            ]
            for raw,reason in rejet:
                upload(raw,"malformed.json")
                expect(page.locator(".job-status")).to_contain_text(reason)
                expect(page.locator("#convert")).to_be_disabled()
            assert val("Object.prototype.polluted===undefined")
            # A valid delimited source may expand on JSON escaping; refuse before any download.
            growth=("\u0001"*60000+"\n").encode()*8
            upload(growth,"crosses-limit.csv");choose("csv")
            page.locator(".target").select_option("table-json");page.locator("#convert").click()
            expect(page.locator("#data-reimport")).to_contain_text("cannot be re-imported")
            grown=save("#download","grown.json")
            assert 2097152<len(grown)<4194304 and json.loads(grown)==[["\u0001"*60000]]*8
            page.locator("#source").set_input_files(file(grown,"grown.json"))
            expect(page.locator("#intake-note")).to_contain_text("2 MiB")
            output_heavy=("\u0001"*60000+"\n").encode()*16
            upload(output_heavy,"escape-expansion.csv");choose("csv")
            page.locator(".target").select_option("table-json");page.locator("#convert").click()
            expect(page.locator(".job-status")).to_contain_text("4 MiB")
            expect(page.locator("#download")).to_be_hidden()

            large_row=["00007", "中文𠀀", "  preserved  ",'quoted\tcell',"x"*30]
            unit=json.dumps(large_row,ensure_ascii=False,separators=(",",":")).encode()
            n=min(40000,(2097152-32)//(len(unit)+1))
            assert n*len(large_row)<=250000
            big_json=b"["+b",".join([unit]*n)+b"]"
            assert 2000000<len(big_json)<2097152,len(big_json)
            jpreview=upload(big_json,"near-limit.json")
            expect(page.locator(".target")).to_have_value("table-csv")
            assert page.locator("#data-preview tbody tr").count()==12
            phases={}
            for stage in ("parsing","serialising"):
                page.evaluate("(s)=>{delQA.cancel=s}",stage)
                page.locator("#convert").click()
                expect(page.locator(".job")).to_have_attribute("data-state","cancelled")
                assert val("delQA.workers")==0
                expect(page.locator("#download")).to_be_hidden()
                val("(delQA.worst=0)")
                at=time.perf_counter();page.locator(".retry").click()
                expect(page.locator(".job")).to_have_attribute("data-state","done")
                phases[stage]={"retry_result_ms":round((time.perf_counter()-at)*1000,1),"worst_gap_ms":round(val("delQA.worst"),1)}
                assert reference(save("#download","near.csv"),",")==[large_row]*n
                if stage=="parsing":upload(big_json,"near-limit.json")
            jreport=json.loads(save("#report","near-report.json"))
            page.locator(".remove").click()
            assert val("[delQA.workers,delQA.urls.size]")==[0,0]
            page.goto(base);page.locator("#workspace").click()
            page.locator("#source").set_input_files([file(source_csv,"records.csv"),file(first,"tabular.json"),
                file(img.getvalue(),"raster.png"),file((Path(td)/"test.dxf").read_bytes(),"drawing.dxf")])
            items=page.locator(".job")
            expect(items.nth(0).locator(".target")).to_have_value("table-tsv")
            expect(items.nth(1).locator(".target")).to_have_value("table-csv")
            expect(items.nth(2).locator(".target")).to_have_value("image-webp")
            expect(items.nth(3).locator(".target")).to_be_disabled()
            items.nth(0).locator(".target").select_option("table-json")
            items.nth(1).locator(".target").select_option("table-tsv")
            page.locator("#allow-lab").check();items.nth(3).locator(".target").select_option("dxf-svg")
            t=time.perf_counter();page.locator("#convert").click()
            expect(page.locator("#queue-count")).to_contain_text("4 complete",timeout=16000)
            mixed_ms=round((time.perf_counter()-t)*1000,1)
            with ZipFile(BytesIO(save("#download-zip","json-mixed.zip"))) as z:
                assert z.namelist()==["records-converted.json","tabular-converted.tsv","raster-converted.webp","drawing-converted.svg"]
                assert z.testzip() is None
                assert json.loads(z.read(z.namelist()[0]))==rows
                assert reference(z.read(z.namelist()[1]),"\t")==structured
                for idx,nm in enumerate(z.namelist(),1):
                    assert z.read(nm)==save(f".job:nth-child({idx}) .job-download",f"json-entry-{idx}")
            result["json"]={"directions":"4/4","near_input_bytes":len(big_json),"near_records":n,"preview_ms":jpreview,
                            "worker_ms":jreport["timings"],"phase_retries":phases,"mixed_4_file_batch_ms":mixed_ms,
                            "workers_after_removal":0,"external_requests":len(external)}
            assert not external and not errors,(external,errors)
            print("TABULAR_JSON_MATRIX "+json.dumps({"browser":flavor,"version":browser.version,**result["json"]}),flush=True)
        print("DELIMITED_MATRIX "+json.dumps(result),flush=True)
        (output/(flavor+".json")).write_text(json.dumps(result,indent=2)+"\n")
        browser.close()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("origin");parser.add_argument("browser");parser.add_argument("output",type=Path)
    parser.add_argument("--include-json",action="store_true")
    a=parser.parse_args();run(a.origin.rstrip("/"),a.browser,a.output,a.include_json)
