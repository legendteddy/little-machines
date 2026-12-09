// SPDX-License-Identifier: GPL-3.0-or-later
// Diagnostic Node encoding of original Q05 synthetic fixtures, not browser qualification.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const [engine,input,output]=process.argv.slice(2);
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const source=readFileSync(input);
assert(source.length>0 && source.length<=2*1024*1024);
const {default:createModule}=await import(pathToFileURL(engine).href);
const mod=await createModule();
mod.FS.writeFile('/input.dxf',source);
const status=mod._lm_dxf_to_dwg();
console.log(JSON.stringify({status,source_sha256:digest(source)}));
if(status!==0){
  assert.throws(()=>mod.FS.stat('/output.dwg'));
  process.exit(2);
}
const dwg=Buffer.from(mod.FS.readFile('/output.dwg'));
assert(dwg.length>0 && dwg.length<=16*1024*1024);
assert.equal(dwg.subarray(0,6).toString(),'AC1015');
writeFileSync(output,dwg,{flag:'wx'});
console.log(JSON.stringify({status,bytes:dwg.length,dwg_sha256:digest(dwg)}));
