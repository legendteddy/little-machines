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
