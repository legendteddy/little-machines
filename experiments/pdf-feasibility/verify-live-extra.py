# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib, importlib.util, json, re, sys, tempfile, runpy
from pathlib import Path
from urllib.request import Request,build_opener
from concurrent.futures import ThreadPoolExecutor
from playwright.sync_api import sync_playwright, expect
import fitz

root=Path.cwd()
code=root/'experiments/pdf-feasibility'
evidence=Path(sys.argv[2])
sys.path.insert(0,str(code))
spec=importlib.util.spec_from_file_location("integration",code/'test-integration.py')
i=importlib.util.module_from_spec(spec);spec.loader.exec_module(i)
origin=i.verify_assets.origin_policy('https://little-machines-651.pages.dev')
url=origin+'/converter/pdf-pages/'
revision='636f5018e489853c610cef2c6ec7ea227b55ffe8'
from smoke import check_prototype
import smoke
from stress import qualify
from wasm_memory import limits
base_assert=smoke.assert_result
def exact_fonts(d,p):
    s=[]
    for font in p.get_fonts():
        _,_,_,data=d.extract_font(font[0])
        if data:s.append(hashlib.sha256(data).hexdigest())
    return sorted(s)
font_checks=[]
def enhanced(directory,data,selection):
    rows=base_assert(directory,data,selection)
    with fitz.open(stream=data,filetype='pdf') as output:
        for idx,(name,page) in enumerate(selection):
            with fitz.open(directory/name) as original:
                a,b=exact_fonts(output,output[idx]),exact_fonts(original,original[page])
                assert a==b,(name,page,a,b)
                if a:font_checks.append({'source':name,'page':page+1,'font_sha256':a})
    return rows
smoke.assert_result=enhanced

site=Path(sys.argv[1])
evidence=Path(sys.argv[2])
evidence.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as t:
    src=Path(t)
    i.make_fixtures(src)
    with sync_playwright() as pw, pw.chromium.launch() as browser:
        page=browser.new_page()
        page.goto(origin+'/converter/')
        page.get_by_role('link',name='PDF pages').click()
        assert page.url==url,page.url
        page.close()
        actual=check_prototype(browser,url.rstrip('/'),src,None,evidence,route='',axe=Path(sys.argv[3]))
        print('Live PDF downloads:',actual,'embedded font samples:',len(font_checks),flush=True)
        result=qualify(browser,url,src,limits(site/'converter/pdf-pages/qpdf-core.wasm')[1]//1024**2)
        page=browser.new_page(accept_downloads=True)
        observed=[]
        page.on("request",lambda request: observed.append((request.method,request.url)))
        page.goto(url)
        picker=page.locator('#files')
        picker.evaluate("""el=>el.addEventListener('change',()=>{queueMicrotask(()=>{
          const cancel=[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Cancel');
          if(cancel && !cancel.hidden && !cancel.disabled) cancel.click();
        });},{once:true})""")
        picker.set_input_files(src/'reportlab.pdf')
        expect(page.get_by_role('status')).to_have_text('Cancelled. The original files were not changed.')
        expect(page.get_by_role('link',name='Download PDF')).to_be_hidden()
        picker.set_input_files(src/'reportlab.pdf')
        expect(page.get_by_role('status')).to_have_text('PDF review ready.',timeout=13000)
        page.get_by_role('button',name='Create PDF').click()
        with page.expect_download() as retry: page.get_by_role('link',name='Download PDF').click()
        enhanced(src,retry.value.path().read_bytes(),[('reportlab.pdf',0),('reportlab.pdf',1)])
        assert all(m=='GET' and u.startswith(url) for m,u in observed if not u.startswith('blob:')),observed
        print('Live resource and limits:',json.dumps(result),flush=True)
        print('Live cancellation and retry downloaded and matched',flush=True)
    assert font_checks
    (evidence/'results.json').write_text(json.dumps({'revision':revision,'download_checks':actual,'retested_cancellation_retry':True,'font_checks':font_checks,'resource':result},indent=2)+'\n')
