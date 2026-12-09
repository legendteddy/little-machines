// SPDX-License-Identifier: GPL-3.0-or-later
import {MIME,RASTER_OUTPUT,dimensions,rasterInfo,rasterInputBlob} from './raster.mjs';
async function encode(canvas,target,quality){
  if(!Object.hasOwn(MIME,target))throw Error('Choose PNG, JPEG or WebP.');
  const blob=await canvas.convertToBlob({type:MIME[target],...(target==='png'?{}:{quality})});
  if(blob.type!==MIME[target])throw Error('This browser cannot export '+target.toUpperCase()+'. Choose an available format.');
  return blob;
}
self.onmessage=async ({data:r})=>{
  let bitmap,readback,canvas;
  try{
    if(typeof OffscreenCanvas!=='function'||typeof createImageBitmap!=='function')
      throw Error('This browser lacks worker image decoding or encoding. Try an updated browser.');
    if(r.kind==='probe'){
      canvas=new OffscreenCanvas(1,1);canvas.getContext('2d').fillRect(0,0,1,1);
      const supported=[];
      for(const target of Object.keys(MIME)){
        try{const b=await encode(canvas,target,.85);const info=rasterInfo(new Uint8Array(await b.arrayBuffer()));if(info.format===target)supported.push(target);}catch{}
      }
      self.postMessage({supported});return;
    }
    const source=new Uint8Array(r.bytes);
    const info=rasterInfo(source);
    const [w,h]=dimensions(r.width,r.height);
    if(!Number.isInteger(r.quality)||r.quality<1||r.quality>100||!['white','black'].includes(r.background))throw Error('Check the image settings.');
    const input=rasterInputBlob(source,new Blob([source]),info);
    try{bitmap=await createImageBitmap(input,{imageOrientation:'from-image'});}
    catch{throw Error('This browser could not decode the image. Re-export the original as a supported still image.');}
    if(bitmap.width!==info.width||bitmap.height!==info.height)throw Error('The browser did not decode the expected EXIF orientation or dimensions. Rotate and re-export the original.');
    canvas=new OffscreenCanvas(w,h);const ctx=canvas.getContext('2d',{alpha:r.target!=='jpeg',colorSpace:'srgb'});
    if(!ctx)throw Error('Image processing is unavailable in this browser.');
    if(r.target==='jpeg'){ctx.fillStyle=r.background;ctx.fillRect(0,0,w,h);}
    ctx.imageSmoothingQuality='high';ctx.drawImage(bitmap,0,0,w,h);bitmap.close();bitmap=null;
    const blob=await encode(canvas,r.target,r.quality/100);
    canvas.width=1;canvas.height=1;
    if(!blob.size||blob.size>RASTER_OUTPUT)throw Error('Output exceeds 8 MiB. Resize the image or lower the quality and retry.');
    const bytes=await blob.arrayBuffer();
    const result=rasterInfo(new Uint8Array(bytes));
    if(result.format!==r.target||result.width!==w||result.height!==h||result.orientation!==1)
      throw Error('Output signature or dimensions do not match. No download was created.');
    try{readback=await createImageBitmap(blob);}
    catch{throw Error('The encoded file could not be independently decoded. No download was created.');}
    if(readback.width!==w||readback.height!==h)throw Error('Decoded output dimensions do not match.');
    self.postMessage({bytes,format:r.target,width:w,height:h},[bytes]);
  }catch(error){self.postMessage({error:error instanceof Error?error.message:'Image conversion failed.'});}
  finally{bitmap?.close();readback?.close();if(canvas){canvas.width=1;canvas.height=1;}}
};
