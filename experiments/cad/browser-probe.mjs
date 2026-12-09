// Loopback-only browser experiment. No application deployment.
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { resolve } from 'node:path';
import { chromium } from 'playwright';

const engineRoot = resolve('node_modules/@mlightcad/libredwg-web');
const routes = new Map([
  ['/worker.mjs', [resolve('browser-worker.mjs'), 'text/javascript']],
  ['/engine.js', [resolve(engineRoot,'dist/libredwg-web.js'), 'text/javascript']],
  ['/wasm/libredwg-web.js', [resolve(engineRoot,'wasm/libredwg-web.js'), 'text/javascript']],
  ['/wasm/libredwg-web.wasm', [resolve(engineRoot,'wasm/libredwg-web.wasm'), 'application/wasm']]
]);
const requests = [];
const denied = [];
const csp = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'";
const server = createServer(async (req,res) => {
  requests.push({method:req.method,url:req.url});
  // Lab-only diagnostic: the published Embind glue needs dynamic JS evaluation.
  // Keep the page strict; only the disposable worker response permits eval.
  const workerLabCsp = csp.replace("'wasm-unsafe-eval'", "'wasm-unsafe-eval' 'unsafe-eval'");
  res.setHeader('Content-Security-Policy',req.url === '/worker.mjs' ? workerLabCsp : csp);
  res.setHeader('Cache-Control','no-store');
  if (req.method !== 'GET') { denied.push('method'); res.writeHead(405).end(); return; }
  if (req.url === '/') {
    res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});
    res.end('<!doctype html><meta charset="utf-8"><title>CAD browser lab</title><label>Reference DWG<input type="file" id="source"></label>');
    return;
  }
  if (req.url === '/favicon.ico') { res.writeHead(204).end(); return; }
  const route = routes.get(req.url);
  if (!route) { denied.push(req.url); res.writeHead(404).end(); return; }
  try {
    const bytes = await readFile(route[0]);
    res.writeHead(200,{'Content-Type':route[1]});
    res.end(bytes);
  } catch { res.writeHead(500).end(); }
});
let browser;
try {
  await new Promise((ok,fail)=>{server.once('error',fail);server.listen(0,'127.0.0.1',ok);});
  const origin = 'http://127.0.0.1:'+server.address().port;
  browser = await chromium.launch({headless:true});
  console.log('Chromium version:', browser.version());
  const context = await browser.newContext({acceptDownloads:true,serviceWorkers:'block'});
  const outside = [];
  await context.route('**/*', route=>{
    const url=route.request().url();
    if (url.startsWith(origin+'/')) return route.continue();
    outside.push(new URL(url).protocol);
    return route.abort();
  });
  const page = await context.newPage();
  page.on('pageerror', e=>console.error('PAGE ERROR:', e.message));
  page.on('console', m=>{if(m.type()==='error')console.error('PAGE CONSOLE:',m.text());});
  await page.goto(origin);
  await page.evaluate(async ()=>{
    const worker = new Worker('/worker.mjs',{type:'module'});
    window.labWorker=worker;
    await new Promise((ok,fail)=>{
      const timer=setTimeout(()=>{worker.terminate();fail(new Error('Worker init timeout'));},30000);
      worker.onmessage=({data})=>{clearTimeout(timer);if(data.kind==='ready')ok();else fail(new Error('Worker init: '+(data.message||data.kind)));};
      worker.onerror=e=>{clearTimeout(timer);fail(new Error(e.message||'Worker init failed'));};
    });
    window.runLab = (buffer)=>new Promise((ok,fail)=>{
      const timer=setTimeout(()=>{worker.terminate();fail(new Error('Worker conversion timeout'));},15000);
      worker.onmessage=({data})=>{clearTimeout(timer);ok(data);};
      worker.onerror=e=>{clearTimeout(timer);fail(new Error(e.message||'Worker failed'));};
      worker.postMessage(buffer,[buffer]);
    });
  });
  // Real file input; test without network after the engine has loaded.
  await page.locator('#source').setInputFiles('source.dwg');
  await context.setOffline(true);
  const count = requests.length;
  const negative = await page.evaluate(()=>window.runLab(new Uint8Array([1,2,3]).buffer));
  assert.equal(negative.kind,'rejected');
  const info = await page.evaluate(async ()=>{
    const file = document.querySelector('#source').files[0];
    const result = await window.runLab(await file.arrayBuffer());
    if (result.kind !== 'converted') throw new Error('Conversion failed: '+result.code);
    const link=document.createElement('a');
    link.id='output';
    link.href=URL.createObjectURL(new Blob([result.output],{type:'application/dxf'}));
    link.download='browser-converted.dxf';
    link.textContent='Download converted DXF';
    document.body.append(link);
    return {elapsedMs:result.elapsedMs,outputBytes:result.output.byteLength};
  });
  const [download] = await Promise.all([page.waitForEvent('download'),page.locator('#output').click()]);
  await download.saveAs('browser-converted.dxf');
  assert.equal((await stat('browser-converted.dxf')).size,info.outputBytes);
  assert.equal(requests.length,count,'Unexpected server request during offline conversion');
  assert.deepEqual(outside,[],'Unexpected external request');
  assert.deepEqual(denied,[],'Unexpected loopback request');
  console.log(JSON.stringify({status:'pass',operation:'browser DWG-to-DXF',...info,invalidSignatureRejected:true,serverRequestsDuringOfflineConversion:requests.length-count,externalRequestsObserved:outside.length,validation:'pending independent DXF check'}));
  await page.evaluate(()=>{window.labWorker.terminate();URL.revokeObjectURL(document.querySelector('#output').href);});
} finally {
  console.log('Loopback asset requests:', JSON.stringify(requests));
  console.log('Denied loopback requests:', JSON.stringify(denied));
  if(browser) await browser.close();
  await new Promise(ok=>server.close(ok));
}
