// Independent QA driver: use the existing route unchanged, retain exact output bytes.
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {runOperation,problem,SCHEMA_VERSION} from '../../converter-ui/operations.mjs';
const root=process.argv[2];
const svg='<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="80mm" viewBox="0 0 100 80"><g fill="none" stroke="black" stroke-width="0.15"><line x1="10" y1="20" x2="30" y2="20"/><circle cx="50" cy="40" r="5"/><path d="M 30 40 A 12.5 12.5 0 0 0 50 40"/></g></svg>';
const run=(operation,input)=>runOperation({schemaVersion:SCHEMA_VERSION,operation,bytes:Uint8Array.from(input).buffer,includeLab:true,checksum:true},'node');
for(const [route,input,name] of [['svg-dxf',Buffer.from(svg),'planar.dxf'],['dxf-svg',readFileSync(join(root,'source.dxf')),'planar.svg']]){
 const r=await run(route,input);
 assert.equal(r.record.validation.status,'unverified');
 writeFileSync(join(root,name),r.output,{flag:'wx'});
 console.log(JSON.stringify({route,...r.record}));
}
let failures=0;
for(const [name,route,input] of [
 ['widths','dxf-svg',readFileSync(join(root,'geometry.dxf'))],
 ['nonplanar','dxf-svg',readFileSync(join(root,'ocs.dxf'))],
 ['blocks','dxf-svg',readFileSync(join(root,'blocks.dxf'))],
 ['paper','dxf-svg',readFileSync(join(root,'paper_objects.dxf'))],
 ['truncated','dxf-svg',Buffer.from('0\nSECTION\n2\nHEADER\n')],
 ['script','svg-dxf',Buffer.from(svg.replace('</g>','<script/></g>'))],
 ['malformed','svg-dxf',Buffer.from(svg.slice(0,-6))],
 ['oversized','svg-dxf',Buffer.alloc(2097153)],
 ['dwg','svg-dxf',Buffer.from('AC1015not a drawing')]
]){
 let error, result;
 try{result=await run(route,input);}catch(e){error=problem(e);}
 if(!error||error.code==='INTERNAL'){failures++;console.log(JSON.stringify({name,status:'FAIL-expected-rejection',record:result?.record,error}));continue;}
 console.log(JSON.stringify({name,status:'rejected',error}));
}

if(failures)process.exitCode=1;
