// Callable laboratory operations. Production capability discovery remains empty.
import {dxfToSvg} from '../dxf-svg/dxf-svg.mjs';
import {svgToDxf} from '../svg-dxf/svg-dxf.mjs';
import {inspectDxf, VERSIONS} from './dxf-inspect.mjs';
import {checkDrawing} from './svg-output.mjs';
import {hybridDefs, executeHybrid, hybridDetailsValid, hybridOutputValid, prepareHybrid} from '../cad-reuse/hybrid.mjs';
import {ADAPTER_BUILD} from './qa-q03/build-identity.mjs';

export const SCHEMA_VERSION = 2;
export const RECORD_SCHEMA_VERSION = 3;
export const INPUT_LIMIT = 2 * 1024 * 1024;
export const OUTPUT_LIMIT = 8 * 1024 * 1024;
export const PROBE_LIMIT = 4096;
export const TIMEOUT_MS = 15_000;
export const MAX_FILES = 12;
export const MAX_INPUT_BYTES = 16 * 1024 * 1024;
export const MAX_RESULT_BYTES = 24 * 1024 * 1024;
const MIME = Object.freeze({svg:'image/svg+xml',dxf:'application/dxf',dwg:'application/acad',json:'application/json'});
const {adapter,worker,ui}=ADAPTER_BUILD;
const svgValidator = 'git-blob:6dc454f8fb600b12727025389e7baeb2eef745dd';
const inspector = 'git-blob:9a009ad7dc92ff12112d119923a6e2d8fc8f22b8';
const forward = 'git-blob:009a225924706b7ceb0138e7671ded4d4fb0fb81';
const reverse = 'git-blob:5b564c5ca2c045aefe36dba4be0a610c7ded14bf';
const resources = Object.freeze({inputBytes:INPUT_LIMIT,outputBytes:OUTPUT_LIMIT,previewBytes:OUTPUT_LIMIT,
  browserDeadlineMs:TIMEOUT_MS,entities:10000,workerConcurrency:1,
  cancellation:'browser terminates disposable worker; Node synchronous parser is not preemptible'});
const hybridResources=Object.freeze({inputBytes:INPUT_LIMIT,outputBytes:OUTPUT_LIMIT,previewBytes:0,browserDeadlineMs:TIMEOUT_MS,
  wasmMemoryBytes:268435456,workerConcurrency:1,cancellation:'browser terminates disposable worker'});
const runtime = Object.freeze(['browser-worker','node']);
const defs = [
  {id:'dxf-svg',input:'dxf',target:'svg',engine:'dxf-svg-lab@1',build:{engine:forward,validator:svgValidator,adapter,worker,ui},
   acceptedVersions:VERSIONS,units:['mm','in'],loss:'lossy',
   scope:'ASCII DXF R2000-R2018 listed revisions, mm/in, planar model-space lines, circles, arcs and lightweight polylines; consistent layout ownership and empty paper space required; block definitions unsupported.',
   warning:'Exports a centreline drawing. Layers, styling, metadata and CAD editability are lost.',run:dxfToSvg},
  {id:'svg-dxf',input:'svg',target:'dxf',engine:'svg-dxf-lab@2',build:{engine:reverse,readback:forward,validator:svgValidator,inspector,adapter,worker,ui},
   acceptedVersions:['restricted-svg-xml-subset-v2'],units:['mm','in'],outputVersion:'AC1015',loss:'reconstructive',
   scope:'Lines, circles, unrounded rectangles, polygons, polylines and restricted circular paths. Physical mm/in viewport; transforms and scripts blocked.',
   warning:'Reconstructs centrelines in mm relative to the lower-left viewport. Original CAD coordinates, layers and styling are lost.',run:svgToDxf},
  {id:'dxf-inspect',input:'dxf',target:'json',engine:'dxf-inspect-lab@1',build:{engine:inspector,adapter,worker,ui},
   acceptedVersions:VERSIONS,units:['mm','in','unknown'],loss:'extractive',
   scope:'Bounded ASCII DXF metadata and top-level ENTITIES record counts. Missing metadata is explicitly unknown.',
   warning:'Inspection is not a geometry, visibility, layout or semantic audit. No drawing preview is generated.',run:inspectDxf},
];
const hybrid=hybridDefs.map(op=>({...op,hybrid:true,build:{pin:op.pin,adapter,worker,ui},acceptedVersions:op.input==='dxf'?VERSIONS:['experimental'],units:['unknown']}));
export const operations = Object.freeze([...defs,...hybrid].map(op=>Object.freeze({...op,build:Object.freeze(op.build),
  schemaVersion:SCHEMA_VERSION,runtimes:op.hybrid?Object.freeze(['browser-worker']):runtime,maturity:'lab',resources:op.hybrid?(op.mode==='ascii'||op.mode==='binary'?Object.freeze({...hybridResources,groupTags:200000}):hybridResources):resources,units:Object.freeze(op.units),
  acceptedVersions:Object.freeze(op.acceptedVersions),inputSchema:'operation-request-v2',outputSchema:'operation-result-v2',
  errorSchema:'operation-failure-record-v3',recordSchemaVersion:RECORD_SCHEMA_VERSION})));

const decoder = new TextDecoder();
const encoder = new TextEncoder();
export class OperationError extends Error {
  constructor(category, code, message) {super(message);this.category=category;this.code=code;}
}
const issue=(category,code,message)=>{throw new OperationError(category,code,message);};
export function detectFormat(prefix) {
  const head=decoder.decode(prefix.subarray(0,PROBE_LIMIT)).trimStart();
  if (/^AC10[0-9]{2}/.test(head)) return 'dwg';
  if (head.startsWith('AutoCAD Binary DXF') || /^\s*0\s*\r?\n\s*SECTION\s*\r?\n\s*2\s*\r?\n/.test(head)) return 'dxf';
  if (/^(?:<\?xml[^>]*\?>\s*)?<svg(?=[\s/>])/.test(head)) return 'svg';
  return null;
}
export function routesFor(input,runtime,{includeLab=false,includeHybrid=false}={}) {
  return operations.filter(op=>op.input===input&&(!op.hybrid||includeHybrid===true)&&op.runtimes.includes(runtime)&&(includeLab===true||op.maturity==='stable'));
}
const categories=['resource','unsupported','invalid-input','validation','runtime','internal','cancelled'];
export function problem(error) {
  if(error instanceof OperationError && categories.includes(error.category) && /^[A-Z][A-Z_]{2,40}$/.test(error.code))
    return {category:error.category,code:error.code,message:error.message};
  return {category:'internal',code:'INTERNAL',message:'The operation failed unexpectedly.'};
}
const messages={
  ASCII_ONLY:'This operation requires an ASCII file',
  UNITS_UNSUPPORTED:'DXF must declare millimetres or inches',
  PHYSICAL_UNITS_REQUIRED:'SVG must specify physical width and height in millimetres or inches',
  LAYOUT_STRUCTURE:'The drawing has missing, inconsistent or ambiguous block/layout ownership',
  BLOCK_STRUCTURE_UNSUPPORTED:'Block definitions or model-space block content are outside this Lab route',
  PAPER_SPACE:'Drawings with paper-space geometry are outside this Lab route',
  LAYER_VISIBILITY_UNSUPPORTED:'The drawing contains hidden geometry or an undefined layer',
  NONPLANAR_ENTITY:'Only geometry in the XY plane is supported',
  UNSUPPORTED_ENTITY:'The drawing contains an unsupported DXF entity',
  DEGENERATE_SEGMENT:'A converted segment would have zero length'
};
function convert(op,input) {
  try{return op.run(input);}
  catch(error){
    const code=(error?.message??'').split(':')[0];
    if(!/^[A-Z][A-Z_]{2,40}$/.test(code))throw error;
    const category=code.includes('LIMIT')||code==='INPUT_SIZE'?'resource':/UNSUPPORTED|SUBSET|UNITS_REQUIRED|NONPLANAR|PAPER_SPACE|ASCII_ONLY/.test(code)?'unsupported':'invalid-input';
    issue(category,code,(messages[code]??'Input could not be converted')+' ('+code+').');
  }
}
async function describe(bytes,checksum) {
  const identity={bytes:bytes.byteLength};
  if(checksum){
    if(!globalThis.crypto?.subtle)issue('runtime','CHECKSUM_UNAVAILABLE','SHA-256 requires a secure browser context.');
    const digest=await crypto.subtle.digest('SHA-256',bytes);
    identity.sha256=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
  }
  return identity;
}
const plain=o=>o!==null&&typeof o==='object'&&!Array.isArray(o)&&[Object.prototype,null].includes(Object.getPrototypeOf(o));
const keys=(o,required,optional=[])=>plain(o)&&required.every(k=>Object.hasOwn(o,k))&&Object.keys(o).every(k=>required.includes(k)||optional.includes(k));
const listOfStrings=a=>Array.isArray(a)&&a.every(s=>typeof s==='string');
const buildMatches=(a,b)=>keys(a,Object.keys(b))&&Object.entries(b).every(([k,v])=>a[k]===v);
const emptyEvidence=()=>({inspectionEnvelope:null,dxfReadback:null,svgStructure:null});
const evidenceKeys=['inspectionEnvelope','dxfReadback','svgStructure'];
function same(a,b){
  if(a===b)return true;
  if(Array.isArray(b))return Array.isArray(a)&&a.length===b.length&&b.every((v,i)=>same(a[i],v));
  if(plain(b))return keys(a,Object.keys(b))&&Object.entries(b).every(([k,v])=>same(a[k],v));
  return false;
}
const finiteBounds=a=>Array.isArray(a)&&a.length===4&&a.every(Number.isFinite)&&a[0]<=a[2]&&a[1]<=a[3];
function requestSchema(request){
  if(!keys(request,['schemaVersion','operation','bytes','includeLab','checksum'])||
    request.schemaVersion!==SCHEMA_VERSION||typeof request.operation!=='string'||
    typeof request.includeLab!=='boolean'||typeof request.checksum!=='boolean')
    issue('invalid-input','REQUEST_SCHEMA','Invalid version 2 operation request.');
}
function identity(op,runtime){
  return {operation:op?.id??null,operationSchemaVersion:SCHEMA_VERSION,engine:op?.engine??null,
    build:op?.build??null,runtime,maturity:op?.maturity??'lab',loss:op?.loss??null};
}
export function failureRecord(request,runtime,error,{phase='operation',inputBytes,elapsedMs=0}={}){
  const op=operations.find(op=>op.id===request?.operation);
  return {schemaVersion:RECORD_SCHEMA_VERSION,outcome:'failure',...identity(op,runtime),
    settings:{checksum:request?.checksum===true,target:op?.target??null},
    input:{expectedFormat:op?.input??null,bytes:Number.isSafeInteger(inputBytes)&&inputBytes>=0?inputBytes:request?.bytes instanceof ArrayBuffer?request.bytes.byteLength:null,sha256:null},
    output:null,elapsedMs:Math.max(0,Number.isFinite(elapsedMs)?elapsedMs:0),phase,
    error:problem(error),validation:{status:'failed',checks:[],coverage:'no output retained',evidence:emptyEvidence()}};
}
// Failure records are local diagnostics; input hash is explicitly unavailable on failure.
export function validateFailureRecord(record,request,expectedBytes,runtime){
  const op=operations.find(o=>o.id===request?.operation),r=record;
  if(!op||!keys(r,['schemaVersion','outcome','operation','operationSchemaVersion','engine','build','runtime','maturity','loss','settings','input','output','elapsedMs','phase','error','validation'])||
    r.schemaVersion!==RECORD_SCHEMA_VERSION||r.outcome!=='failure'||r.operation!==op.id||r.operationSchemaVersion!==SCHEMA_VERSION||
    r.engine!==op.engine||!buildMatches(r.build,op.build)||r.runtime!==runtime||r.maturity!=='lab'||r.loss!==op.loss||
    !keys(r.settings,['checksum','target'])||r.settings.checksum!==request.checksum||r.settings.target!==op.target||
    !keys(r.input,['expectedFormat','bytes','sha256'])||r.input.expectedFormat!==op.input||r.input.bytes!==expectedBytes||r.input.sha256!==null||
    r.output!==null||!Number.isFinite(r.elapsedMs)||r.elapsedMs<0||!['operation','queue','deadline','validation'].includes(r.phase)||
    !keys(r.error,['category','code','message'])||!categories.includes(r.error.category)||!/^[A-Z][A-Z_]{2,40}$/.test(r.error.code)||
    typeof r.error.message!=='string'||r.error.message.length>512||
    !keys(r.validation,['status','checks','coverage','evidence'])||!keys(r.validation.evidence,evidenceKeys)||Object.values(r.validation.evidence).some(v=>v!==null)||r.validation.status!=='failed'||!Array.isArray(r.validation.checks)||r.validation.checks.length!==0||r.validation.coverage!=='no output retained')
    issue('validation','FAILURE_SCHEMA','Invalid failure record.');
  return r;
}
function drawing(bytes,count,bounds,units){
  try{return checkDrawing(bytes,count,{bounds,units});}
  catch{issue('validation','SVG_STRUCTURE','Geometry preview failed its structural or numeric checks. Output was discarded.');}
}
export function validateDxfOutput(output,report,count){
  try{
    const meta=inspectDxf(output,{readback:true});
    const parsed=dxfToSvg(output,{readback:true});
    const counts=parsed.report.entityCounts;
    if(meta.version!=='AC1015'||meta.units!=='mm'||meta.unknownTypes.length||
       Object.keys(meta.entityCounts).some(k=>!['LINE','CIRCLE','LWPOLYLINE'].includes(k))||meta.entityCount!==count||Object.values(counts).reduce((a,b)=>a+b,0)!==count||
       Object.entries(meta.entityCounts).some(([k,v])=>counts[k]!==v))throw Error('metadata');
    const bounds=parsed.report.bounds,[w,h]=report.viewportMm;
    // Containment is an invariant, not a source/target equivalence test or CNC tolerance.
    const eps=1e-8+64*Number.EPSILON*Math.max(w,h,1);
    if(![w,h,...bounds].every(Number.isFinite)||w<=0||h<=0||
       bounds[0]>bounds[2]||bounds[1]>bounds[3]||
       bounds[0]<-eps||bounds[1]<-eps||bounds[2]>w+eps||bounds[3]>h+eps)throw Error('bounds');
    return {preview:encoder.encode(parsed.svg),bounds,evidence:{status:'passed',version:meta.version,units:meta.units,entityCount:count,entityCounts:meta.entityCounts,viewportMm:report.viewportMm,bounds}};
  }catch{issue('validation','DXF_READBACK','DXF readback failed. Output was discarded.');}
}
export async function runOperation(request,runtime,{signal}={}){
  if(!(request?.bytes instanceof ArrayBuffer)||!request.bytes.byteLength||request.bytes.byteLength>INPUT_LIMIT)
    issue('resource','INPUT_SIZE','Use a file between 1 byte and 2 MiB.');
  requestSchema(request);
  const cancel=()=>{if(signal?.aborted)issue('cancelled','CANCELLED','Cancelled. No output retained.');};
  cancel();
  const {bytes,operation,includeLab,checksum}=request;
  const input=new Uint8Array(bytes),format=detectFormat(input);
  const op=routesFor(format,runtime,{includeLab,includeHybrid:true}).find(item=>item.id===operation);
  if(!op)issue('unsupported','ROUTE_UNAVAILABLE','No authorised operation matches the detected file format and target.');
  const start=performance.now();
  if(op.hybrid){
    let converted;
    try{converted=await executeHybrid(op,input);}
    catch(error){
      const message=String(error?.message??error);
      const code=message.split(':')[0];
      const safe=/^[A-Z][A-Z_]{2,40}$/.test(code)?code:'ENGINE_FAILURE';
      const category=/LIMIT|SIZE/.test(safe)?'resource':/UNSUPPORTED|ASCII_ONLY/.test(safe)?'unsupported':/READBACK|DIAGNOSTICS/.test(safe)?'validation':/ENGINE/.test(safe)?'runtime':'invalid-input';
      issue(category,safe,safe==='EXPERIMENTAL_DIAGNOSTICS'?message.slice(0,500):'Hybrid Lab operation failed ('+safe+'). No output retained.');
    }
    cancel();
    const {output,details}=converted;
    if(!(output instanceof Uint8Array)||!output.length||output.length>OUTPUT_LIMIT)issue('resource','OUTPUT_SIZE','Output exceeds the 8 MiB laboratory limit.');
    if(detectFormat(output)!==op.target||!hybridOutputValid(op,output))issue('validation','OUTPUT_FORMAT','Unexpected output format. No output retained.');
    if(!hybridDetailsValid(op,details))issue('validation','RESULT_SCHEMA','Invalid engine evidence.');
    const inputIdentity=await describe(input,checksum),outputIdentity=await describe(output,checksum);
    cancel();
    return {schemaVersion:SCHEMA_VERSION,format:op.target,mime:MIME[op.target],output,preview:null,bounds:null,entityCount:null,
      record:{schemaVersion:RECORD_SCHEMA_VERSION,outcome:'success',...identity(op,runtime),
        settings:{checksum,target:op.target},input:{format,...inputIdentity},output:{format:op.target,...outputIdentity},
        elapsedMs:performance.now()-start,validation:{status:'unverified',checks:[details.kind==='typed-tag-readback'?'Engine reparse matched all typed group tags':'Experimental engine returned bytes and diagnostics; independent fidelity not established'],evidence:emptyEvidence(),
          coverage:'Lab only; independent semantic and application fidelity not established for this file'},details}};
  }
  const converted=convert(op,input);
  cancel();
  const inspection=op.id==='dxf-inspect';
  const details=inspection?converted:converted.report;
  const output=encoder.encode(inspection?JSON.stringify(details,null,2):converted[op.target]);
  if(!output.length||output.length>OUTPUT_LIMIT)issue('resource','OUTPUT_SIZE','Output exceeds the 8 MiB laboratory limit.');
  let preview=inspection?null:output;
  let bounds=details.bounds??null;
  const entityCount=details.entityCount??Object.values(details.entityCounts).reduce((a,b)=>a+b,0);
  const checks=[],evidence=emptyEvidence();
  if(inspection){
    checks.push('ASCII group envelope, section boundaries, EOF and metadata record counts checked');
    evidence.inspectionEnvelope={status:'passed',scope:'top-level-records',version:details.version,units:details.units,entityCount};
  }else if(op.target==='dxf'){
    const readback=validateDxfOutput(output,details,entityCount);
    ({preview,bounds}=readback);
    evidence.dxfReadback=readback.evidence;
    checks.push('DXF readback matched R2000, mm units, entity counts and viewport containment; planar numeric invariants checked');
  }
  if(preview){
    if(preview.length>OUTPUT_LIMIT)issue('resource','PREVIEW_SIZE','The geometry preview exceeds the 8 MiB laboratory limit.');
    evidence.svgStructure={status:'passed',...drawing(preview,entityCount,bounds,op.target==='dxf'?'mm':details.units)};
    checks.push('Generated SVG passed exact root/group/namespace/attribute/path, physical scale, geometry containment and non-arc extent checks (where applicable)');
  }
  const inputIdentity=await describe(input,checksum),outputIdentity=await describe(output,checksum);
  cancel();
  return {schemaVersion:SCHEMA_VERSION,format:op.target,mime:MIME[op.target],output,preview,bounds,entityCount,
    record:{schemaVersion:RECORD_SCHEMA_VERSION,outcome:'success',...identity(op,runtime),
      settings:{checksum,target:op.target},input:{format,...inputIdentity},output:{format:op.target,...outputIdentity},
      elapsedMs:performance.now()-start,validation:{status:'unverified',checks,evidence,
        coverage:inspection?'metadata only; geometry and semantics unchecked':'structural and numeric invariants; source-to-output fidelity not independently established for this file'},details}};
}
// Validate worker envelope before creating any downloadable object URLs.
export function validateResult(result,request,expectedBytes,runtime){
  const op=operations.find(o=>o.id===request?.operation);
  const r=result?.record;
  const validIdentity=(value,format,length)=>keys(value,['format','bytes'],['sha256'])&&value.format===format&&value.bytes===length&&
    (request.checksum?/^[a-f0-9]{64}$/.test(value.sha256??''):value.sha256===undefined);
  if(!op||request.schemaVersion!==SCHEMA_VERSION||request.includeLab!==true||typeof request.checksum!=='boolean'||!op.runtimes.includes(runtime)||!Number.isSafeInteger(expectedBytes)||expectedBytes<1||expectedBytes>INPUT_LIMIT||!keys(result,['schemaVersion','format','mime','output','preview','bounds','entityCount','record'])||result.schemaVersion!==SCHEMA_VERSION||result.format!==op.target||result.mime!==MIME[op.target]||
    !(result.output instanceof Uint8Array)||!result.output.length||result.output.length>OUTPUT_LIMIT||
    (op.hybrid?result.entityCount!==null:(!Number.isInteger(result.entityCount)||result.entityCount<0||result.entityCount>10000))||
    !keys(r,['schemaVersion','outcome','operation','operationSchemaVersion','engine','build','runtime','maturity','loss','settings','input','output','elapsedMs','validation','details'])||r.schemaVersion!==RECORD_SCHEMA_VERSION||r.outcome!=='success'||r.operation!==op.id||
    r.operationSchemaVersion!==SCHEMA_VERSION||r.engine!==op.engine||!buildMatches(r.build,op.build)||
    r.runtime!==runtime||r.maturity!=='lab'||r.loss!==op.loss||!keys(r.settings,['checksum','target'])||r.settings?.checksum!==request.checksum||
    r.settings?.target!==op.target||!validIdentity(r.input,op.input,expectedBytes)||
    !validIdentity(r.output,op.target,result.output.length)||!Number.isFinite(r.elapsedMs)||r.elapsedMs<0||
    !keys(r.validation,['status','checks','coverage','evidence'])||!keys(r.validation.evidence,evidenceKeys)||r.validation?.status!=='unverified'||!Array.isArray(r.validation.checks)||!r.validation.checks.length||
    !r.validation.checks.every(s=>typeof s==='string')||typeof r.validation.coverage!=='string'||
    !plain(r.details)||!Array.isArray(r.details.warnings)||!r.details.warnings.every(s=>typeof s==='string'))
    issue('validation','RESULT_SCHEMA','Invalid worker result. Output was discarded.');
  if(op.hybrid){
    if(result.preview!==null||result.bounds!==null||!hybridDetailsValid(op,r.details)||
       Object.values(r.validation.evidence).some(v=>v!==null)||detectFormat(result.output)!==op.target||!hybridOutputValid(op,result.output)||
       !same(r.validation.checks,[r.details.kind==='typed-tag-readback'?'Engine reparse matched all typed group tags':'Experimental engine returned bytes and diagnostics; independent fidelity not established'])||
       r.validation.coverage!=='Lab only; independent semantic and application fidelity not established for this file')
      issue('validation','RESULT_SCHEMA','Invalid hybrid Lab result. Output was discarded.');
    return result;
  }
  if(op.target==='json'){
    const d=r.details,e=r.validation.evidence;
    const counts=plain(d.entityCounts)&&Object.entries(d.entityCounts).every(([k,v])=>/^[A-Z][A-Z0-9_]{0,63}$/.test(k)&&Number.isSafeInteger(v)&&v>0)&&Object.values(d.entityCounts).reduce((a,b)=>a+b,0)===result.entityCount;
    if(!keys(d,['schemaVersion','status','version','versionProfile','units','unitCode','sections','unknownSections','entityCount','entityCounts','unknownTypes','warnings'])||d.schemaVersion!==1||d.status!=='unverified'||
       (d.version!==null&&!VERSIONS.includes(d.version))||d.versionProfile!==(d.version===null?'unknown':'listed-ascii-revision')||
       d.units!==(d.unitCode===1?'in':d.unitCode===4?'mm':null)||(d.unitCode!==null&&(!Number.isInteger(d.unitCode)||d.unitCode<0))||
       !listOfStrings(d.sections)||d.sections.length>64||new Set(d.sections).size!==d.sections.length||!d.sections.every(s=>/^[A-Z][A-Z0-9_]{0,63}$/.test(s))||!d.sections.includes('ENTITIES')||
       !listOfStrings(d.unknownSections)||!same(d.unknownSections,d.sections.filter(s=>!['HEADER','CLASSES','TABLES','BLOCKS','ENTITIES','OBJECTS','THUMBNAILIMAGE','ACDSDATA'].includes(s)))||
       !listOfStrings(d.unknownTypes)||!counts||!same(d.unknownTypes,Object.keys(d.entityCounts).filter(t=>!['LINE','CIRCLE','ARC','LWPOLYLINE'].includes(t)).sort())||
       !same(e.inspectionEnvelope,{status:'passed',scope:'top-level-records',version:d.version,units:d.units,entityCount:result.entityCount})||e.dxfReadback!==null||e.svgStructure!==null||
       result.preview!==null||result.bounds!==null||result.entityCount!==r.details.entityCount||
      decoder.decode(result.output)!==JSON.stringify(r.details,null,2))
      issue('validation','RESULT_SCHEMA','Invalid inspection result. Output was discarded.');
  }else{
    if(!finiteBounds(result.bounds)||result.entityCount<1)issue('validation','RESULT_SCHEMA','Invalid geometry bounds. Output was discarded.');
    if(op.target==='svg'&&(!keys(r.details,['status','version','units','entityCounts','bounds','warnings'])||r.details.status!=='unverified'||!VERSIONS.includes(r.details.version)||!['mm','in'].includes(r.details.units)||!plain(r.details.entityCounts)||!Object.entries(r.details.entityCounts).every(([k,v])=>['LINE','CIRCLE','ARC','LWPOLYLINE'].includes(k)&&Number.isInteger(v)&&v>0)||Object.values(r.details.entityCounts).reduce((a,b)=>a+b,0)!==result.entityCount||JSON.stringify(r.details.bounds)!==JSON.stringify(result.bounds)))
      issue('validation','RESULT_SCHEMA','Invalid DXF conversion evidence. Output was discarded.');
    if(op.target==='dxf'&&(!keys(r.details,['status','units','viewportMm','entityCount','warnings'])||r.details.status!=='unverified'||r.details.units!=='mm'||r.details.entityCount!==result.entityCount||!Array.isArray(r.details.viewportMm)||r.details.viewportMm.length!==2||!r.details.viewportMm.every(v=>Number.isFinite(v)&&v>0)))
      issue('validation','RESULT_SCHEMA','Invalid SVG conversion evidence. Output was discarded.');
    if(op.target==='svg'&&result.preview!==result.output)
      issue('validation','RESULT_SCHEMA','Unexpected separate SVG preview. Output was discarded.');
    const e=r.validation.evidence,actual={status:'passed',...drawing(result.preview,result.entityCount,result.bounds,op.target==='dxf'?'mm':r.details.units)};
    if(e.inspectionEnvelope!==null||!same(e.svgStructure,actual))issue('validation','RESULT_SCHEMA','Invalid SVG evidence. Output was discarded.');
    if(op.target==='svg'&&e.dxfReadback!==null)issue('validation','RESULT_SCHEMA','Unexpected DXF evidence. Output was discarded.');
    if(op.target==='dxf'){
      const d=e.dxfReadback;
      if(!keys(d,['status','version','units','entityCount','entityCounts','viewportMm','bounds'])||d.status!=='passed'||d.version!=='AC1015'||d.units!=='mm'||d.entityCount!==result.entityCount||
         !plain(d.entityCounts)||!Object.entries(d.entityCounts).every(([k,v])=>['LINE','CIRCLE','LWPOLYLINE'].includes(k)&&Number.isInteger(v)&&v>0)||Object.values(d.entityCounts).reduce((a,b)=>a+b,0)!==result.entityCount||!same(d.bounds,result.bounds)||!same(d.viewportMm,r.details.viewportMm))
        issue('validation','RESULT_SCHEMA','Invalid DXF readback evidence. Output was discarded.');
    }
  }
  return result;
}

export async function prepareLabOperation(id,bytes){
  const op=operations.find(o=>o.id===id&&o.hybrid);
  if(!op)issue('unsupported','ROUTE_UNAVAILABLE','Unknown hybrid route.');
  try{await prepareHybrid(op,bytes);}
  catch{issue('runtime','ENGINE_UNAVAILABLE','Local pinned engine could not be initialized. No input processed.');}
}
