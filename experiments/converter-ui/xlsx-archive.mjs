// SPDX-License-Identifier: GPL-3.0-or-later
// Small OPC archive reader. Inspect the directory before inflating any entry.
export const BOOK_LIMITS=Object.freeze({input:4*1024*1024,expanded:24*1024*1024,part:8*1024*1024,entries:128,sheets:32,nodes:750000,depth:32});
const {input,expanded,part,entries}=BOOK_LIMITS;
const fail=message=>{throw Error(message);};
const crcTable=Uint32Array.from({length:256},(_,i)=>{
  for(let j=0;j<8;j++) i=(i>>>1)^(i&1?0xedb88320:0);
  return i;
});
function crc32(bytes){
  let c=0xffffffff;
  for(const b of bytes)c=(c>>>8)^crcTable[(c^b)&255];
  return (c^0xffffffff)>>>0;
}
export const safePart=name=>/^[a-zA-Z0-9_./\[\]-]+$/.test(name)&&
  name.split('/').every(x=>x&&x!=='.'&&x!=='..');
export function openBookArchive(bytes){
  if(!(bytes instanceof Uint8Array)||bytes.length<22||bytes.length>input)
    fail('Choose an XLSX workbook up to 4 MiB.');
  const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
  const u=(p,n=4)=>{
    if(p<0||p+n>bytes.length)fail('Truncated XLSX archive.');
    return n===4?v.getUint32(p,true):v.getUint16(p,true);
  };
  const nameAt=(p,n)=>{
    if(!n||n>240||p+n>bytes.length)fail('Invalid XLSX part name.');
    const name=String.fromCharCode(...bytes.subarray(p,p+n));
    if(!safePart(name))fail('Unsupported XLSX archive path.');
    return name;
  };
  let end=bytes.length-22;
  while(end>=Math.max(0,bytes.length-65557)&&(u(end)!==0x06054b50||end+22+u(end+20,2)!==bytes.length))end--;
  if(end<Math.max(0,bytes.length-65557))fail('Not a supported XLSX ZIP container.');
  const count=u(end+10,2),start=u(end+16);
  if(u(end+4,2)||u(end+6,2)||u(end+8,2)!==count||count<1||count>entries||start+u(end+12)!==end)
    fail('Invalid, split or oversized XLSX ZIP directory.');
  const parts=new Map(),unique=new Set(),ranges=[];
  let p=start,total=0;
  for(let i=0;i<count;i++){
    if(p+46>end||u(p)!==0x02014b50||u(p+34,2))fail('Invalid XLSX ZIP entry.');
    const flags=u(p+8,2),method=u(p+10,2),crc=u(p+16),packed=u(p+20),size=u(p+24),
      n=u(p+28,2),e=u(p+30,2),c=u(p+32,2),local=u(p+42),name=nameAt(p+46,n);
    p+=46+n+e+c;
    if(p>end||unique.has(name.toLowerCase())||/vbaproject|^xl\/externallinks\/|^xl\/embeddings\/|^xl\/activex\//i.test(name))
      fail('Duplicate or unsupported XLSX part.');
    unique.add(name.toLowerCase());
    if((flags&~0x080e)||![0,8].includes(method)||(method===0&&packed!==size))
      fail('Encrypted or unsupported XLSX ZIP entry.');
    if(size>part||(total+=size)>expanded)fail('XLSX expanded-size limit exceeded.');
    if(local+30>start||u(local)!==0x04034b50||u(local+6,2)!==flags||u(local+8,2)!==method)
      fail('XLSX ZIP headers disagree.');
    const ln=u(local+26,2),offset=local+30+ln+u(local+28,2);
    let limit=offset+packed;
    if(limit>start||nameAt(local+30,ln)!==name)fail('Invalid XLSX entry boundaries.');
    if(flags&8){
      if(limit+12>start)fail('Truncated XLSX ZIP descriptor.');
      if(u(limit)===0x08074b50)limit+=4;
      if(limit+12>start||u(limit)!==crc||u(limit+4)!==packed||u(limit+8)!==size)fail('Invalid XLSX ZIP descriptor.');
      limit+=12;
    }else if(u(local+14)!==crc||u(local+18)!==packed||u(local+22)!==size)fail('XLSX ZIP sizes or checksum disagree.');
    ranges.push([local,limit]);
    parts.set(name,{method,crc,offset,packed,size});
  }
  if(p!==end)fail('Invalid XLSX ZIP directory length.');
  ranges.sort((a,b)=>a[0]-b[0]);
  if(ranges[0][0]!==0||ranges.at(-1)[1]!==start||ranges.some(([begin],i)=>i&&begin!==ranges[i-1][1]))
    fail('Unexpected gaps or overlapping XLSX entries.');
  return {names:[...parts.keys()],async read(name){
    const entry=parts.get(name);
    if(!entry)fail('A required XLSX part is missing.');
    const {method,crc,offset,packed,size}=entry;
    let out=bytes.subarray(offset,offset+packed);
    if(method===8){
      let stream;
      try{stream=new DecompressionStream('deflate-raw');}
      catch{fail('This browser cannot read compressed XLSX files.');}
      const reader=new Blob([out]).stream().pipeThrough(stream).getReader();
      out=new Uint8Array(size);
      let i=0;
      try{
        for(;;){
          const {done,value}=await reader.read();
          if(done)break;
          if(i+value.length>size){void reader.cancel().catch(()=>{});fail('XLSX entry exceeds its declared expansion.');}
          out.set(value,i);i+=value.length;
        }
      }finally{reader.releaseLock();}
      if(i!==size)fail('XLSX expanded size does not match the archive.');
    }
    if(crc32(out)!==crc)fail('XLSX part checksum failed.');
    return out;
  }};
}
