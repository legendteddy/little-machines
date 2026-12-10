// SPDX-License-Identifier: GPL-3.0-or-later
// Minimal OOXML writer, not a workbook reader, evaluator or OOXML templating system.
import {makeWorkbookZip} from './zip.mjs';
import {LIMITS} from './delimited.mjs';

export const XLSX_MIME='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
const xml='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
const schema='http://schemas.openxmlformats.org';
const ss=schema+'/spreadsheetml/2006/main';
const rel=schema+'/officeDocument/2006/relationships';
const pack=schema+'/package/2006';
const workbook=xml+'<workbook xmlns="'+ss+'" xmlns:r="'+rel+'"><sheets><sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>';
const relationships=(kind,target)=>xml+'<Relationships xmlns="'+pack+'/relationships"><Relationship Id="rId1" Type="'+rel+'/'+kind+'" Target="'+target+'"/></Relationships>';
const types=xml+'<Types xmlns="'+pack+'/content-types">'+
  '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'+
  '<Default Extension="xml" ContentType="application/xml"/>'+
  '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+
  '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>';
const baseParts=[types,relationships('officeDocument','xl/workbook.xml'),workbook,relationships('worksheet','worksheets/sheet1.xml')].map(x=>new Blob([x]));
const encoder=new TextEncoder();
const escapes={'&':'&amp;','<':'&lt;','>':'&gt;','\r':'&#13;'};
const sizeError='Workbook exceeds the 4 MiB .xlsx archive limit. Split the input into smaller exports.';
function column(index){
  let name='';
  for(;index>0;index=Math.floor((index-1)/26))name=String.fromCharCode(65+(index-1)%26)+name;
  return name;
}
function literal(value,row,col){
  const at='Row '+row+', cell '+column(col)+': ';
  if(typeof value!=='string')throw Error(at+'Only literal text cells are supported.');
  if(value.length>32767)throw Error(at+'XLSX accepts at most 32,767 UTF-16 code units per cell.');
  if(value.includes('\n')&&(value.match(/\n/g)?.length??0)>253)throw Error(at+'XLSX accepts at most 253 line feeds per cell.');
  if(/[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]/u.test(value))throw Error(at+'The text contains an XML-invalid character.');
  if(/[\ud800-\udfff]/u.test(value))throw Error(at+'Invalid Unicode surrogate.');
  // Reject reserved escape-like text rather than leaving Office and other readers to disagree.
  if(/_x[0-9a-f]{4}_/i.test(value))throw Error(at+'Reserved OOXML escape-like text is not supported.');
  return value.replace(/[&<>\r]/g,x=>escapes[x]);
}
export async function makeWorkbook(iterable,summary){
  if(!Number.isInteger(summary.rows)||summary.rows<0||summary.rows>LIMITS.rows||
     !Number.isInteger(summary.columns)||summary.columns<0||summary.columns>LIMITS.columns||
     !Number.isInteger(summary.cells)||summary.cells<0||summary.cells>LIMITS.cells)throw Error('Invalid worksheet bounds.');
  const dim=summary.rows&&summary.columns?'A1:'+column(summary.columns)+summary.rows:'A1';
  const opening=xml+'<worksheet xmlns="'+ss+'"><dimension ref="'+(dim==='A1:A1'?'A1':dim)+'"/><sheetData>';
  const ending='</sheetData></worksheet>';
  const chunks=[encoder.encode(opening)];
  let output=chunks[0].byteLength+ending.length, rows=0, maxCols=0, cells=0;
  for(const row of iterable){
    rows++;
    if(!row.length)throw Error('Zero-field record at row '+rows+'. Remove the blank record or use an explicit empty text field before exporting XLSX.');
    if(rows>summary.rows||row.length>summary.columns||(cells+=row.length)>summary.cells)throw Error('Worksheet counts differ from the source.');
    maxCols=Math.max(maxCols,row.length);
    chunks.push(encoder.encode('<row r="'+rows+'">'));
    output+=chunks.at(-1).byteLength+6;
    for(const [i,value] of row.entries()){
      const address=column(i+1)+rows;
      const chunk=encoder.encode('<c r="'+address+'" t="inlineStr"><is><t xml:space="preserve">'+literal(value,rows,i+1)+'</t></is></c>');
      if((output+=chunk.byteLength)>LIMITS.output)throw Error(sizeError);
      chunks.push(chunk);
    }
    chunks.push('</row>');
  }
  if(rows!==summary.rows||maxCols!==summary.columns||cells!==summary.cells)throw Error('Worksheet counts differ from the source.');
  let zip;
  try{zip=await makeWorkbookZip([...baseParts,new Blob([...chunks,ending])],LIMITS.output);}
  catch(e){if(e.message==='ZIP budget')throw Error(sizeError);throw e;}
  if(zip.size>LIMITS.output)throw Error(sizeError);
  return zip.slice(0,zip.size,XLSX_MIME);
}
