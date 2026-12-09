import assert from 'node:assert/strict';
import {test} from 'node:test';
import {inspectDxf,VERSIONS} from './dxf-inspect.mjs';
const enc=s=>new TextEncoder().encode(s);
const fixture=(version='AC1015',units='4',entities='0\nLINE\n10\n1\n20\n2\n0\nTEXT\n1\nsample\n')=>
  '0\nSECTION\n2\nHEADER\n'+(version===null?'':'9\n$ACADVER\n1\n'+version+'\n')+
  (units===null?'':'9\n$INSUNITS\n70\n'+units+'\n')+'0\nENDSEC\n0\nSECTION\n2\nENTITIES\n'+entities+'0\nENDSEC\n0\nEOF\n';
test('listed revisions, mm/in and top-level record summary',()=>{
  for(const version of VERSIONS){
    const r=inspectDxf(enc(fixture(version,'1')));
    assert.equal(r.version,version);assert.equal(r.units,'in');assert.equal(r.entityCount,2);
    assert.deepEqual({...r.entityCounts},{LINE:1,TEXT:1});assert.deepEqual(r.unknownTypes,['TEXT']);
  }
  assert.equal(inspectDxf(enc(fixture())).units,'mm');
});
test('unknown metadata explicit; empty ENTITIES valid metadata',()=>{
  const r=inspectDxf(enc(fixture(null,null,'')));
  assert.equal(r.version,null);assert.equal(r.units,null);assert.equal(r.entityCount,0);
  assert.equal(inspectDxf(enc(fixture('AC1015','6'))).units,null);
  assert.equal(inspectDxf(enc(fixture('AC1015','0'))).unitCode,0);
  const unknown=fixture().replace('0\nEOF\n','0\nSECTION\n2\nCUSTOM\n0\nENDSEC\n0\nEOF\n');
  assert.deepEqual(inspectDxf(enc(unknown)).unknownSections,['CUSTOM']);
});
test('malformed or unsupported ASCII envelopes reject',()=>{
  for(const [s,code] of [
    [fixture('AC1009'),'VERSION_UNSUPPORTED'],[fixture('wrong'),'INVALID_HEADER'],
    [fixture('AC1015','bad'),'INVALID_HEADER'],[fixture().replace('0\nEOF\n',''),'INVALID_EOF'],
    [fixture().replace('0\nENDSEC\n0\nEOF','0\nEOF'),'TRUNCATED_SECTION'],
    [fixture()+'5\n','INVALID_GROUP_PAIRS'],[fixture().replace('10\n1','9999\n1'),'INVALID_GROUP_CODE'],
    [fixture().replace('0\nLINE\n',''),'INVALID_ENTITY_RECORD'],
    [fixture().replace('9\n$INSUNITS','9\n$ACADVER\n1\nAC1015\n9\n$INSUNITS'),'INVALID_HEADER'],
    ['AutoCAD Binary DXF\0','ASCII_ONLY']
  ])assert.throws(()=>inspectDxf(enc(s)),{message:code});
});
test('record and input budgets reject',()=>{
  assert.throws(()=>inspectDxf(enc(fixture('AC1015','4','0\nLINE\n'.repeat(10001)))),/ENTITY_LIMIT/);
  assert.throws(()=>inspectDxf(new Uint8Array(2097153)),/INPUT_SIZE/);
});
