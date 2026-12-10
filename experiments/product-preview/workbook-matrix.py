# SPDX-License-Identifier: GPL-3.0-or-later
"""Check actual XLSX downloads with independent ZIP, XML, openpyxl and LibreOffice."""
import argparse
from hashlib import sha256
import json
from io import BytesIO
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
import time
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import ezdxf
from openpyxl import load_workbook
from openpyxl.utils.cell import get_column_letter
from PIL import Image
from playwright.sync_api import expect, sync_playwright

shared=runpy.run_path(str(Path(__file__).with_name("delimited-matrix.py")))
fixture,file=shared["fixture"],shared["file"]
HEADS=["[Content_Types].xml","_rels/.rels","xl/workbook.xml",
       "xl/_rels/workbook.xml.rels","xl/worksheets/sheet1.xml"]
S="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
P="{http://schemas.openxmlformats.org/package/2006/relationships}"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships/"

def validate(data,rows):
    assert len(data)<=4*1024**2 and data.startswith(b"PK\x03\x04")
    with ZipFile(BytesIO(data)) as archive:
        assert archive.namelist()==HEADS and archive.testzip() is None
        assert all(n.compress_type==0 and not n.flag_bits&1 for n in archive.infolist())
        contents={name:archive.read(name) for name in HEADS}
    for xml in contents.values():assert b"<!DOCTYPE" not in xml and b"<!ENTITY" not in xml
    parsed={name:ET.fromstring(xml) for name,xml in contents.items()}
    for key,target,kind in [("_rels/.rels","xl/workbook.xml","officeDocument"),
                           ("xl/_rels/workbook.xml.rels","worksheets/sheet1.xml","worksheet")]:
        part=parsed[key]
        assert part.tag==P+"Relationships" and len(part)==1 and part[0].tag==P+"Relationship"
        assert part[0].attrib=={"Id":"rId1","Target":target,"Type":R+kind}
    manifest=parsed["[Content_Types].xml"]
    assert len(manifest)==4 and {item.attrib.get("PartName") for item in manifest if "PartName" in item.attrib}=={"/xl/workbook.xml","/xl/worksheets/sheet1.xml"}
    wb=parsed["xl/workbook.xml"]
    assert [node.tag for node in wb]==[S+"sheets"]
    assert wb.find(S+"sheets/"+S+"sheet").attrib=={"name":"Data","sheetId":"1","{"+R.rstrip("/")+"}id":"rId1"}
    sheet=parsed["xl/worksheets/sheet1.xml"]
    assert [node.tag for node in sheet]==[S+"dimension",S+"sheetData"]
    coord="A1" if not rows else f"A1:{get_column_letter(max(map(len,rows)))}{len(rows)}"
    assert sheet[0].attrib=={"ref":"A1" if coord=="A1:A1" else coord}
    actual_rows=list(sheet[1]);assert len(actual_rows)==len(rows)
    for rownum,(element,expected) in enumerate(zip(actual_rows,rows),1):
        assert element.tag==S+"row" and element.attrib=={"r":str(rownum)} and len(element)==len(expected)
        for i,(cell,want) in enumerate(zip(element,expected),1):
            assert cell.tag==S+"c" and cell.attrib=={"r":f"{get_column_letter(i)}{rownum}","t":"inlineStr"}
            assert len(cell)==len(cell[0])==1 and cell[0].tag==S+"is" and cell[0][0].tag==S+"t"
            assert cell[0][0].attrib=={"{http://www.w3.org/XML/1998/namespace}space":"preserve"}
            assert (cell[0][0].text or "")==want,(rownum,i,cell[0][0].text,want)
    # Second independent check: spreadsheet parser must not turn text into types or formulas.
    book=load_workbook(BytesIO(data),read_only=True,data_only=False,keep_links=True)
    try:
        assert book.sheetnames==["Data"] and not book._external_links
        ws=book["Data"]
        actual=list(ws.iter_rows(min_row=1,max_row=len(rows),max_col=max(map(len,rows),default=1))) if rows else []
        assert len(actual)==len(rows)
        for i,(cells,expected) in enumerate(zip(actual,rows),1):
            assert [(c.value,c.data_type) for c in cells[:len(expected)]]==[(v,"s") for v in expected],i
            assert all(c.value is None for c in cells[len(expected):])
    finally:book.close()

def libreoffice(path,dest):
    tool=["libreoffice",f"-env:UserInstallation={(dest/'lo-profile').as_uri()}","--headless"]
    version=subprocess.run(["libreoffice","--version"],check=True,capture_output=True,text=True,timeout=10).stdout.strip()
    ods=dest/"ods";ods.mkdir()
    out=subprocess.run(tool+["--convert-to","ods","--outdir",str(ods),str(path)],capture_output=True,text=True,timeout=45)
    result=ods/(path.stem+".ods")
    assert out.returncode==0 and result.is_file(),(out.stdout,out.stderr)
    with ZipFile(result) as archive:tree=ET.fromstring(archive.read("content.xml"))
    t="{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
    tx="{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    office="{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    tables=tree.findall(".//"+t+"table")
    assert len(tables)==1 and tables[0].get(t+"name")=="Data"
    actual=list(tables[0].findall(t+"table-row"))
    cells=list(actual[1]);expected=["0007","12345678901234567890","中文𠀀","2026-12-10","3.50","=1+2"]
    assert len(cells)>=len(expected) and all((c.get(office+"value-type")=="string" and c.get(t+"formula") is None) for c in cells[:len(expected)])
    assert ["".join(c.find(tx+"p").itertext()) for c in cells[:len(expected)]]==expected
    assert not any(e.get(t+"formula") for e in tree.iter())
    return version

def run(origin,flavor,output,run_lo=False):
    rows=[["ID","ID","","Date","Price","Expression"],["0007","12345678901234567890","中文𠀀","2026-12-10","3.50","=1+2"],
          ["<script>literal</script>","  preserved  ","a\r\nb",'a "quote"',""],["short"],[""],
          ["日本語 · العربية · हिन्दी","A < B & C > D","😀"]]
    sources={f:fixture(rows,sep,True) for f,sep in (("csv",","),("tsv","\t"))}
    sources["json"]=json.dumps(rows,ensure_ascii=False).encode()
    output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw,TemporaryDirectory() as path:
        d=Path(path)
        browser=({"chrome":lambda:pw.chromium.launch(channel="chrome"),"edge":lambda:pw.chromium.launch(channel="msedge"),
                  "chromium":pw.chromium.launch,"firefox":pw.firefox.launch,"webkit":pw.webkit.launch}[flavor])()
        ctx=browser.new_context(accept_downloads=True,service_workers="block",viewport={"width":1280,"height":900})
        ctx.set_default_timeout(12000)
        reqs,errors,external=[],[],[]
        def route(r):
            if r.request.url.startswith(origin+"/") and r.request.method=="GET" and not r.request.post_data:
                reqs.append(r.request.url);r.continue_()
            elif r.request.url.startswith("blob:"+origin+"/"):r.continue_()
            else:external.append(r.request.url);r.abort()
        ctx.route("**/*",route)
        ctx.add_init_script("""(()=>{
          const W=Worker;
          const q=window.wbQA={workers:0,urls:new Set(),cancel:'',stages:[],gap:0};
          let t=performance.now();setInterval(()=>{const n=performance.now();q.gap=Math.max(q.gap,n-t);t=n;},16);
          window.Worker=class extends W{
            constructor(...args){super(...args);this.tracked=String(args[0]).endsWith('delimited.worker.mjs');
              if(this.tracked){q.workers++;
                this.addEventListener('message',({data:v})=>{
                  if(v.kind==='progress'){q.stages.push(v.stage);
                    if(q.cancel===v.stage){q.cancel='';document.querySelector('#cancel').click();}
                  }
                });
              }
            }
            terminate(){if(this.tracked){this.tracked=false;q.workers--;}return super.terminate();}
          };
          const make=URL.createObjectURL.bind(URL),drop=URL.revokeObjectURL.bind(URL);
          URL.createObjectURL=(v)=>{const u=make(v);q.urls.add(u);return u;};
          URL.revokeObjectURL=(u)=>{q.urls.delete(u);return drop(u);};
        })();""")
        page=ctx.new_page()
        page.on("pageerror",lambda e:errors.append(str(e)))
        base=origin+"/converter/"
        page.goto(base);expect(page.locator("html")).to_have_attribute("data-ready","true")
        val=lambda code:page.evaluate("()=>"+code)
        def upload(raw,ext):
            at=time.perf_counter();page.locator("#source").set_input_files(file(raw,"source."+ext))
            expect(page.locator(".job-status")).not_to_have_text("Detecting format…")
            return round((time.perf_counter()-at)*1000,1)
        def choose():
            box=page.locator("#data-settings")
            if box.get_attribute("open") is None:box.locator("summary").click()
            page.locator("#data-source").select_option("csv")
        def save(selector,name):
            with page.expect_download() as dl:page.locator(selector).click()
            dest=d/name;dl.value.save_as(dest);return dest.read_bytes()
        reports={}
        workbook_path=None
        for src,raw in sources.items():
            if workbook_path is None:assert not any(x.endswith("/xlsx.mjs") for x in reqs)
            upload(raw,src)
            page.locator(".target").select_option("table-xlsx")
            expect(page.locator("#loss")).to_contain_text("literal text")
            expect(page.locator("#loss")).to_contain_text("No formulas, formatting")
            expect(page.locator("#scope")).to_contain_text("Blank records without fields")
            expect(page.locator("#scope")).to_contain_text("4 MiB")
            expect(page.locator("#scope")).to_contain_text("round trips are not guaranteed")
            expect(page.locator("#data-summary")).to_contain_text("literal text")
            expect(page.locator("#data-preview")).to_contain_text("<script>literal</script>")
            assert page.locator("#data-preview script").count()==0
            expect(page.locator("#allow-lab")).not_to_be_checked()
            page.locator("#convert").click()
            expect(page.locator(".job")).to_have_attribute("data-state","done")
            dest="from-"+src+".xlsx";v=save("#download",dest);validate(v,rows)
            workbook_path=d/dest
            reports[src]=len(v)
        # Firefox does not consistently surface worker-module requests to context.route.
        # Chromium gives positive lazy-load network evidence; all runtimes must export actual XLSX.
        if flavor=="chromium":assert any(x.endswith("/xlsx.mjs") for x in reqs)
        lo=libreoffice(workbook_path,d) if run_lo else None
        if flavor=="chromium":
            owner_workbook=workbook_path.read_bytes()
            files={"Excel-smoke-test.xlsx":owner_workbook,"Excel-smoke-test.source.json":sources["json"]}
            expected={
                "sheet":"Data",
                "values":{f"{get_column_letter(j)}{i}":value for i,row in enumerate(rows,1)
                          for j,value in enumerate(row,1)},
                "explicit_empty_cells":["C1","E3","A5"],
                "absent_cells":["F3","B4","B5","D6"],
                "value_type":"literal text for all present cells; expected exact values before an application re-saves the workbook",
                "formula_cells":[],
                "external_relationships":[],
            }
            files["Excel-smoke-test.expected.json"]=(json.dumps(expected,indent=2,ensure_ascii=False)+"\n").encode()
            for name,raw in files.items():(output/name).write_bytes(raw)
            (output/"Excel-smoke-test.SHA256.txt").write_text("".join(f"{sha256(raw).hexdigest()}  {name}\n" for name,raw in files.items()))
            print("EXCEL_SMOKE_SHA256 "+sha256(owner_workbook).hexdigest(),flush=True)
            for name,w,h in [("desktop",1280,900),("tablet",768,1024),("mobile",390,844)]:
                page.set_viewport_size({"width":w,"height":h})
                assert page.evaluate("innerWidth")==w and page.evaluate("document.documentElement.scrollWidth")<=w
                assert page.locator("#data-table-wrap").evaluate("e=>e.scrollWidth>e.clientWidth") if w==390 else True
                page.screenshot(path=str(output/("xlsx-"+name+".png")),full_page=True,animations="disabled")
            page.set_viewport_size({"width":1280,"height":900})

        max_cells=[["x"*32767, chr(10)*253], [str(i) for i in range(256)]]
        upload(json.dumps(max_cells).encode(),"json")
        page.locator(".target").select_option("table-xlsx");page.locator("#convert").click()
        expect(page.locator(".job")).to_have_attribute("data-state","done")
        validate(save("#download","cell-boundaries.xlsx"),max_cells)
        upload(b"[]","json");page.locator(".target").select_option("table-xlsx");page.locator("#convert").click()
        expect(page.locator(".job")).to_have_attribute("data-state","done");validate(save("#download","empty.xlsx"),[])
        for value,error in [(b'[[]]',"Zero-field record"),(b'[["x"],[]]',"Zero-field record"),
            (json.dumps([["x"*32768]]).encode(),"32,767"),(json.dumps([["\n"*254]]).encode(),"253"),
            (b'[["\\u0001"]]',"XML-invalid"),(b'[["\\ufffe"]]',"XML-invalid"),
            (b'[["_x0041_"]]',"OOXML escape"),(b'[["\\ud800"]]',"Unpaired Unicode"),(b'[[true]]',"must be strings")]:
            upload(value,"json")
            if page.locator(".job").get_attribute("data-state")!="failed":
                page.locator(".target").select_option("table-xlsx");page.locator("#convert").click()
            expect(page.locator(".job-status")).to_contain_text(error)
            expect(page.locator("#download")).to_be_hidden()
        upload((b"&"*1800+b"\n")*600,"csv");choose()
        page.locator(".target").select_option("table-xlsx");page.locator("#convert").click()
        expect(page.locator(".job-status")).to_contain_text("4 MiB")
        expect(page.locator("#download")).to_be_hidden()
        upload((d/"from-json.xlsx").read_bytes(),"xlsx")
        expect(page.locator(".target")).to_have_value("table-csv")
        expect(page.locator("#workbook-sheet")).to_have_value("0")
        page.locator(".target").select_option("table-json");page.locator("#convert").click()
        expect(page.locator(".job")).to_have_attribute("data-state","done")
        assert json.loads(save("#download","reimport.json"))==rows
        print("XLSX_DIALECT",flavor,reports,"LibreOffice",lo,flush=True)

        sample=["0007","  preserved 中文  "]
        count=22000
        large=fixture([sample]*count,",")
        preview=upload(large,"csv")
        phases={}
        for stage in ("parsing","serialising"):
            page.locator(".target").select_option("table-xlsx")
            page.evaluate("(v)=>{wbQA.cancel=v}",stage)
            page.locator("#convert").click()
            expect(page.locator(".job")).to_have_attribute("data-state","cancelled")
            assert val("wbQA.workers")==0
            expect(page.locator("#download")).to_be_hidden()
            val("(wbQA.gap=0)")
            at=time.perf_counter();page.locator(".retry").click()
            expect(page.locator(".job")).to_have_attribute("data-state","done")
            phases[stage]={"retry_result_ms":round((time.perf_counter()-at)*1000,1),"worst_timer_gap_ms":round(val("wbQA.gap"),1)}
            big=save("#download","near.xlsx")
            assert 3*1024**2<len(big)<4*1024**2,len(big)
            validate(big,[sample]*count)
            if stage=="parsing":upload(large,"csv")
        report=json.loads(save("#report","near-report.json"))
        assert report["output"]["representation"]=="literal-inline-text"
        page.locator(".remove").click();assert val("[wbQA.workers,wbQA.urls.size]")==[0,0]

        dxf=ezdxf.new("R2000");dxf.units=4;dxf.modelspace().add_line((0,0),(100,50));dxf.saveas(d/"drawing.dxf")
        img=BytesIO();Image.new("RGBA",(12,8),(220,75,2,160)).save(img,"PNG")
        page.goto(base);page.locator("#workspace").click()
        page.locator("#source").set_input_files([file(sources["csv"],"table.csv"),file(sources["json"],"data.json"),
            file(img.getvalue(),"raster.png"),file((d/"drawing.dxf").read_bytes(),"drawing.dxf")])
        jobs=page.locator(".job")
        expect(jobs.nth(1).locator(".target")).to_have_value("table-csv")
        expect(jobs.nth(2).locator(".target")).to_have_value("image-webp")
        expect(jobs.nth(3).locator(".target")).to_be_disabled()
        jobs.nth(0).locator(".target").select_option("table-xlsx")
        page.locator("#allow-lab").check();jobs.nth(3).locator(".target").select_option("dxf-svg")
        at=time.perf_counter();page.locator("#convert").click()
        expect(page.locator("#queue-count")).to_contain_text("4 complete")
        mixed=round((time.perf_counter()-at)*1000,1)
        with ZipFile(BytesIO(save("#download-zip","mixed.zip"))) as archive:
            assert archive.namelist()==["table-converted.xlsx","data-converted.csv","raster-converted.webp","drawing-converted.svg"]
            assert archive.testzip() is None
            validate(archive.read(archive.namelist()[0]),rows)
            for i,n in enumerate(archive.namelist(),1):
                assert archive.read(n)==save(f".job:nth-child({i}) .job-download",f"entry-{i}")
        assert not external and not errors,(external,errors)
        metrics={"browser":flavor,"version":browser.version,"directions":"3/3","libreoffice":lo,"records":count,
                 "input_bytes":len(large),"output_bytes":len(big),"preview_ms":preview,"phases":phases,
                 "worker_ms":report["timings"],"four_file_batch_ms":mixed,"workers_after_removal":0,"external_requests":0}
        print("XLSX_MATRIX "+json.dumps(metrics),flush=True)
        (output/(flavor+".json")).write_text(json.dumps(metrics,indent=2)+"\n")
        browser.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("origin");p.add_argument("browser");p.add_argument("output",type=Path)
    p.add_argument("--libreoffice",action="store_true")
    a=p.parse_args();run(a.origin.rstrip("/"),a.browser,a.output,a.libreoffice)
