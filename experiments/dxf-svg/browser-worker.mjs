import {dxfToSvg} from './dxf-svg.mjs';
self.onmessage=({data})=>{
  try { self.postMessage(dxfToSvg(new Uint8Array(data))); }
  catch(error) { self.postMessage({error:String(error.message)}); }
};
self.postMessage({ready:true});
