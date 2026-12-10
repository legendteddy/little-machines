# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify real downloads from an unpublished build or a separately approved live release."""
import argparse
import csv
from datetime import datetime
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import warnings
import runpy
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile
from xml.etree import ElementTree as ET

import ezdxf
from PIL import Image
from openpyxl import Workbook, load_workbook
from playwright.sync_api import expect, sync_playwright
import xlsxwriter

file=runpy.run_path(str(Path(__file__).with_name("delimited-matrix.py")))["file"]
S="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

def fixtures(folder):
    shared=folder/"shared.xlsx"
    with xlsxwriter.Workbook(shared) as wb:
        ws=wb.add_worksheet("Inventory")
        ws.write_string("A1","0007")
        ws.write_string("B1","12345678901234567890")
        ws.write_string("D1","  中文𠀀\nnext  ")
        ws.write_number("A3",7,wb.add_format({"num_format":"0000"}))
        ws.write_number("B3",46001,wb.add_format({"num_format":"yyyy-mm-dd"}))
        ws.write_boolean("C3",True)
        ws.write_string("D3","=1+2")
        ws.write_string("E3","_x0041_")
        ws.write_rich_string("F3","a",wb.add_format({"bold":True}),"β","c")
        other=wb.add_worksheet("Second")
        other.write_string("A1",'<script>literal</script>')
        wb.add_worksheet("Hidden").hide()
    expected=[["0007","12345678901234567890","","  中文𠀀\nnext  "],[],["7","46001","TRUE","=1+2","_x0041_","aβc"]]
    check=load_workbook(shared)
    try:
        assert check["Inventory"]["A1"].value==expected[0][0]
        assert check["Inventory"]["B1"].value==expected[0][1]
        assert check["Inventory"]["B3"].is_date
        assert check["Inventory"]["D3"].data_type=="s"
        assert check["Hidden"].sheet_state=="hidden"
    finally:check.close()
    with ZipFile(shared) as zip:
        assert "xl/sharedStrings.xml" in zip.namelist() and zip.testzip() is None
        sheet=ET.fromstring(zip.read("xl/worksheets/sheet1.xml"))
        assert sheet.find(".//"+S+"c[@r='B3']/"+S+"v").text=="46001"

    inline=folder/"inline.xlsx"
    w=Workbook(iso_dates=True);s=w.active;s.title="Typed dates"
    s["A1"]="";s["B1"]=datetime(2026,12,10,9,30)
    s["A2"]="  trailing & < >  ";s["C2"]=-12.5
    w.save(inline)
    inline_expected=[["","2026-12-10T09:30:00"],["  trailing & < >  ","","-12.5"]]
    formula=folder/"formula.xlsx"
    with xlsxwriter.Workbook(formula) as w:
        s=w.add_worksheet("Reject");s.write_formula("A1","=1+2",None,3)
        s=w.add_worksheet("Usable");s.write_string("A1","safe")
    w=Workbook();w.active["A1"]="&"*32767;w.save(folder/"entity-bound.xlsx")
    w=Workbook();w.active["A1"]="visible";w.active["IW1"]="too wide";w.save(folder/"wide.xlsx")
    w=Workbook();w.active["A1"]="visible";w.active.row_dimensions[1].hidden=True;w.save(folder/"hidden.xlsx")
    w=Workbook();w.active["A1"]="visible";w.active.merge_cells("A1:B2");w.save(folder/"merged.xlsx")
    w=Workbook(write_only=True);s=w.create_sheet("Large")
    for n in range(16000):s.append([str(n),"  significant 中文  "])
    w.save(folder/"large.xlsx")
    return expected,inline_expected

def modified(blob,part,change):
    out=BytesIO()
    with ZipFile(BytesIO(blob)) as src,ZipFile(out,"w",ZIP_DEFLATED) as dest:
        for name in src.namelist():
            v=src.read(name)
            dest.writestr(name,change(v) if name==part else v)
    return out.getvalue()

def extra_part(blob,name,data):
    out=BytesIO()
    with warnings.catch_warnings(),ZipFile(BytesIO(blob)) as src,ZipFile(out,"w",ZIP_DEFLATED) as dest:
        warnings.simplefilter("ignore",UserWarning)
        for item in src.namelist():dest.writestr(item,src.read(item))
        dest.writestr(name,data)
    return out.getvalue()

def run(origin,flavor,evidence,libreoffice=False,quick=False,executable=None):
    evidence.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        folder=Path(temp)
        expected,inline_expected=fixtures(folder)
        browser=({"chrome":lambda:pw.chromium.launch(channel="chrome"),"edge":lambda:pw.chromium.launch(channel="msedge"),
            "chromium":lambda:pw.chromium.launch(executable_path=executable),"firefox":pw.firefox.launch,"webkit":pw.webkit.launch}[flavor])()
        ctx=browser.new_context(accept_downloads=True,service_workers="block",viewport={"width":1280,"height":900})
        ctx.set_default_timeout(15000)
        outside=[];errors=[]
        def routes(route):
            req=route.request
            if req.method=="GET" and (req.url.startswith(origin+"/") or req.url.startswith("blob:"+origin+"/")):
                route.continue_()
            else:outside.append(req.url);route.abort()
        ctx.route("**/*",routes)
        ctx.add_init_script("""(()=>{const W=window.Worker;
          window.qa={active:0,cancel:null};
          window.Worker=class extends W{
            constructor(...args){super(...args);this.data=String(args[0]).endsWith('delimited.worker.mjs');
              if(this.data){qa.active++;this.addEventListener('message',({data})=>{
                if(data?.kind==='progress'&&data.stage===qa.cancel){
                  qa.cancel=null;document.querySelector('#cancel').click();
                }
              });}
            }
            terminate(){if(this.data){this.data=false;qa.active--;}return super.terminate();}
          };
        })()""")
        page=ctx.new_page();page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(origin+"/converter/")
        source=page.locator("#source")
        job=page.locator(".job")
        target=page.locator(".target")
        sheet=page.locator("#workbook-sheet")
        convert=page.locator("#convert")
        def upload(name,blob=None,state="ready"):
            t=perf_counter()
            source.set_input_files(file((folder/name).read_bytes() if blob is None else blob,name))
            try:expect(job).to_have_attribute("data-state",state)
            except AssertionError:
                print("XLSX_IMPORT_SOURCE_STATE",name,job.get_attribute("data-state"),job.locator(".job-status").inner_text(),flush=True)
                raise
            return round((perf_counter()-t)*1000,1)
        def download(selector="#download"):
            with page.expect_download() as dl:page.locator(selector).click()
            return dl.value.path().read_bytes()
        def parse(data,fmt):
            text=data.decode("utf-8")
            return json.loads(text) if fmt=="json" else list(csv.reader(StringIO(text,newline=""),delimiter="," if fmt=="csv" else "\t",strict=True))
        times={}
        for fmt in ("csv","tsv","json"):
            load_ms=upload("shared.xlsx")
            expect(sheet).to_have_value("0")
            target.select_option("table-"+fmt)
            t=perf_counter();convert.click();expect(job).to_have_attribute("data-state","done")
            data=download()
            assert parse(data,fmt)==expected,(fmt,parse(data,fmt))
            if fmt!="json":
                assert b"=1+2" in data
                record=json.loads(download("#report"))
                assert "evaluate formulas" in " ".join(record["details"]["warnings"])
            else:assert all(isinstance(v,str) for row in parse(data,fmt) for v in row)
            times[fmt]={"preview_ms":load_ms,"conversion_download_ms":round((perf_counter()-t)*1000,1),
                        "output_bytes":len(data),"sha256":sha256(data).hexdigest()}
        assert sheet.locator("option").nth(2).evaluate("(option) => option.disabled")
        sheet.select_option("1");expect(job).to_have_attribute("data-state","ready")
        expect(page.locator("#data-preview td").first).to_have_text("<script>literal</script>")
        assert page.locator("#data-preview script").count()==0
        expect(page.locator("#download")).to_be_hidden()
        convert.click();expect(job).to_have_attribute("data-state","done")
        assert parse(download(),"json")==[["<script>literal</script>"]]
        upload("inline.xlsx");target.select_option("table-json");convert.click()
        expect(job).to_have_attribute("data-state","done")
        assert parse(download(),"json")==inline_expected
        if not quick:
            upload("entity-bound.xlsx");target.select_option("table-json");convert.click()
            expect(job).to_have_attribute("data-state","done")
            assert parse(download(),"json")==[["&"*32767]]
            upload("formula.xlsx",state="failed");expect(job).to_contain_text("Cached formula values are not used")
            sheet.select_option("1");expect(job).to_have_attribute("data-state","ready")
            for name,message in [("wide.xlsx","limit"),("hidden.xlsx","Unhide"),("merged.xlsx","Merged")]:
                upload(name,state="failed");expect(job).to_contain_text(message)
            b=(folder/"shared.xlsx").read_bytes();part="xl/worksheets/sheet1.xml"
            for bad,message in [
                (extra_part(b,part,b"duplicate"),"Duplicate"),
                (extra_part(b,"../untrusted.xml",b"no extraction"),"archive path"),
                (extra_part(b,"xl/oversize.xml",b" "*((8<<20)+1)),"expanded-size"),
                (modified(b,part,lambda x:x.replace(b"<sheetData>",b"<sheetData>\xff",1)),"XML"),
                (b"PK\x03\x04broken","XLSX"),
                (modified(b,part,lambda x:x.replace(b"<worksheet ",b"<!DOCTYPE worksheet><worksheet ",1)),"XML"),
                (modified(b,part,lambda x:x.replace(b'<v>0</v>',b'<v>99999</v>',1)),"structure"),
                (modified(b,"xl/_rels/workbook.xml.rels",lambda x:x.replace(b'Target="',b'TargetMode="External" Target="',1)),"External"),
            ]:
                upload("invalid.xlsx",bad,state="failed");expect(job).to_contain_text(message)
                expect(page.locator("#download")).to_be_hidden()
        if libreoffice:
            output=folder/"lo";output.mkdir()
            version=subprocess.check_output(["libreoffice","--version"],text=True,timeout=15).strip()
            values=folder/"values-only.xlsx"
            # Identifiers and formula-shaped text are strings in this separate
            # fixture. Calc rewrites genuine Boolean cells as formulas on save.
            lo_expected=[["0007","12345678901234567890","","  中文𠀀\nnext  "],[],
                         ["7","46001","TRUE","=1+2"]]
            with xlsxwriter.Workbook(values) as book:
                ws=book.add_worksheet("Values")
                for key,value in [("A1","0007"),("B1","12345678901234567890"),
                                  ("D1","  中文𠀀\nnext  "),("C3","TRUE"),("D3","=1+2")]:
                    ws.write_string(key,value)
                ws.write_number("A3",7,book.add_format({"num_format":"0000"}))
                ws.write_number("B3",46001,book.add_format({"num_format":"yyyy-mm-dd"}))
                book.add_worksheet("Second")
            subprocess.run(["libreoffice",f"-env:UserInstallation={(folder/'lo-profile').as_uri()}","--headless",
                "--convert-to","xlsx:Calc MS Excel 2007 XML","--outdir",str(output),str(folder/"shared.xlsx"),str(values)],
                check=True,capture_output=True,timeout=60)

            # Reproduce run 48511224341 exactly at the OOXML boundary: C3
            # contains TRUE() with a cached 1 after LibreOffice re-saves it.
            forbidden=(output/"shared.xlsx").read_bytes()
            with ZipFile(folder/"shared.xlsx") as before,ZipFile(BytesIO(forbidden)) as after:
                part="xl/worksheets/sheet1.xml"
                before_cell=ET.fromstring(before.read(part)).find(".//"+S+"c[@r='C3']")
                after_cell=ET.fromstring(after.read(part)).find(".//"+S+"c[@r='C3']")
                assert before_cell.get("t")=="b" and before_cell.find(S+"f") is None
                assert after_cell.find(S+"f").text=="TRUE()" and after_cell.find(S+"v").text=="1"
                assert after.testzip() is None
            upload("lo-boolean-resaved.xlsx",forbidden,state="failed")
            msg=job.locator(".job-status").inner_text()
            assert "Cached formula values are not used" in msg,msg
            expect(page.locator("#download")).to_be_hidden()
            sheet.select_option("1");expect(job).to_have_attribute("data-state","ready")
            patched=(output/values.name).read_bytes()
            with ZipFile(BytesIO(patched)) as z:
                assert z.testzip() is None
                root=ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
                assert not root.findall(".//"+S+"f")
                assert root.find(".//"+S+"c[@r='A3']/"+S+"v").text=="7"
                assert root.find(".//"+S+"c[@r='B3']/"+S+"v").text=="46001"
            verifier=load_workbook(BytesIO(patched),read_only=True)
            try:
                ws=verifier["Values"]
                assert [(ws[k].value,ws[k].data_type) for k in ["A1","B1","D1","C3","D3"]]==[
                    ("0007","s"),("12345678901234567890","s"),("  中文𠀀\nnext  ","s"),("TRUE","s"),("=1+2","s")]
            finally:verifier.close()
            lo_times={}
            for fmt in ("csv","tsv","json"):
                start=perf_counter()
                upload("lo-values-only.xlsx",patched)
                target.select_option("table-"+fmt);convert.click()
                expect(job).to_have_attribute("data-state","done")
                data=download()
                assert parse(data,fmt)==lo_expected,(fmt,parse(data,fmt),lo_expected)
                lo_times[fmt]={"output_bytes":len(data),"sha256":sha256(data).hexdigest(),
                               "load_to_download_ms":round((perf_counter()-start)*1000,1)}
            lo={"version":version,"formula_fixture_sha256":sha256(forbidden).hexdigest(),
                "values_fixture_sha256":sha256(patched).hexdigest(),"rejection":msg,"directions":lo_times}
            print("XLSX_IMPORT_LIBREOFFICE "+json.dumps(lo),flush=True)
        else:version=None;lo=None
        upload("shared.xlsx")
        sheet.focus();expect(sheet).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.locator("#workbook-extraction summary")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#workbook-policy")).to_be_visible()
        page.keyboard.press("Enter")
        expect(page.locator("#workbook-policy")).to_be_hidden()
        a11y=None
        axe=Path("/tmp/product-a11y/node_modules/axe-core/axe.min.js")
        if flavor=="chromium" and axe.is_file():
            page.evaluate(axe.read_text(encoding="utf-8"))
            a11y=page.evaluate("""async()=>{const r=await axe.run('#data-options',{
              runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}
            });return {passes:r.passes.length,violations:r.violations.map(v=>v.id),incomplete:r.incomplete.map(v=>v.id)}}""")
            assert not a11y["violations"],a11y
        for w,h,name in [(1280,900,"desktop"),(768,1024,"tablet"),(390,844,"mobile")] if flavor=="chromium" else []:
            page.set_viewport_size({"width":w,"height":h})
            assert page.evaluate("innerWidth")==w
            page.screenshot(path=str(evidence/f"xlsx-import-{name}.png"),full_page=True,animations="disabled")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),name
        page.set_viewport_size({"width":1280,"height":900})
        if not quick:
            for stage in ("parsing","serialising"):
                preview=upload("large.xlsx")
                page.evaluate("(s)=>qa.cancel=s",stage);convert.click()
                expect(job).to_have_attribute("data-state","cancelled")
                assert page.evaluate("qa.active")==0
                expect(page.locator("#download")).to_be_hidden()
                t=perf_counter();job.locator(".retry").click();expect(job).to_have_attribute("data-state","done")
                decoded=parse(download(),"csv");assert len(decoded)==16000 and decoded[-1]==["15999","  significant 中文  "]
                times[stage]={"large_preview_ms":preview,"retry_ms":round((perf_counter()-t)*1000,1)}
            job.locator(".remove").click();assert page.evaluate("qa.active")==0
        img=BytesIO();Image.new("RGB",(20,20),"red").save(img,format="PNG")
        drawing=ezdxf.new("R2000");drawing.units=4;drawing.modelspace().add_line((0,0),(50,100))
        dxf=folder/"draw.dxf";drawing.saveas(dxf)
        page.goto(origin+"/converter/");page.locator("#workspace").click()
        source.set_input_files([file((folder/"shared.xlsx").read_bytes(),"book.xlsx"),
            file(b"a,b\r\nx,y\r\n","table.csv"),file(img.getvalue(),"image.png"),file(dxf.read_bytes(),"draw.dxf")])
        expect(job.nth(0).locator(".target")).to_have_value("table-csv")
        expect(job.nth(1).locator(".target")).to_have_value("table-tsv")
        expect(job.nth(2).locator(".target")).to_have_value("image-webp")
        page.locator("#allow-lab").check();job.nth(3).locator(".target").select_option("dxf-svg")
        convert.click();expect(page.locator("#queue-count")).to_contain_text("4 complete")
        with ZipFile(BytesIO(download("#download-zip"))) as z:
            assert z.testzip() is None and len(z.namelist())==4
            for i,n in enumerate(z.namelist()):assert z.read(n)==download(f".job:nth-child({i+1}) .job-download")
            assert parse(z.read(z.namelist()[0]),"csv")==expected
        assert not outside and not errors,(outside,errors)
        result={"browser":flavor,"version":browser.version,"directions":"3/3","libreoffice":lo,"keyboard_worksheet_controls":True,"scoped_axe":a11y,"timings":times}
        print("XLSX_IMPORT "+json.dumps(result),flush=True)
        (evidence/f"{flavor}.json").write_text(json.dumps(result,indent=2)+"\n")
        browser.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("origin");p.add_argument("browser");p.add_argument("output",type=Path)
    p.add_argument("--libreoffice",action="store_true");p.add_argument("--quick",action="store_true");p.add_argument("--executable")
    a=p.parse_args();run(a.origin.rstrip("/"),a.browser,a.output,a.libreoffice,a.quick,a.executable)
