// SPDX-License-Identifier: GPL-3.0-or-later
// Bounded ZIP32 STORE: no dependencies, compression, paths, or filesystem access.
const table=Uint32Array.from({length:256},(_,i)=>{
  let c=i;
  for(let bit=0;bit<8;bit++)c=(c>>>1)^((c&1)?0xedb88320:0);
  return c;
});
function crc32(bytes){
  let crc=0xffffffff;
  for(const byte of bytes)crc=(crc>>>8)^table[(crc^byte)&255];
  return (crc^0xffffffff)>>>0;
}
function header(length,build){
  const bytes=new Uint8Array(length),v=new DataView(bytes.buffer);
  build((p,n)=>v.setUint16(p,n,true),(p,n)=>v.setUint32(p,n,true));
  return bytes;
}
const workbookParts=Object.freeze(['[Content_Types].xml','_rels/.rels','xl/workbook.xml','xl/_rels/workbook.xml.rels','xl/worksheets/sheet1.xml']);
export async function makeWorkbookZip(parts,budget){
  if(!Array.isArray(parts)||parts.length!==workbookParts.length)throw Error('ZIP limits');
  return zipStore(workbookParts.map((name,i)=>({name,blob:parts[i]})),budget,true);
}
export function makeZip(entries,budget){return zipStore(entries,budget,false);}
async function zipStore(entries,budget,workbook){
  const limit=Math.min(budget,24*1024*1024);
  if(!Number.isSafeInteger(limit)||limit<=0||entries.length<1||entries.length>12)throw Error('ZIP limits');
  let payload=0;
  for(const {name,blob} of entries){
    if(!(blob instanceof Blob)||(!blob.size&&(workbook||!/\.(csv|tsv)$/i.test(name)))||
       (!workbook&&!/^[- a-z0-9_.]{1,130}\.(dxf|svg|dwg|json|png|jpe?g|webp|csv|tsv|xlsx)$/i.test(name)))throw Error('ZIP entry');
    payload+=blob.size;
  }
  if(payload>limit)throw Error('ZIP budget');
  const used=new Set(),local=[],central=[],encoder=new TextEncoder();
  let offset=0,centralSize=0;
  for(const {name,blob} of entries){
    const dot=name.lastIndexOf('.');
    let unique=name;
    for(let i=2;used.has(unique.toLowerCase());i++)unique=name.slice(0,dot)+' ('+i+')'+name.slice(dot);
    used.add(unique.toLowerCase());
    const file=encoder.encode(unique),crc=crc32(new Uint8Array(await blob.arrayBuffer()));
    const localHeader=header(30,(s,l)=>{
      l(0,0x04034b50);s(4,20);s(12,33);l(14,crc);
      l(18,blob.size);l(22,blob.size);s(26,file.length);
    });
    const centralHeader=header(46,(s,l)=>{
      l(0,0x02014b50);s(4,20);s(6,20);s(14,33);l(16,crc);
      l(20,blob.size);l(24,blob.size);s(28,file.length);l(42,offset);
    });
    local.push(localHeader,file,blob);
    central.push(centralHeader,file);
    offset+=localHeader.length+file.length+blob.size;
    centralSize+=centralHeader.length+file.length;
  }
  const end=header(22,(s,l)=>{
    l(0,0x06054b50);s(8,entries.length);s(10,entries.length);l(12,centralSize);l(16,offset);
  });
  if(workbook&&offset+centralSize+end.length>limit)throw Error('ZIP budget');
  return new Blob([...local,...central,end],{type:'application/zip'});
}
