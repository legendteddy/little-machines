import assert from 'node:assert/strict';
import {test} from 'node:test';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {readFileSync} from 'node:fs';
import {detectFormat, INPUT_LIMIT, routesFor, runOperation, validateResult, validateDxfOutput, failureRecord, validateFailureRecord, OperationError, SCHEMA_VERSION, RECORD_SCHEMA_VERSION} from './operations.mjs';
import {checkDrawing} from './svg-output.mjs';
const encode = string => new TextEncoder().encode(string);
const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="50mm" height="50mm" viewBox="0 0 50 50"><circle cx="5" cy="10" r="3" fill="none" stroke="black"/></svg>';
const req=(operation,source,extra={})=>({schemaVersion:SCHEMA_VERSION,operation,bytes:encode(source).buffer,includeLab:true,checksum:false,...extra});
const drawing='<svg xmlns="http://www.w3.org/2000/svg" width="12mm" height="12mm" viewBox="-1 -1 12 12"><g fill="none" stroke="black" stroke-width="0.15"><path d="M 0 0 L 10 10"/></g></svg>';

test('bounded content detection',()=>{
  assert.equal(detectFormat(encode('  <svg/>')),'svg');
  assert.equal(detectFormat(encode('0\r\nSECTION\r\n2\r\nHEADER\r\n')),'dxf');
  assert.equal(detectFormat(encode('AutoCAD Binary DXF')),'dxf');
  assert.equal(detectFormat(encode('AC1015')),'dwg');
  assert.equal(detectFormat(encode(' '.repeat(4096)+'<svg>')),null);
  assert.equal(detectFormat(encode('document.dxf')),null);
});
test('all Lab routes require explicit authorisation; DWG unavailable',async()=>{
  assert.deepEqual(routesFor('svg','node'),[]);
  assert.deepEqual(routesFor('dxf','node'),[]);
  assert.deepEqual(routesFor('dwg','browser-worker',{includeLab:true}),[]);
  assert.deepEqual(routesFor('svg','unknown-runtime',{includeLab:true}),[]);
  assert.deepEqual(routesFor('dxf','node',{includeLab:true}).map(x=>x.id),['dxf-svg','dxf-inspect']);
  await assert.rejects(runOperation(req('svg-dxf',svg,{includeLab:false}),'node'),{code:'ROUTE_UNAVAILABLE'});
});
test('versioned conversion results, physical bounds and opt-in hashes',async()=>{
  const request=req('svg-dxf',svg,{checksum:true});
  const result=await runOperation(request,'node');
  validateResult(result,request,request.bytes.byteLength,'node');
  assert.equal(result.format,'dxf');
  assert.deepEqual(result.bounds,[2,37,8,43]);
  assert.equal(result.entityCount,1);
  assert.equal(result.record.validation.status,'unverified');
  assert.match(result.record.validation.checks[0],/readback matched/);
  assert.match(result.record.input.sha256,/^[a-f0-9]{64}$/);
  const reciprocal=await runOperation(req('dxf-svg',new TextDecoder().decode(result.output)),'node');
  assert.equal(reciprocal.preview,reciprocal.output);
  assert.equal(reciprocal.record.output.sha256,undefined);
  assert.equal(reciprocal.record.validation.checks.length,1);
  const inspectRequest=req('dxf-inspect',new TextDecoder().decode(result.output));
  const inspected=await runOperation(inspectRequest,'node');
  validateResult(inspected,inspectRequest,inspectRequest.bytes.byteLength,'node');
  assert.equal(inspected.preview,null);
  assert.equal(inspected.bounds,null);
  assert.equal(inspected.record.details.entityCounts.CIRCLE,1);
  assert.equal(inspected.record.details.version,'AC1015');
});
test('malformed requests, oversized inputs, wrong formats and cancellation fail closed',async()=>{
  await assert.rejects(runOperation({bytes:new ArrayBuffer(INPUT_LIMIT+1)},'node'),{code:'INPUT_SIZE'});
  for(const extra of [{schemaVersion:1},{checksum:1},{includeLab:'true'},{extra:true}])
    await assert.rejects(runOperation(req('svg-dxf',svg,extra),'node'),{code:'REQUEST_SCHEMA'});
  await assert.rejects(runOperation(req('svg-dxf','<svg onload="alert(1)"/>'),'node'),{category:'invalid-input',code:'SVG_ROOT'});
  await assert.rejects(runOperation(req('dxf-svg',svg),'node'),{code:'ROUTE_UNAVAILABLE'});
  const controller=new AbortController();controller.abort();
  await assert.rejects(runOperation(req('svg-dxf',svg),'node',{signal:controller.signal}),{code:'CANCELLED'});
});
test('result envelope rejects version, route, length, hash and preview mutations',async()=>{
  const request=req('svg-dxf',svg,{checksum:true});
  const result=await runOperation(request,'node');
  for(const mutate of [
    r=>r.schemaVersion=1,r=>r.record.operation='dxf-svg',r=>r.record.output.bytes++,
    r=>r.record.build.engine='other',r=>r.record.output.sha256='bad',r=>r.record.validation.status='verified',
    r=>r.preview=encode('<svg/>')
  ]){
    const copy=structuredClone(result);mutate(copy);
    assert.throws(()=>validateResult(copy,request,request.bytes.byteLength,'node'),/discarded/);
  }
});
test('failure records contain no output or source content',()=>{
  const request=req('svg-dxf',svg);
  const record=failureRecord(request,'node',new OperationError('cancelled','CANCELLED','Cancelled.'),{phase:'queue',elapsedMs:1});
  assert.equal(record.schemaVersion,RECORD_SCHEMA_VERSION);
  validateFailureRecord(record,request,request.bytes.byteLength,'node');
  for(const mutate of [r=>r.output={},r=>r.error.code='bad',r=>r.schemaVersion=2,r=>r.input.bytes++,r=>r.phase='unknown']){
    const copy=structuredClone(record);mutate(copy);
    assert.throws(()=>validateFailureRecord(copy,request,request.bytes.byteLength,'node'),{code:'FAILURE_SCHEMA'});
  }
  assert.equal(record.outcome,'failure');assert.equal(record.output,null);
  assert.equal(record.error.code,'CANCELLED');assert.equal(record.input.bytes,request.bytes.byteLength);
  assert.equal(record.validation.status,'failed');assert.ok(!JSON.stringify(record).includes('<svg'));
});
test('generated SVG strict attributes, namespaces, numeric grammar, scale and containment',()=>{
  checkDrawing(encode(drawing),1);
  checkDrawing(encode(drawing),1,{bounds:[0,-10,10,0],units:'mm'});
  assert.throws(()=>checkDrawing(encode(drawing.replace('L 10 10','L 9 9')),1,{bounds:[0,-10,10,0],units:'mm'}),/SVG_STRUCTURE/);
  for(const value of [
    drawing.replace('<svg ','<svg onload="alert(1)" '),
    drawing.replace('<g ','<g xmlns="urn:bad" '),
    drawing.replace('<path ','<path xmlns="urn:bad" '),
    drawing.replace('stroke="black"','stroke="url(https://example.test)"'),
    drawing.replace('12mm','12in'),
    drawing.replace('L 10 10','L 10'),
    drawing.replace('L 10 10','L 1e999 10'),
    drawing.replace('L 10 10','L 100 100'),
    drawing.replace('L 10 10','A 1 1 0 0 0 10 10'),
    drawing.replace('L 10 10','A 10 10 0 2 0 10 10'),
    drawing.replace('L 10 10','A 10 10 0 1 1 10 10'),
    drawing.replace('L 10 10','Z L 10 10'),
    drawing.replace('L 10 10','L 0 0'),
    drawing.replace('<path d="M 0 0 L 10 10"/>','<circle cx="1" cy="1" r="0"/>'),
    drawing.replace('<path d="M 0 0 L 10 10"/>','<circle cx="10" cy="10" r="5"/>'),
    drawing.replace('</g>','<script/></g>'),
    drawing+'<!--x-->'
  ]) assert.throws(()=>checkDrawing(encode(value),1),/SVG_STRUCTURE/,value);
  assert.throws(()=>checkDrawing(encode(drawing),2),/SVG_STRUCTURE/);
  assert.throws(()=>checkDrawing(encode(drawing),1,{bounds:[0,0,10,10],units:'in'}),/SVG_STRUCTURE/);
});
test('circular paths and closed polylines survive shared validators',async()=>{
  for(const [large,sweep,radius] of [[0,0,12.5],[0,1,12.5],[0,0,10],[0,1,10],[1,0,12.5],[1,1,12.5]]){
    const path='<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="80mm" viewBox="0 0 100 80"><path fill="none" stroke="black" d="M 30 40 A '+radius+' '+radius+' 0 '+large+' '+sweep+' 50 40"/></svg>';
    const r=await runOperation(req('svg-dxf',path),'node');
    assert.equal(r.entityCount,1);
  }
});

test('DXF output invariants reject changed geometry with same revision/units/count',async()=>{
  const r=await runOperation(req('svg-dxf',svg),'node');
  const text=new TextDecoder().decode(r.output);
  const report=r.record.details;
  assert.deepEqual(validateDxfOutput(r.output,report,1).bounds,[2,37,8,43]);
  for(const changed of [
    text.replace('40\n3\n','40\n300\n'),
    text.replace('40\n3\n','40\n1e999\n'),
    text.replace('40\n3\n','40\n0\n'),
    text.replace('20\n40\n','20\n100\n')
  ]){
    assert.notEqual(changed,text);
    assert.throws(()=>validateDxfOutput(encode(changed),report,1),{code:'DXF_READBACK'});
  }
});
test('declared build identities match actual Git source blobs',()=>{
  const cwd=fileURLToPath(new URL('.',import.meta.url));
  const hash=file=>'git-blob:'+execFileSync('git',['hash-object',file],{cwd,encoding:'utf8'}).trim();
  const defs=routesFor('dxf','node',{includeLab:true});
  assert.equal(defs[0].build.engine,hash('../dxf-svg/dxf-svg.mjs'));
  assert.equal(defs[0].build.validator,hash('svg-output.mjs'));
  assert.equal(defs[0].build.adapter,hash('operations.mjs'));
  assert.equal(defs[0].build.worker,hash('worker.mjs'));
  assert.equal(defs[0].build.ui,hash('app.mjs'));
  assert.equal(defs[1].build.engine,hash('dxf-inspect.mjs'));
  assert.equal(routesFor('svg','node',{includeLab:true})[0].build.engine,hash('../svg-dxf/svg-dxf.mjs'));
});

// Read the exact built-in UI fixture rather than maintaining a second copy.
test('built-in sample is compatible with the supported SVG reconstruction subset',async()=>{
  const app=readFileSync(new URL('./app.mjs',import.meta.url),'utf8');
  const sample=app.match(/^const SAMPLE_SVG='([^']+)';$/m)?.[1];
  assert.ok(sample,'sample fixture is missing');
  const request=req('svg-dxf',sample);
  const result=await runOperation(request,'node');
  validateResult(result,request,request.bytes.byteLength,'node');
  assert.equal(result.entityCount,4);
  assert.deepEqual(result.bounds,[5,5,115,75]);
  assert.equal(result.record.validation.status,'unverified');
});

test('batch ZIP bounds and collision-safe flat names',async()=>{
  const {makeZip}=await import('./zip.mjs');
  const blob=new Blob(['123456789']);
  const entry={name:'Drawing-converted.dxf',blob};
  await assert.rejects(makeZip([{...entry,name:'../drawing.dxf'}],1024),/ZIP entry/);
  await assert.rejects(makeZip([entry],8),/ZIP budget/);
  await assert.rejects(makeZip(Array(13).fill(entry),1024),/ZIP limits/);
  const zip=Buffer.from(await (await makeZip([entry,{...entry,name:'drawing-converted.dxf'}],1024)).arrayBuffer());
  const eocd=zip.length-22;
  assert.equal(zip.readUInt32LE(eocd),0x06054b50);
  assert.equal(zip.readUInt16LE(eocd+10),2);
  const offset=zip.readUInt32LE(eocd+16),n=zip.readUInt16LE(offset+28);
  assert.equal(zip.readUInt32LE(offset+16),0xcbf43926);
  assert.equal(zip.toString('ascii',offset+46,offset+46+n),entry.name);
  const next=offset+46+n;
  assert.equal(zip.toString('ascii',next+46,eocd),'drawing-converted (2).dxf');
});

test('raster preflight rejects oversized/malformed files and removes unneeded compressed metadata',async()=>{
  const {rasterInfo,rasterInputBlob}=await import('./raster.mjs');
  const sig=Buffer.from([137,80,78,71,13,10,26,10]);
  const chunk=(tag,bytes)=>{
    const out=Buffer.alloc(12+bytes.length);
    out.writeUInt32BE(bytes.length,0);out.write(tag,4);bytes.copy(out,8);return out;
  };
  const h=Buffer.alloc(13);h.writeUInt32BE(4);h.writeUInt32BE(2,4);h[8]=8;h[9]=6;
  const build=(...items)=>Buffer.concat([sig,chunk('IHDR',h),...items,chunk('IDAT',Buffer.from([1])),chunk('IEND',Buffer.alloc(0))]);
  const src=build(chunk('iCCP',Buffer.from('compressed profile')),chunk('zTXt',Buffer.from('compressed text')));
  const info=rasterInfo(src);
  assert.deepEqual(info,{format:'png',width:4,height:2,orientation:1,alpha:true});
  assert.deepEqual(Buffer.from(await (await rasterInputBlob(src,new Blob([src]),info)).arrayBuffer()),build());
  assert.throws(()=>rasterInfo(src.subarray(0,-2)),/malformed/);
  assert.throws(()=>rasterInfo(build(chunk('acTL',Buffer.alloc(8)))),/Animated/);
  h.writeUInt32BE(16384);assert.throws(()=>rasterInfo(build()),/13 megapixels/);
});
