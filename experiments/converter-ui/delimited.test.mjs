// SPDX-License-Identifier: GPL-3.0-or-later
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {decode, records, inspect, convert, detect, LIMITS} from './delimited.mjs';
const enc=new TextEncoder();
const bytes=s=>enc.encode(s);
const rows=(s,f)=>[...records(s,f)];
test('record grammar preserves blank records, empty fields, quoting and all cell text',()=>{
  assert.deepEqual(rows('a,,"c,c"\r\n\r\n""\n0,001,  ,12345678901234567890\n"中\r\n文","a""b",','csv'),
    [['a','','c,c'],[],[''],['0','001','  ','12345678901234567890'],['中\r\n文','a"b','']]);
  assert.deepEqual(rows('','tsv'),[]);
  assert.deepEqual(rows('a\t\t\n','tsv'),[['a','','']]);
});
test('detect without filename hints, flag both plausible separators and single-column data',()=>{
  assert.equal(detect('a,b\nc,d\n').format,'csv');
  assert.equal(detect('a\tb\na\tb\n').format,'tsv');
  assert.equal(detect('a,b\tc\n').format,null);
  assert.equal(detect('hello\nworld\n').format,null);
  assert.equal(detect('"a,b"\n').format,null);
});
test('strict encoding and quoting, never repair',()=>{
  assert.deepEqual(decode(bytes('\uFEFFone')), {text:'one',bom:true});
  assert.throws(()=>decode(Uint8Array.from([0xc3,0x28])),/UTF-8/);
  for(const s of ['"unclosed','"text" tail','a"b','a\rb','a\0,b'])assert.throws(()=>rows(s,'csv'));
});
test('convert actual semantics and report ragged and formula-like cells',()=>{
  const s='001,="\n';
  assert.throws(()=>convert(bytes(s),'csv','tsv'));
  const raw=bytes('\uFEFF001, =2,"中\t文"\r\n\r\n""\n"tab\t","a""b"');
  const r=convert(raw,'csv','tsv');
  const converted=decode(r.bytes);
  assert.deepEqual(rows(converted.text,'tsv'),rows(decode(raw).text,'csv'));
  assert.equal(converted.bom,false);
  assert.equal(r.summary.ragged,true);
  assert.equal(r.summary.risky,1);
  assert.equal(r.summary.rows,4);
  assert.deepEqual(rows(decode(convert(r.bytes,'tsv','csv').bytes).text,'csv'),rows(decode(raw).text,'csv'));
});
test('resource limits fail closed and preview is smaller than field limits',()=>{
  assert.throws(()=>decode(new Uint8Array(LIMITS.input+1)),/2 MiB/);
  assert.throws(()=>inspect('x'.repeat(LIMITS.field+1),'csv'),/field/);
  assert.throws(()=>inspect(','.repeat(LIMITS.columns),'csv'),/256 fields/);
  assert.throws(()=>inspect('x\n'.repeat(LIMITS.rows+1),'csv'),/50,000 records/);
  assert.throws(()=>inspect('x,'.repeat(250)+'x\n' + ('x,'.repeat(250)+'x\n').repeat(1000),'csv'),/250,000 cells/);
  assert.equal(inspect('中'.repeat(1000),'csv').preview[0][0].length,121);
  assert.equal(inspect('1\n'.repeat(49),'csv').preview.length,12);
});

test('bounded archives accept delimited output and only table files may be empty',async()=>{
  const {makeZip}=await import('./zip.mjs');
  const zip=await makeZip([{name:'table.csv',blob:new Blob(['001\r\n'])},{name:'empty.tsv',blob:new Blob([])}],1024);
  const b=new Uint8Array(await zip.arrayBuffer());
  assert.deepEqual([...b.subarray(0,4)],[80,75,3,4]);
  assert.equal(new DataView(b.buffer).getUint16(b.length-12,true),2);
  await assert.rejects(makeZip([{name:'empty.svg',blob:new Blob([])}],1024),/ZIP entry/);
  await assert.rejects(makeZip([{name:'..\\escape.tsv',blob:new Blob([])}],1024),/ZIP entry/);
});
test('literal leading BOM-like cell text is not confused with a byte order mark',()=>{
  const r=convert(bytes('"\uFEFFliteral",2\n'),'csv','tsv');
  assert.equal(decode(r.bytes).bom,false);
  assert.deepEqual(rows(decode(r.bytes).text,'tsv'),[['\uFEFFliteral','2']]);
});

test('tabular JSON retains empty records, duplicate headers and all Unicode text',()=>{
  const raw=bytes('\uFEFFhead,head,""\r\n\r\n""\r\n0007,12345678901234567890,"null"\r\n"中文\r\n𠀀"," true ",=2\r\n');
  const want=rows(decode(raw).text,'csv');
  const json=convert(raw,'csv','json');
  assert.deepEqual(JSON.parse(decode(json.bytes).text),want);
  assert.deepEqual(rows(decode(convert(json.bytes,'json','tsv').bytes).text,'tsv'),want);
  assert.deepEqual(rows(' [[],[""],["a","b"]] ','json'),[[],[''],['a','b']]);
  assert.equal(detect('[[ "a","b" ]]',true).format,'json');
});
test('tabular JSON fails closed before constructing objects or reading unsafe value types',()=>{
  for(const s of ['{"a":1,"a":2}','[{"__proto__":"text"}]','[[null]]','[[true]]','[[900719925474099312345]]',
    '[[["a"]]]','["a"]','[[{}]]','[["x",]]','[[],]','[["\\uD800"]]','[["\\uDC00"]]','[["\\u0000"]]','[]true',
    '[["x\u0001y"]]']){
    assert.throws(()=>rows(s,'json'),s);
  }
  assert.deepEqual(rows('[["__proto__","constructor","prototype","12","null","false","\\uD840\\uDC00"]]','json'),
    [['__proto__','constructor','prototype','12','null','false','𠀀']]);
  assert.equal({}.polluted,undefined);
});
test('tabular JSON has strict field and output budgets and stage checkpoints',()=>{
  const s=JSON.stringify([['中'.repeat(LIMITS.field+1)]]);
  assert.throws(()=>rows(s,'json'),/65,536/);
  assert.throws(()=>rows(Array(12000).fill('[').join('')+'0'+']'.repeat(12000),'json'),/strings/);
  const raw=bytes(('x,'+'\u0001'.repeat(60000)+'\n').repeat(30));
  assert.throws(()=>convert(raw,'csv','json'),/4 MiB/);
  const stages=[];
  assert.deepEqual(JSON.parse(decode(convert(bytes(''), 'tsv','json',x=>stages.push(x)).bytes).text),[]);
  assert.deepEqual(stages,['parsing','serialising']);
});
