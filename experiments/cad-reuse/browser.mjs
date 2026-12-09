// SPDX-License-Identifier: GPL-3.0-or-later
// Candidate-specific adapter to the existing browser qualification pattern.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,copyFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {join,resolve} from 'node:path';
import {chromium} from 'playwright';
const [assets,inputs,native,out]=process.argv.slice(2).map(x=>resolve(x));
await mkdir(out);
const hash=b=>createHash('sha256').update(b).digest('hex');
const routes={'/worker.mjs':[new URL('./worker.mjs',import.meta.url),'text/javascript'],'/engine.js':[join(assets,'engine.js'),'text/javascript'],'/engine_bg.wasm':[join(assets,'engine_bg.wasm'),'application/wasm']};
const requests=[],external=[];
const csp="default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; base-uri 'none'; object-src 'none'; form-action 'none'";
const server=createServer(async(req,res)=>{
 requests.push(req.url);res.setHeader('Content-Security-Policy',csp);
 if(req.method!=='GET'){res.writeHead(405).end();return;}
 if(req.url==='/'){res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><input type=file id=input>');return;}
 const route=routes[req.url];
 if(!route){res.writeHead(404).end();return;}
 try{res.writeHead(200,{'Content-Type':route[1]}).end(await readFile(route[0]));}catch{res.destroy();}
});
let browser, failures=0;
try {
 await new Promise(ok=>server.listen(0,'127.0.0.1',ok));
 const origin='http://127.0.0.1:'+server.address().port;
 browser=await chromium.launch();
 console.log('Chromium',browser.version());
 const context=await browser.newContext({serviceWorkers:'block'});
 await context.route('**/*',route=>{if(route.request().url().startsWith(origin+'/'))return route.continue();external.push(route.request().url());return route.abort();});
 const page=await context.newPage();await page.goto(origin);
 async function run(mode,source,dest,{expectFail=false,cancel=false}={}){
   const bytes=Buffer.isBuffer(source)?source:await readFile(source);
   const label=dest??mode;
   try{
     await context.setOffline(false);
     await page.evaluate(()=>new Promise((ok,fail)=>{
       const w=window.worker=new Worker('/worker.mjs',{type:'module'});
       const t=setTimeout(()=>{w.terminate();fail(Error('init timeout'));},30000);
       w.onmessage=({data})=>{clearTimeout(t);data.kind==='ready'?ok():fail(Error('init failure'));};
       w.onerror=()=>{clearTimeout(t);fail(Error('init error'));};
     }));
     await page.locator('#input').setInputFiles({name:'input.cad',mimeType:'application/octet-stream',buffer:bytes});
     await context.setOffline(true);
     const before=requests.length,start=performance.now();
     const result=await page.evaluate(async({mode,cancel})=>{
       const w=window.worker,bytes=await document.querySelector('#input').files[0].arrayBuffer();
       return new Promise(ok=>{
         const finish=v=>{clearTimeout(t);w.terminate();ok(v);};
         const t=setTimeout(()=>finish({kind:'timeout'}),25000);
         w.onerror=()=>finish({kind:'worker-error'});
         w.onmessage=({data})=>{
           if(data.kind==='started'){if(cancel)finish({kind:'cancelled'});return;}
           finish(data.kind==='converted'?{...data,bytes:Array.from(data.bytes)}:data);
         };
         w.postMessage({mode,bytes},[bytes]);
       });
     },{mode,cancel});
     assert.equal(requests.length,before);assert.deepEqual(external,[]);
     if(cancel){assert.equal(result.kind,'cancelled');}
     else if(expectFail){assert.equal(result.kind,'failed');}
     else{
       assert.equal(result.kind,'converted',result.error??result.kind);
       assert.ok(result.notes.length>0);assert.ok(result.summary.includes('source_records='));
       const raw=Buffer.from(result.bytes);assert.ok(raw.length>0&&raw.length<=32*1024*1024);
       await writeFile(join(out,dest),raw,{flag:'wx'});
       await writeFile(join(out,dest+'.notes.txt'),result.notes,{flag:'wx'});
       console.log(JSON.stringify({case:label,operation:mode,source_sha256:hash(bytes),output_sha256:hash(raw),bytes:raw.length,diagnostics_sha256:hash(result.notes),summary:result.summary,ms:Math.round(performance.now()-start),network_requests:requests.length-before,external_requests:external.length}));
     }
     if(cancel||expectFail) console.log(JSON.stringify({case:label,status:result.kind,network_requests:requests.length-before}));
   }catch(e){failures++;console.log(JSON.stringify({case:label,status:'blocked',error:String(e).slice(0,500)}));}
 }
 await run('forward',Buffer.from('not DWG'),null,{expectFail:true});
 await run('forward',Buffer.alloc(16*1024*1024+1),null,{expectFail:true});
 await run('forward',join(inputs,'Line.dwg'),null,{cancel:true});
 for(const name of ['Line','example_2000','example_2013','example_2018']){
   await run('forward',join(inputs,name+'.dwg'),name+'.dxf');
   if(name!=='Line') await run('dxf',join(inputs,name+'.dxf'),name+'.dxf-rewrite.dxf');
 }
 for(const name of ['geometry','ocs','blocks','paper_objects']){
   const src=join(native,name+'.source.dxf');
   await copyFile(src,join(out,name+'.source.dxf'));
   await run('dxf',src,name+'.dxf');
   await run('reverse',src,name+'.dwg');
 }
}finally{
 if(browser)await browser.close();
 await new Promise(ok=>server.close(ok));
}
if(failures)process.exitCode=1;
