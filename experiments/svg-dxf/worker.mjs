import {svgToDxf} from './svg-dxf.mjs';
self.onmessage=({data})=>{
  try{self.postMessage(svgToDxf(new Uint8Array(data)));}
  catch(e){self.postMessage({error:String(e.message)});}
};
self.postMessage({ready:true});
