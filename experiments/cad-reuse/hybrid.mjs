// SPDX-License-Identifier: GPL-3.0-or-later
// Local build assets only. Never fetch an input, a remote engine, or a fallback.
const prefix = new URL('./dist/',import.meta.url);
const CRAFT='dac0a27ac63fc7e77d78a94a0485466e6c3771a3';
const ACAD='a0dcab7f550953dff02252a0b941a47918142097d50071311135253f0c5fd84f';
export const hybridDefs = [
  {id:'dxf-ascii',input:'dxf',target:'dxf',title:'DXF ASCII rewrite',mode:'ascii',engine:'craft-dxf@'+CRAFT,pin:CRAFT,loss:'unverified',
   scope:'R2000-R2018 ASCII or canonical binary DXF, ASCII text only; typed group tags preserved by engine readback.',
   warning:'Unverified Lab candidate. Formatting may change; tag readback does not establish CAD application or semantic fidelity.'},
  {id:'dxf-binary',input:'dxf',target:'dxf',title:'DXF binary rewrite',mode:'binary',engine:'craft-dxf@'+CRAFT,pin:CRAFT,loss:'unverified',
   scope:'R2000-R2018 ASCII or canonical binary DXF, ASCII text only; typed group tags preserved by engine readback.',
   warning:'Unverified Lab candidate. Binary output is not independently qualified for arbitrary drawings.'},
  {id:'dwg-dxf-experimental',input:'dwg',target:'dxf',title:'DXF (experimental DWG decode)',mode:'forward',engine:'acadrust@0.6.9',pin:ACAD,loss:'experimental',
   scope:'Experimental DWG decoding only. Known complex drawing fidelity and CAD application blockers remain.',
   warning:'Experimental candidate, not a verified conversion. Known geometry/metadata differences; do not use for production.'},
  {id:'dxf-dwg-experimental',input:'dxf',target:'dwg',title:'DWG (experimental encoding)',mode:'reverse',engine:'acadrust@0.6.9',pin:ACAD,loss:'experimental',
   scope:'Experimental DWG encoding only. Independent decoder disagreements remain.',
   warning:'Experimental candidate, not a verified conversion. Do not use for production.'}
];
const isCraft = op => op.mode==='ascii'||op.mode==='binary';
const engines = new Map();
async function engine(op) {
  const name=isCraft(op)?'craft':'acadrust';
  if(!engines.has(name)) {
    // The build script emits JS containing immutable WASM bytes, allowing
    // initialization with connect-src 'none' and no runtime fetch().
    engines.set(name,(async()=>{
      const mod=await import(new URL(name+'.js',prefix).href);
      const asset=await import(new URL(name+'-bytes.mjs',prefix).href);
      const bytes=Uint8Array.from(atob(asset.base64),c=>c.charCodeAt(0));
      const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
      if(hash!==asset.sha256 || asset.pin!==op.pin) throw Error('ENGINE_IDENTITY');
      await mod.default({module_or_path:bytes});
      return {mod,hash};
    })());
  }
  return engines.get(name);
}
export async function prepareHybrid(op){await engine(op);}
export async function executeHybrid(op,input) {
  const {mod,hash}=await engine(op);
  if(isCraft(op)){
    const r=mod.browser_rewrite(op.mode,input);
    try{return {output:r.take_bytes(),details:{kind:'typed-tag-readback',version:r.revision(),tagCount:r.tag_count(),wasmSha256:hash,diagnostics:null,warnings:[op.warning]}};}
    finally{r.free();}
  }
  const r=mod.browser_convert(op.mode,input);
  try{
    const summary=r.summary(),diagnostics=r.diagnostics();
    // A known omission/recovery is a failed conversion, not just a warning.
    if(!/\bskipped=0\b/.test(summary)||!/\brecovered_errors=0\b/.test(summary)||
       !/\bstream_completed=true\b/.test(summary)||!/\brecord_stream_read=true\b/.test(summary)||
       (op.mode==='forward'&&!/\bomission_count=0\b/.test(summary))||
       (op.mode==='reverse'&&!/\bwriter_diagnostic_count=0\b/.test(summary))) {
      throw Error('EXPERIMENTAL_DIAGNOSTICS: '+summary.slice(0,380));
    }
    return {output:r.take_bytes(),details:{kind:'experimental-dwg',version:null,tagCount:null,wasmSha256:hash,
      diagnostics:{summary:summary.slice(0,4096),notes:diagnostics.slice(0,65536),truncated:summary.length>4096||diagnostics.length>65536},warnings:[op.warning]}};
  }finally{r.free();}
}
export function hybridOutputValid(op,output){
  const binary=output.length>=22&&new TextDecoder().decode(output.subarray(0,22))==='AutoCAD Binary DXF\r\n\x1a\0';
  return op.mode==='binary'?binary:op.mode==='ascii'?!binary:true;
}
export function hybridDetailsValid(op,d){
  const key=(o,ks)=>o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).length===ks.length&&ks.every(k=>Object.hasOwn(o,k));
  if(!key(d,['kind','version','tagCount','wasmSha256','diagnostics','warnings'])||!/^[a-f0-9]{64}$/.test(d.wasmSha256)||
     !Array.isArray(d.warnings)||d.warnings.length!==1||d.warnings[0]!==op.warning)return false;
  if(isCraft(op))return d.kind==='typed-tag-readback'&&/^AC10(15|18|21|24|27|32)$/.test(d.version)&&
    Number.isInteger(d.tagCount)&&d.tagCount>0&&d.tagCount<=200000&&d.diagnostics===null;
  return d.kind==='experimental-dwg'&&d.version===null&&d.tagCount===null&&key(d.diagnostics,['summary','notes','truncated'])&&
    typeof d.diagnostics.summary==='string'&&d.diagnostics.summary.length<=4096&&typeof d.diagnostics.notes==='string'&&
    d.diagnostics.notes.length<=65536&&typeof d.diagnostics.truncated==='boolean';
}
