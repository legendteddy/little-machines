// SPDX-License-Identifier: GPL-3.0-or-later
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {makeWorkbook, XLSX_MIME} from './xlsx.mjs';
import {makeWorkbookZip,makeZip} from './zip.mjs';
test('bounded workbook has ZIP identity, fixed Data sheet and literal inline cells',async()=>{
  const rows=[['0007','=1+2','中文','A < B & C',' \r\n ',''],['only text']];
  const b=await makeWorkbook(rows,{rows:2,columns:6,cells:7});
  assert.equal(b.type,XLSX_MIME);
  const raw=new Uint8Array(await b.arrayBuffer());
  assert.deepEqual([...raw.subarray(0,4)],[0x50,0x4b,3,4]);
  const xml=new TextDecoder().decode(raw);
  assert.match(xml,/<sheet name="Data"/);
  assert.match(xml,/<dimension ref="A1:F2"/);
  assert.match(xml,/<c r="A1" t="inlineStr"><is><t xml:space="preserve">0007/);
  assert.match(xml,/<c r="B1" t="inlineStr"><is><t xml:space="preserve">=1\+2/);
  assert.match(xml,/A &lt; B &amp; C/);
  assert.match(xml,/ &#13;\n /);
  assert.match(xml,/<c r="F1" t="inlineStr"><is><t xml:space="preserve"><\/t>/);
  assert.doesNotMatch(xml,/<f[ >]|TargetMode="External"/);
  assert.ok((await makeZip([{name:'test.xlsx',blob:b}],1024*100)).size>b.size);
});
test('empty datasets pass; zero-field rows and unsafe or oversized text fail',async()=>{
  assert.ok((await makeWorkbook([],{rows:0,columns:0,cells:0})).size>0);
  await assert.rejects(makeWorkbook([[]],{rows:1,columns:0,cells:0}),/Zero-field/);
  for(const [value,error] of [['x'.repeat(32768),/32,767/],['\n'.repeat(254),/253/],['\u0001',/XML/],['\ufffe',/XML/],['\ud800',/Unicode/],['_x0041_',/escape/]]){
    await assert.rejects(makeWorkbook([[value]],{rows:1,columns:1,cells:1}),error);
  }
  await assert.rejects(makeWorkbook([['text']],{rows:1,columns:2,cells:2}),/counts/);
});
test('fixed workbook ZIP does not accept arbitrary part names or excessive bytes',async()=>{
  await assert.rejects(makeWorkbookZip([new Blob(['a'])],1024),/ZIP limits/);
  await assert.rejects(makeWorkbookZip(Array(5).fill(new Blob(['a'.repeat(25)])),100),/ZIP budget/);
  await assert.rejects(makeZip([{name:'../workbook.xlsx',blob:new Blob(['1'])}],1024),/ZIP entry/);
});
