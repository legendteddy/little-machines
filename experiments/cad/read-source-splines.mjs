// Cross-path diagnosis, not independent DWG decoding.
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {LibreDwg,Dwg_File_Type} from '@mlightcad/libredwg-web';
const [input,output]=process.argv.slice(2);
const engine=await LibreDwg.create(resolve('node_modules/@mlightcad/libredwg-web/wasm'));
const bytes=readFileSync(input);
const ptr=engine.dwg_read_data(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),Dwg_File_Type.DWG);
if(!ptr)throw Error('No DWG pointer');
try {
 const {database,stats}=engine.convertEx(ptr);
 const splines=database.entities.filter(e=>e.type==='SPLINE').map(e=>({handle:e.handle,degree:e.degree,flags:e.flag,knots:e.knots,controlPoints:e.controlPoints,fitPoints:e.fitPoints,weights:e.weights??[]}));
 if(splines.length!==2)throw Error('Unexpected fixture spline count: '+splines.length);
 writeFileSync(output,JSON.stringify(splines),{flag:'wx'});
 console.log(JSON.stringify({source:input,splineCount:splines.length,unknownEntityCount:stats.unknownEntityCount}));
} finally {engine.dwg_free(ptr)}
