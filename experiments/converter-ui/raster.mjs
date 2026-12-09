// SPDX-License-Identifier: GPL-3.0-or-later
// A bounded container preflight, not a pixel decoder.
export const RASTER_INPUT = 8*1024*1024;
export const RASTER_OUTPUT = 8*1024*1024;
export const PIXELS = 13_000_000;
export const SIDE = 4096;
export const MIME = Object.freeze({png:'image/png',jpeg:'image/jpeg',webp:'image/webp'});
const png=[137,80,78,71,13,10,26,10];
const tag=(b,p,n=4)=>String.fromCharCode(...b.subarray(p,p+n));
export function rasterGuess(b){
  if(png.every((c,i)=>b[i]===c))return 'png';
  if(b[0]===255&&b[1]===216&&b[2]===255)return 'jpeg';
  if(tag(b,0)==='RIFF'&&tag(b,8)==='WEBP')return 'webp';
  return null;
}
const fail=(message='The image is incomplete or malformed. Re-export the original and retry.')=>{throw Error(message);};
export function dimensions(w,h){
  if(!Number.isInteger(w)||!Number.isInteger(h)||w<1||h<1||w>SIDE||h>SIDE||w*h>PIXELS)
    fail('Image exceeds the preview limit: 4096 pixels per edge and 13 megapixels. Resize the original and retry.');
  return [w,h];
}
function exif(bytes,start,end){
  if(tag(bytes,start,6)==='Exif\0\0')start+=6;
  const len=end-start;
  if(len<8||len>65536)fail();
  const t=new DataView(bytes.buffer,bytes.byteOffset+start,len);
  const endian=t.getUint16(0),le=endian===0x4949;
  if((!le&&endian!==0x4d4d)||t.getUint16(2,le)!==42)fail();
  const base=t.getUint32(4,le);
  if(base<8||base+2>len)fail();
  const n=t.getUint16(base,le);
  if(n>512||base+2+n*12+4>len)fail();
  let value;
  for(let i=0;i<n;i++){
    const p=base+2+i*12;
    if(t.getUint16(p,le)!==274)continue;
    if(value!==undefined||t.getUint16(p+2,le)!==3||t.getUint32(p+4,le)!==1)fail();
    value=t.getUint16(p+8,le);
    if(value<1||value>8)fail();
  }
  return value??1;
}
export function rasterInfo(b){
  const f=rasterGuess(b),n=b.length;
  if(!f||n<16||n>RASTER_INPUT)fail();
  const d=new DataView(b.buffer,b.byteOffset,n);
  let w,h,o=1,alpha=false,exifSeen=false;
  if(f==='png'){
    let seenData=false,done=false;
    for(let p=8,count=0;p+12<=n&&count<4096;count++){
      const size=d.getUint32(p),id=tag(b,p+4),end=p+12+size;
      if(end>n||(!count&&id!=='IHDR'))fail();
      if(id==='IHDR'){
        if(count||size!==13)fail();
        w=d.getUint32(p+8);h=d.getUint32(p+12);
        dimensions(w,h);alpha=[4,6].includes(b[p+17]);
      }
      if(id==='acTL'||id==='fcTL'||id==='fdAT')fail('Animated PNG is outside this still-image preview.');
      if(id==='eXIf'&&exif(b,p+8,end-4)!==1)fail('Rotate and re-export this PNG before converting; embedded PNG rotation is not supported.');
      if(id==='tRNS')alpha=true;
      if(id==='IDAT')seenData=true;
      if(id==='IEND'){if(size||end!==n)fail();done=true;break;}
      p=end;
    }
    if(!seenData||!done)fail();
  }else if(f==='jpeg'){
    if(b[n-2]!==255||b[n-1]!==217)fail();
    let scan=false;
    for(let p=2,count=0;p+4<n&&count<4096;count++){
      if(b[p++]!==255)fail();
      while(b[p]===255&&p<n)p++;
      const m=b[p++];
      if(p+2>n)fail();
      const size=d.getUint16(p),end=p+size;
      if(size<2||end>n)fail();
      if(m===0xda){scan=true;break;}
      if(m===0xc0||m===0xc1||m===0xc2){
        if(w||size<8||b[p+2]!==8)fail();
        h=d.getUint16(p+3);w=d.getUint16(p+5);dimensions(w,h);
      }
      if(m===0xe1&&size>=8&&tag(b,p+2,6)==='Exif\0\0'){
        if(exifSeen)fail();exifSeen=true;o=exif(b,p+2,end);
      }
      p=end;
    }
    if(!scan||!w)fail('Unsupported JPEG frame or incomplete JPEG. Re-export as a standard still JPEG.');
  }else{
    if(d.getUint32(4,true)+8!==n)fail();
    let canvas,frame,p=12;
    for(let count=0;p+8<=n&&count<4096;count++){
      const id=tag(b,p),size=d.getUint32(p+4,true),a=p+8,end=a+size;
      if(end+(size&1)>n)fail();
      if(id==='ANIM'||id==='ANMF')fail('Animated WebP is outside this still-image preview.');
      if(id==='VP8X'){
        if(canvas||count||size!==10)fail();
        if(b[a]&2)fail('Animated WebP is outside this still-image preview.');
        const u24=i=>b[i]+256*b[i+1]+65536*b[i+2];
        canvas=dimensions(1+u24(a+4),1+u24(a+7));alpha=Boolean(b[a]&16);
      }
      if(id==='VP8 '){
        if(frame||size<10||b[a]&1||b[a+3]!==157||b[a+4]!==1||b[a+5]!==42)fail();
        frame=dimensions(d.getUint16(a+6,true)&16383,d.getUint16(a+8,true)&16383);
      }
      if(id==='VP8L'){
        if(frame||size<5||b[a]!==47)fail();
        const bits=d.getUint32(a+1,true);
        if(bits>>>29)fail();
        frame=dimensions(1+(bits&16383),1+((bits>>>14)&16383));alpha||=Boolean(bits&(1<<28));
      }
      if(id==='ALPH')alpha=true;
      if(id==='EXIF'&&exif(b,a,end)!==1)fail('Rotate and re-export this WebP before converting; embedded WebP rotation is not supported.');
      p=end+(size&1);
    }
    if(p!==n||!frame||canvas&&canvas.some((x,i)=>x!==frame[i]))fail();
    [w,h]=frame;
  }
  dimensions(w,h);
  return {format:f,width:o>=5?h:w,height:o>=5?w:h,orientation:o,alpha};
}

// Strip ancillary metadata whose decompression or parsing isn't needed to draw pixels.
// Keep image data, palette, transparency and uncompressed standard colour-space hints.
const ancillaryMetadata=new Set(['iCCP','zTXt','iTXt','tEXt','eXIf']);
export function rasterInputBlob(bytes,source,info){
  if(info.format!=='png')return source.slice(0,source.size,MIME[info.format]);
  const d=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),parts=[];
  let start=0;
  for(let p=8;p<bytes.length;){
    const end=p+12+d.getUint32(p),id=tag(bytes,p+4);
    if(ancillaryMetadata.has(id)){
      if(p>start)parts.push(source.slice(start,p));
      start=end;
    }
    p=end;
  }
  if(start<source.size)parts.push(source.slice(start));
  return new Blob(parts,{type:MIME.png});
}
