# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside hosted browser qualification; all pixels and outputs are synthetic/public-domain."""
import argparse
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile
import zlib

import ezdxf
import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageOps
from playwright.sync_api import expect, sync_playwright


def encode(img, fmt, **opts):
    out = BytesIO()
    img.save(out, fmt, **opts)
    return out.getvalue()


def fixture(raw, name):
    return dict(name=name, mimeType="application/octet-stream", buffer=raw)


def pixels(raw, fmt, size):
    with Image.open(BytesIO(raw)) as img:
        assert (img.format, img.size) == (fmt.upper(), size), (img.format, img.size, fmt, size)
        img.load()
        return img.copy()


def metrics(reference, actual):
    # 8x8 nonoverlapping luminance SSIM; RGB PSNR over gamma-encoded 8-bit sRGB values.
    a, b = [np.asarray(i.convert("RGB"), dtype=np.float64) for i in (reference, actual)]
    mse = np.mean((a-b)**2)
    h,w = (a.shape[0]//8*8, a.shape[1]//8*8)
    x,y = [(i[:h,:w] @ [.2126,.7152,.0722]).reshape(h//8,8,w//8,8).transpose(0,2,1,3).reshape(-1,64) for i in (a,b)]
    mx,my = x.mean(1),y.mean(1)
    vx,vy = x.var(1),y.var(1)
    cov = ((x-mx[:,None])*(y-my[:,None])).mean(1)
    ssim = np.mean(((2*mx*my+6.5025)*(2*cov+58.5225))/((mx*mx+my*my+6.5025)*(vx+vy+58.5225)))
    return {"psnr_db": None if not mse else round(10*math.log10(255**2/mse), 2),
            "exact_rgb": bool(not mse), "ssim_block_luma": round(float(ssim),5)}


def contrast(page, selector, state, threshold, outline=False):
    ratio = page.locator(selector).evaluate("""(el, outline)=>{
      const s=getComputedStyle(el);
      const parse=x=>(x.match(/[\\d.]+/g)||[]).map(Number);
      const fg=parse(outline?s.outlineColor:s.color);
      let p=outline?el.parentElement:el,bg=[255,255,255];
      const fills=[];
      while(p){const c=parse(getComputedStyle(p).backgroundColor);if(c.length>=3)fills.unshift(c);p=p.parentElement;}
      for(const c of fills)bg=bg.map((n,j)=>n*(1-(c[3]??1))+c[j]*(c[3]??1));
      const lum=c=>c.slice(0,3).map(n=>n/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2).reduce((v,n,i)=>v+n*[.2126,.7152,.0722][i],0);
      const values=[lum(fg),lum(bg)].sort((a,b)=>a-b);
      return (values[1]+.05)/(values[0]+.05);
    }""",outline)
    assert ratio>=threshold,(selector,state,ratio)
    return [state,round(ratio,2)]


def run(origin, flavor, photo, output):
    Image.MAX_IMAGE_PIXELS=13_000_000
    img=Image.open(photo).convert("RGB")
    profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    png=encode(img,"PNG",icc_profile=profile)
    jpeg=encode(img,"JPEG",quality=95,progressive=True,icc_profile=profile)
    webp=encode(img,"WEBP",quality=95)
    sample={"png":png,"jpeg":jpeg,"webp":webp}
    calib=Image.new("RGBA",(128,64))
    d=ImageDraw.Draw(calib)
    d.rectangle((42,0,84,63),fill=(240,80,20,128))
    d.rectangle((85,0,127,63),fill=(240,80,20,255))
    rgba=encode(calib,"PNG")
    with sync_playwright() as pw,TemporaryDirectory() as temp:
        browser=({"chrome":lambda:pw.chromium.launch(channel="chrome"),"edge":lambda:pw.chromium.launch(channel="msedge"),
                  "chromium":pw.chromium.launch,"firefox":pw.firefox.launch,"webkit":pw.webkit.launch}[flavor])()
        ctx=browser.new_context(accept_downloads=True,service_workers="block",viewport={"width":1280,"height":900})
        errors,external=[],[]
        def route(r):
            if r.request.url.startswith(origin+"/") and r.request.method=="GET" and not r.request.post_data:
                r.continue_()
            elif r.request.url.startswith("blob:"+origin+"/"):
                r.continue_()
            else:
                external.append(r.request.url); r.abort()
        ctx.route("**/*",route)
        ctx.add_init_script("""(()=>{
          const BaseWorker=window.Worker;
          window.qa={active:0,started:0,urls:new Set(),cancelAfterTransfer:false,frames:0,ticks:0,worstGap:0};
          const q=window.qa;
          let t=performance.now();setInterval(()=>{const n=performance.now();q.ticks++;q.worstGap=Math.max(q.worstGap,n-t);t=n;},16);
          const animation=()=>{q.frames++;requestAnimationFrame(animation);};requestAnimationFrame(animation);
          window.Worker=class extends BaseWorker {
            constructor(...a){super(...a);this.raster=String(a[0]).endsWith('raster.worker.mjs');if(this.raster)q.active++;}
            terminate(){if(this.raster){q.active--;this.raster=false;}return super.terminate();}
            postMessage(...a){super.postMessage(...a);if(this.raster&&a[0]?.bytes){q.started++;if(q.cancelAfterTransfer){q.cancelAfterTransfer=false;setTimeout(()=>document.querySelector('#cancel').click(),0);}}}
          };
          const make=URL.createObjectURL.bind(URL), drop=URL.revokeObjectURL.bind(URL);
          URL.createObjectURL=(v)=>{const u=make(v);q.urls.add(u);return u;};
          URL.revokeObjectURL=(u)=>{q.urls.delete(u);return drop(u);};
        })();""")
        page=ctx.new_page()
        page.on("pageerror",lambda e:errors.append(str(e)))
        began=time.perf_counter()
        base=origin+"/converter/"
        page.goto(base)
        expect(page.locator("html")).to_have_attribute("data-ready","true")
        readiness=round((time.perf_counter()-began)*1000,1)
        def upload(raw, name):
            page.locator("#source").set_input_files(fixture(raw,name))
            expect(page.locator(".job-status")).not_to_have_text("Detecting format…")
        def target(fmt):
            page.locator(".target").select_option("image-"+fmt)
        def save(selector, filename):
            with page.expect_download() as dl: page.locator(selector).click()
            p=Path(temp)/filename
            dl.value.save_as(p)
            return p.read_bytes()
        times=[]
        def convert(fmt, size):
            began=time.perf_counter()
            page.locator("#convert").click()
            expect(page.locator(".job")).to_have_attribute("data-state","done",timeout=20000)
            completed_ms=round((time.perf_counter()-began)*1000,1)
            decoded=page.locator("#raster-output").evaluate("(async i=>{await i.decode();return [i.naturalWidth,i.naturalHeight]})")
            assert decoded==list(size),decoded
            times.append({"format":fmt,"complete_ms":completed_ms,
                          "preview_ms":round((time.perf_counter()-began)*1000,1)})
            return pixels(save("#download","out."+fmt),fmt,size)

        # Independently probe native worker output (no app target routing/validation).
        encoders=page.evaluate("""async()=>{
          if(typeof OffscreenCanvas!=='function')return [];
          const c=new OffscreenCanvas(2,2);c.getContext('2d').fillRect(0,0,2,2);
          const r=[];for(const f of ['png','jpeg','webp']){
            try{const b=await c.convertToBlob({type:'image/'+f,quality:.85});const a=new Uint8Array(await b.arrayBuffer());
              if(b.type==='image/'+f&&((f==='png'&&a[0]===137)||(f==='jpeg'&&a[0]===255&&a[1]===216)||(f==='webp'&&a[8]===87&&a[9]===69)))r.push(f);
            }catch{}
          }return r;
        }""")
        measured={}
        targets={}
        for source,raw in sample.items():
            upload(raw,"content-disguised.txt")
            expect(page.locator(".job-status")).to_contain_text({"png":"PNG","jpeg":"JPEG","webp":"WebP"}[source]+" detected")
            available=page.locator(".target option").evaluate_all("all=>all.map(o=>o.value.replace('image-','')).filter(Boolean)")
            targets[source]=available
            assert set(available)==set(encoders)-{source},(flavor,source,encoders,available)
            assert source not in available
            expect(page.locator("#allow-lab")).not_to_be_checked()
            for result in available:
                target(result)
                got=convert(result,img.size)
                assert not len(got.getexif()),list(got.getexif())
                ref=Image.open(BytesIO(raw)).convert("RGB")
                measure=metrics(ref,got)
                assert measure["exact_rgb"] or measure["psnr_db"]>=28,measure
                assert measure["ssim_block_luma"]>=.86,measure
                measured[f"{source}->{result}"]=measure
                print("RASTER_DIRECTION",flavor,source,result,measure,flush=True)
        assert "png" in encoders and "jpeg" in encoders,(flavor,encoders)
        print("RASTER_ENCODERS",flavor,browser.version,encoders,flush=True)

        upload(rgba,"alpha.png")
        target("jpeg")
        page.locator("#jpeg-background").select_option("black")
        page.locator("#raster-settings summary").click()
        page.locator("#raster-resize").check()
        page.locator("#raster-width").fill("256")
        page.locator("#raster-width").press("Tab")
        expect(page.locator("#raster-height")).to_have_value("128")
        got=convert("jpeg",(256,128)).convert("RGB")
        assert max(got.getpixel((30,30)))<18 and abs(got.getpixel((110,30))[0]-120)<18
        if "webp" in encoders:
            target("webp")
            got=convert("webp",(256,128)).convert("RGBA")
            assert [got.getpixel((x,30))[3] for x in [30,110,220]]==[0,128,255]

        # Lossless target checks EXIF coordinates, not merely expected width and height.
        marker=Image.new("RGB",(112,64),"orange");draw=ImageDraw.Draw(marker)
        draw.rectangle((0,0,55,31),fill="red");draw.rectangle((56,0,111,31),fill="green")
        draw.rectangle((0,32,55,63),fill="blue")
        for orientation in range(1,9):
            exif=Image.Exif();exif[274]=orientation
            raw=encode(marker,"JPEG",quality=94,exif=exif)
            ref=ImageOps.exif_transpose(Image.open(BytesIO(raw)))
            upload(raw,"orientation.jpg")
            target("png")
            got=convert("png",ref.size)
            for x,y in [(8,8),(ref.width-8,8),(8,ref.height-8),(ref.width-8,ref.height-8)]:
                assert max(abs(a-b) for a,b in zip(got.getpixel((x,y)),ref.getpixel((x,y))))<=4,(orientation,x,y)

        print("RASTER_EXIF",flavor,"all eight orientations",flush=True)
        gray=Image.fromarray(np.tile(np.arange(256,dtype=np.uint8),(64,1)))
        upload(encode(gray,"PNG"),"gray.png");target("jpeg")
        got=convert("jpeg",gray.size).convert("RGB")
        assert got.getpixel((170,20))==(170,170,170) or all(abs(v-170)<4 for v in got.getpixel((170,20)))
        # CC0 test-only profile: saucecontrol/Compact-ICC-Profiles, DisplayP3-v4.icc
        # bdd84663061bc4ae95ca70decff54f581e27f702. Never served to the app or bundled as a dependency.
        p3=b64decode("AAAB4GxjbXMEIAAAbW50clJHQiBYWVogB+IAAwAUAAkADgAdYWNzcE1TRlQAAAAAc2F3c2N0cmwAAAAAAAAAAAAAAAAAAPbWAAEAAAAA0y1oYW5kwzc6zlf4VsuhS9h6V6sQYQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAKZGVzYwAAAPwAAAAiY3BydAAAASAAAAAid3RwdAAAAUQAAAAUY2hhZAAAAVgAAAAsclhZWgAAAYQAAAAUZ1hZWgAAAZgAAAAUYlhZWgAAAawAAAAUclRSQwAAAcAAAAAgZ1RSQwAAAcAAAAAgYlRSQwAAAcAAAAAgbWx1YwAAAAAAAAABAAAADGVuVVMAAAAGAAAAHABzAFAAMwAAbWx1YwAAAAAAAAABAAAADGVuVVMAAAAGAAAAHABDAEMAMAAAWFlaIAAAAAAAAPbWAAEAAAAA0y1zZjMyAAAAAAABDEIAAAXe///zJQAAB5MAAP2Q///7of///aIAAAPcAADAblhZWiAAAAAAAACD3wAAPb////+7WFlaIAAAAAAAAEq/AACxNwAACrlYWVogAAAAAAAAKDgAABEKAADIuXBhcmEAAAAAAAMAAAACZmkAAPKnAAANWQAAE9AAAApb")
        assert sha256(p3).hexdigest()=="cb51de38e482ee974c0c76b9689e16aad04bad16e226fed2f30c842d15ff3a3d"
        patch=Image.new("RGB",(48,48),(190,105,75))
        p3_errors={}
        for kind,fmt,options in [("png","PNG",{}),("jpeg","JPEG",{"quality":100,"subsampling":0})]:
            tagged=encode(patch,fmt,icc_profile=p3,**options)
            decoded=Image.open(BytesIO(tagged)).convert("RGB")
            managed=ImageCms.profileToProfile(decoded,ImageCms.ImageCmsProfile(BytesIO(p3)),
                                             ImageCms.createProfile("sRGB"),outputMode="RGB")
            upload(tagged,"display-p3."+kind)
            target("jpeg" if kind=="png" else "png")
            got=convert("jpeg" if kind=="png" else "png",patch.size).convert("RGB")
            sep=lambda a,b:sum(abs(v-w) for v,w in zip(a.getpixel((20,20)),b.getpixel((20,20))))
            managed_delta,unmanaged_delta=sep(got,managed),sep(got,decoded)
            p3_errors[kind]={"managed_rgb_l1_delta":managed_delta,"unmanaged_rgb_l1_delta":unmanaged_delta,
                             "matched":"converted to sRGB" if managed_delta<unmanaged_delta else "profile not applied"}
            assert sep(decoded,managed)>14,(kind,"insensitive fixture")
            # PNG iCCP is required to be ignored. Native JPEG profile handling varies by runtime.
            assert (unmanaged_delta<=6 if kind=="png" else min(managed_delta,unmanaged_delta)<=6),(flavor,kind,p3_errors[kind])
        print("RASTER_ICC",flavor,p3_errors,flush=True)
        dxf=ezdxf.new("R2000");dxf.units=4;dxf.modelspace().add_line((0,0),(100,50))
        dxf.saveas(Path(temp)/"sample.dxf")
        page.goto(base)
        page.locator("#workspace").click()
        page.locator("#source").set_input_files([fixture(png,"photo.png"),fixture((Path(temp)/"sample.dxf").read_bytes(),"drawing.dxf")])
        rows=page.locator(".job")
        expect(rows.nth(1).locator(".target")).to_be_disabled()
        page.locator("#allow-lab").check()
        rows.nth(1).locator(".target").select_option("dxf-svg")
        batch_at=time.perf_counter()
        page.locator("#convert").click()
        try:expect(page.locator("#queue-count")).to_contain_text("2 complete",timeout=8000)
        except AssertionError as failure:raise AssertionError(page.locator(".job-status").all_text_contents()) from failure
        batch_ms=round((time.perf_counter()-batch_at)*1000,1)
        with ZipFile(BytesIO(save("#download-zip","mixed.zip"))) as z:
            assert len(z.namelist())==2 and z.testzip() is None
            for idx,file in enumerate(z.namelist()):
                assert z.read(file)==save(f".job:nth-child({idx+1}) .job-download","individual")
                if idx==0:pixels(z.read(file), "webp" if "webp" in encoders else "jpeg",img.size)
                else:assert b"<svg" in z.read(file)
        rows.nth(1).locator(".inspect").click()
        page.locator("#expand-view").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#viewer-dialog")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#viewer-dialog")).to_be_hidden()
        expect(page.locator("#expand-view")).to_be_focused()

        print("RASTER_MIXED",flavor,"ZIP and focus restore",flush=True)
        page.goto(base)
        # Distinct tests: a tight dimension/pixel case, and high entropy near the separate byte ceiling.
        near=encode(Image.new("RGB",(4096,3173),(110,150,210)),"PNG")
        entropy=encode(Image.fromarray(np.random.default_rng(7).integers(0,256,(1100,2500,3),dtype=np.uint8)),"PNG")
        assert 7.75*1024**2<len(entropy)<8*1024**2,len(entropy)
        upload(near,"near-pixels.png");target("jpeg")
        preview=page.locator("#raster-source")
        assert preview.evaluate("async i=>{await i.decode();return i.naturalWidth}")==4096
        q=lambda script:page.evaluate("()=>"+script)
        q("(qa.cancelAfterTransfer=true)")
        page.locator("#convert").click()
        expect(page.locator(".job")).to_have_attribute("data-state","cancelled",timeout=10000)
        assert q("[qa.active,qa.started,qa.urls.size]")==[0,1,2]  # One source and one failure record, no result.
        expect(page.locator("#download")).to_be_hidden()
        page.locator(".retry").click()
        expect(page.locator(".job")).to_have_attribute("data-state","done",timeout=20000)
        pixels(save("#download","near.jpg"),"jpeg",(4096,3173))
        assert q("qa.active")==0
        page.locator(".remove").click()
        assert q("qa.urls.size")==0
        upload(entropy,"entropy.png");target("jpeg")
        q("(qa.worstGap=0)")
        before_frames=q("qa.frames")
        convert("jpeg",(2500,1100))
        resource={"near_pixel_dimensions":[4096,3173],"entropy_input_bytes":len(entropy),
                  "animation_frames_during_measured_conversion":q("qa.frames")-before_frames,
                  "max_timer_gap_ms":round(q("qa.worstGap"),1),"worker_count_after_cancel_and_retry":q("qa.active")}
        page.locator(".remove").click()
        assert q("qa.urls.size")==0
        upload(encode(Image.new("L",(4096,1)),"PNG"),"panorama.png");target("jpeg")
        page.locator("#raster-settings summary").click()
        page.locator("#raster-resize").check()
        page.locator("#raster-width").fill("512")
        page.locator("#raster-width").press("Tab")
        expect(page.locator("#raster-height")).to_have_value("1")
        convert("jpeg",(512,1))
        page.goto(base)
        noise_jpeg=encode(Image.fromarray(np.random.default_rng(19).integers(0,256,(2300,3800,3),dtype=np.uint8)),"JPEG",quality=74)
        assert len(noise_jpeg)<8*1024**2
        upload(noise_jpeg,"bounded-input-wide-output.jpg");target("png")
        page.locator("#convert").click()
        expect(page.locator(".job-status")).to_contain_text("Output exceeds 8 MiB",timeout=20000)
        expect(page.locator("#download")).to_be_hidden()
        page.locator(".remove").click()
        assert q("[qa.active,qa.urls.size]")==[0,0]
        header=bytearray(rgba)
        header[16:20]=struct.pack(">I",4097)
        header[29:33]=struct.pack(">I",zlib.crc32(header[12:29]))
        for raw,label in [(rgba[:-7],"malformed"),(bytes(header),"13 megapixels"),(entropy+b"0"*(8*1024**2+1-len(entropy)),"8 MiB")]:
            page.locator("#source").set_input_files(fixture(raw,"not-ready.png"))
            expect(page.locator("#status, .job-status, #intake-note").filter(has_text=label).first).to_be_attached()
            expect(page.locator("#convert")).to_be_disabled()
        page.goto(base)
        print("RASTER_BOUNDS",flavor,"cancellation, retry, removal and safe bounds",flush=True)
        checks=[contrast(page,"#source-label","default",4.5),contrast(page,"#quick","selected",4.5),
                contrast(page,"#convert","disabled (internal target, not WCAG requirement)",4.5)]
        page.locator("#source-label").hover()
        checks.append(contrast(page,"#source-label","hover",4.5))
        page.keyboard.press("Tab")
        page.locator("#source").focus()
        checks.append(contrast(page,"#source-label","keyboard focus ring",3,outline=True))
        upload(rgba,"alpha.png")
        target("jpeg")
        checks.append(contrast(page,".job-warning","warning",4.5))
        page.locator("#raster-settings summary").click()
        page.locator("#raster-quality").fill("101")
        page.locator("#raster-quality").press("Tab")
        checks.append(contrast(page,"#raster-error","error",4.5))
        page.set_viewport_size({"width":390,"height":844})
        for selector in ("#source-label","#quick","#raster-settings summary","#jpeg-background"):
            box=page.locator(selector).bounding_box()
            assert box and box["height"]>=24 and box["width"]>=24,(selector,box)
        assert not external and not errors,(external,errors)
        result={"browser":flavor,"version":browser.version,"source_targets":targets,
                "independent_fidelity":measured,"navigation_ready_ms":readiness,
                "first_conversion":times[0],"subsequent_photo_conversion":times[1],
                "entropy_conversion":times[-2],"mixed_2_file_batch_ms":batch_ms,
                "resource":resource,"contrast_ratios":checks,"external_requests":len(external),
                "exif_cases":8,"display_p3_patch":p3_errors,
                "memory_bytes":None,"memory_note":"No comparable browser-process peak instrumentation."}
        print("RASTER_MATRIX "+json.dumps(result),flush=True)
        output.mkdir(parents=True,exist_ok=True)
        (output/(flavor+".json")).write_text(json.dumps(result,indent=2)+"\n")
        browser.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("origin");parser.add_argument("browser");parser.add_argument("photo",type=Path);parser.add_argument("output",type=Path)
    a=parser.parse_args();run(a.origin.rstrip("/"),a.browser,a.photo,a.output)
