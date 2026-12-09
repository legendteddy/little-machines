// Experimental same-engine round trip. Not independent DWG validation.
import createModule from './build/engine.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const original=readFileSync(process.argv[2]);
const encoder=await createModule();
encoder.FS.writeFile('/input.dxf',original);
const status=encoder._lm_dxf_to_dwg();
console.log(JSON.stringify({operation:'DXF-to-DWG',status}));
if(status!==0){assert.throws(()=>encoder.FS.stat('/output.dwg'));process.exit(2);}
const dwg=Uint8Array.from(encoder.FS.readFile('/output.dwg'));
assert.equal(new TextDecoder().decode(dwg.slice(0,6)),'AC1015');
writeFileSync(process.argv[3],dwg,{flag:'wx'});
console.log(JSON.stringify({operation:'DXF-to-DWG',header:'AC1015',bytes:dwg.length}));
const decoder=await createModule();
decoder.FS.writeFile('/input.dwg',dwg);
const readStatus=decoder._lm_dwg_to_dxf();
console.log(JSON.stringify({operation:'DWG-to-DXF-roundtrip',status:readStatus}));
if(readStatus!==0){assert.throws(()=>decoder.FS.stat('/output.dxf'));process.exit(3);}
writeFileSync(process.argv[4],decoder.FS.readFile('/output.dxf'),{flag:'wx'});
