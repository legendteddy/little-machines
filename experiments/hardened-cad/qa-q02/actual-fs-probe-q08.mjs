// SPDX-License-Identifier: GPL-3.0-or-later
// Qualification-only actual generated-module probe. Not a production worker.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {installOutputBound,OUTPUT_LIMIT} from './output-bound.mjs';

const [label, test] = process.argv.slice(2);
assert.ok(['control','candidate'].includes(label),'Use only the two cleared engines');
assert.ok(['direct-write','truncate','mmap','forward-small','forward-normal',
  'reverse-small','reverse-normal','unexpected-file'].includes(test));
const dir = fileURLToPath(new URL('./local/q08-prepared/'+label+'/',import.meta.url));
const engine = join(dir,'build','engine.mjs');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const before = process.memoryUsage();
const start = performance.now();
const mod = await (await import(pathToFileURL(engine).href)).default();
const fs = mod.FS;
const reverse = test.startsWith('reverse');
const path = reverse ? '/output.dwg' : '/output.dxf';
const native = reverse || test.startsWith('forward');
let input;
if(native){
  input = readFileSync(join(dir,reverse?'reverse-source.dxf':'source.dwg'));
  assert.ok(input.length>=6&&input.length<=2*1024*1024);
  if(!reverse)assert.equal(sha(input),'358fc09c7c27737ba3b500eac122caee4c83c270f5ccb8a9f7f8f3d4b763d937');
  fs.writeFile(reverse?'/input.dxf':'/input.dwg',input);
}
const limit = test.endsWith('small') ? 1024 : OUTPUT_LIMIT;
const guard = installOutputBound(fs,path,limit);
let status = null, failure = null, output = null, verdict = 'blocked';
try{
  if(native){
    status = reverse?mod._lm_dxf_to_dwg():mod._lm_dwg_to_dxf();
    guard.assertUsable(status);
    assert.ok(fs.stat(path).size>0&&fs.stat(path).size<=limit);
    // Read only after successful native and adapter checks; never export bytes.
    const bytes = fs.readFile(path);
    if(reverse)assert.equal(new TextDecoder().decode(bytes.subarray(0,6)),'AC1015');
    output = {bytes:bytes.length,sha256:sha(bytes)};
  }else{
    const stream=fs.open(test==='unexpected-file'?'/unexpected':path,'w+');
    if(test==='direct-write'){
      const chunk=new Uint8Array(65536);
      for(let i=0;i<limit/chunk.length;i++)assert.equal(fs.write(stream,chunk,0,chunk.length),chunk.length);
      assert.equal(fs.stat(path).size,limit);
      fs.write(stream,new Uint8Array(1),0,1);
    }else if(test==='truncate'){
      fs.ftruncate(stream.fd,limit+1);
    }else if(test==='mmap'){
      fs.mmap(stream,4096,0,3,1);
    }else{
      fs.write(stream,new Uint8Array(1),0,1);
    }
  }
}catch(error){failure=String(error);}
const metrics=guard.metrics();
if(test.endsWith('normal')){
  if(!failure&&status===0&&output)verdict='limited-probe-pass';
}else if(failure&&metrics.breach&&output===null){
  // A guard breach, not arbitrary native failure, is required for these cases.
  // A rejected operation must not produce a delivered result.
  verdict='limited-probe-pass';
}
console.log(JSON.stringify({label,test,engineJS:sha(readFileSync(engine)),
  engineWASM:sha(readFileSync(join(dir,'build','engine.wasm'))),
  inputSHA256:input?sha(input):null,status,failure,output,metrics,verdict,
  elapsedMs:performance.now()-start,wasmHeapBytes:mod.HEAPU8.byteLength,
  before,after:process.memoryUsage(),nodeProcessMaxRSSKiB:process.resourceUsage().maxRSS,
  caveat:'Node process only; no browser peak, native allocation breakdown or complete syscall coverage'}));
if(verdict!=='limited-probe-pass')process.exitCode=2;
