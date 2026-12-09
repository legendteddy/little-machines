import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright';
const routes={'/worker.mjs':['worker.mjs','text/javascript'],'/engine.mjs':['build/engine.mjs','text/javascript'],'/engine.wasm':['build/engine.wasm','application/wasm']};
const requests=[];
const csp="default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; base-uri 'none'; object-src 'none'; form-action 'none'";
const server=createServer(async(req,res)=>{
 requests.push(req.url);
 res.setHeader('Content-Security-Policy',csp);
 if(req.method!=='GET'){res.writeHead(405).end();return;}
 if(req.url==='/'){res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><input type=file id=input>');return;}
 const route=routes[req.url];
 if(!route){res.writeHead(404).end();return;}
 try{res.writeHead(200,{'Content-Type':route[1]}).end(await readFile(route[0]));}catch{res.destroy();}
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
 page.on('pageerror',e=>console.error(e.message));
 await page.goto(origin);
 await page.evaluate(()=>new Promise((ok,fail)=>{
  const w=window.worker=new Worker('/worker.mjs',{type:'module'});
  const t=setTimeout(()=>{w.terminate();fail(Error('Init timeout'));},30000);
  w.onmessage=({data})=>{clearTimeout(t);data.kind==='ready'?ok():fail(Error(JSON.stringify(data)));};
  w.onerror=e=>{clearTimeout(t);fail(Error(e.message));};
 }));
 await page.locator('#input').setInputFiles(process.argv[2]);
 await context.setOffline(true);
 const before=requests.length;
 const result=await page.evaluate(async()=>{
  const bytes=await document.querySelector('#input').files[0].arrayBuffer();
  return new Promise((ok,fail)=>{
   const w=window.worker;
   const t=setTimeout(()=>{w.terminate();fail(Error('Conversion timeout'));},20000);
   w.onmessage=({data})=>{if(data.kind==='started')return;clearTimeout(t);if(data.kind!=='converted')fail(Error(JSON.stringify(data)));else ok(Array.from(data.output));};
   w.onerror=e=>{clearTimeout(t);fail(Error(e.message));};
   w.postMessage(bytes,[bytes]);
  });
 });
 await writeFile(process.argv[3],Uint8Array.from(result),{flag:'wx'});
 assert.equal(requests.length,before);
 assert.deepEqual(external,[]);
 console.log(JSON.stringify({phase:'strict-CSP browser',status:'pass',outputBytes:result.length,networkRequests:requests.length-before,externalRequests:external.length,chromium:browser.version()}));
}finally{
 console.log('Asset requests:',JSON.stringify(requests));
 if(browser)await browser.close();
 await new Promise(ok=>server.close(ok));
}
