// Bounded, strict-CSP test of disposable workers; no production release.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright';
const routes={'/worker.mjs':['worker.mjs','text/javascript'],'/engine.mjs':['build/engine.mjs','text/javascript'],'/engine.wasm':['build/engine.wasm','application/wasm']};
const requests=[];
const csp="default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; base-uri 'none'; object-src 'none'; form-action 'none'";
const server=createServer(async(req,res)=>{
 requests.push({method:req.method,url:req.url});
 res.setHeader('Content-Security-Policy',csp);
 if(req.method!=='GET'){res.writeHead(405).end();return;}
 if(req.url==='/'){res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><input type=file id=input>');return;}
 const route=routes[req.url];
 if(!route){res.writeHead(404).end();return;}
 try{const body=await readFile(route[0]);res.writeHead(200,{'Content-Type':route[1]}).end(body);}catch{res.destroy();}
});
let browser;
try{
 await new Promise(ok=>server.listen(0,'127.0.0.1',ok));
 const origin='http://127.0.0.1:'+server.address().port;
 browser=await chromium.launch();
 const context=await browser.newContext({serviceWorkers:'block'});
 const external=[];
 await context.route('**/*',route=>{if(route.request().url().startsWith(origin+'/'))return route.continue();external.push(route.request().url());return route.abort();});
 const page=await context.newPage();
 await page.goto(origin);
 async function init(){
  await context.setOffline(false);
  await page.evaluate(()=>new Promise((ok,fail)=>{
   const w=window.worker=new Worker('/worker.mjs',{type:'module'});
   const timer=setTimeout(()=>{w.terminate();fail(Error('Init timeout'));},30000);
   w.onmessage=({data})=>{clearTimeout(timer);data.kind==='ready'?ok():fail(Error(JSON.stringify(data)));};
   w.onerror=e=>{clearTimeout(timer);fail(Error(e.message||'Worker init error'));};
  }));
  await context.setOffline(true);
 }
 async function run(label,bytes,{cancel=false,operation='dwg-dxf'}={}){
  await init();
  const before=requests.length;
  await page.locator('#input').setInputFiles({name:label+(operation==='dxf-dwg'?'.dxf':'.dwg'),mimeType:'application/octet-stream',buffer:bytes});
  const result=await page.evaluate(async({cancel,operation})=>{
   const w=window.worker;
   const data=await document.querySelector('#input').files[0].arrayBuffer();
   return new Promise(resolve=>{
    let finished=false,started=false;
    const settle=value=>{if(finished)return;finished=true;clearTimeout(timer);w.terminate();resolve(value);};
    const timer=setTimeout(()=>settle({kind:'timeout',started}),15000);
    w.onmessage=({data})=>{
     if(data.kind==='started'){
      started=true;
      if(cancel)settle({kind:'cancelled',started});
      return;
     }
     settle({...data,started,output:data.output?Array.from(data.output):undefined});
    };
    w.onerror=e=>settle({kind:'worker-error',started});
    w.postMessage({bytes:data,operation},[data]);
   });
  },{cancel,operation});
  assert.equal(requests.length,before,'Network request during job');
  assert.deepEqual(external,[],'External request attempted');
  const {output,...info}=result;
  console.log(JSON.stringify({label,...info,outputBytes:output?.length??0,networkRequests:requests.length-before}));
  return {output,...info};
 }
 const source=await readFile('source.dwg');
 const invalid=await run('invalid-signature',Buffer.from('not a DWG'));
 assert.equal(invalid.kind,'failed');assert.equal(invalid.started,false);assert.equal(invalid.output,undefined);
 const oversized=await run('oversized',Buffer.alloc(2097153));
 assert.equal(oversized.kind,'failed');assert.equal(oversized.started,false);assert.equal(oversized.output,undefined);
 const truncated=await run('truncated-valid-header',source.subarray(0,64));
 assert.equal(truncated.kind,'failed');
 assert.equal(truncated.output,undefined);assert.equal(truncated.started,true);
 const cancelled=await run('cancel',source,{cancel:true});
 assert.equal(cancelled.kind,'cancelled');assert.equal(cancelled.started,true);assert.equal(cancelled.output,undefined);
 const recovered=await run('after-cancellation',source);
 assert.equal(recovered.kind,'converted');assert.ok(recovered.output?.length);
 await writeFile('recovered.dxf',Uint8Array.from(recovered.output),{flag:'wx'});
 for(const year of [2000,2013,2018]){
  const result=await run('complex-'+year,await readFile('pairs/example_'+year+'.dwg'));
  assert.equal(result.kind,'failed');assert.equal(result.status,4);assert.equal(result.output,undefined);
 }
 const reverseSource=await readFile('reverse-source.dxf');
 const reverse={operation:'dxf-dwg'};
 const wrongVersion=await run('reverse-r2013',await readFile('reverse-r2013.dxf'),reverse);
 assert.equal(wrongVersion.kind,'failed');assert.notEqual(wrongVersion.status,0);assert.equal(wrongVersion.output,undefined);
 const missingVersion=await run('reverse-missing-version',Buffer.from(reverseSource.toString().replace('$ACADVER','$OTHER')),reverse);
 assert.equal(missingVersion.kind,'failed');assert.notEqual(missingVersion.status,0);assert.equal(missingVersion.output,undefined);
 const wrongSignature=await run('reverse-wrong-signature',source,reverse);
 assert.equal(wrongSignature.kind,'failed');assert.equal(wrongSignature.started,false);assert.equal(wrongSignature.output,undefined);
 const exported=await run('reverse-r2000',reverseSource,reverse);
 assert.equal(exported.kind,'converted');
 assert.ok(exported.heapBytes>=64*1024*1024&&exported.heapBytes<=256*1024*1024);
 const exportedBytes=Buffer.from(exported.output);
 assert.equal(exportedBytes.subarray(0,6).toString(),'AC1015');
 await writeFile('reverse-browser.dwg',exportedBytes,{flag:'wx'});
 const roundtrip=await run('reverse-browser-readback',exportedBytes);
 assert.equal(roundtrip.kind,'converted');
 await writeFile('reverse-browser.dxf',Uint8Array.from(roundtrip.output),{flag:'wx'});
 console.log(JSON.stringify({status:'runtime-probe-complete',cases:13,chromium:browser.version(),externalRequests:external.length}));
}finally{
 if(browser)await browser.close();
 await new Promise(ok=>server.close(ok));
}
