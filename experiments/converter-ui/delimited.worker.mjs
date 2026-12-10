// SPDX-License-Identifier: GPL-3.0-or-later
import {decode,detect,convert} from './delimited.mjs';
self.onmessage=({data:r})=>{
  try{
    const input=new Uint8Array(r.bytes);
    if(r.kind==='inspect'){
      const at=performance.now();
      const {text,bom}=decode(input);
      self.postMessage({kind:'inspected',...detect(text),bom,inspectMs:performance.now()-at});
    }else if(r.kind==='convert'){
      const {bytes,summary,bom,timings}=convert(input,r.source,r.target,stage=>self.postMessage({kind:'progress',stage}));
      self.postMessage({kind:'converted',bytes:bytes.buffer,summary,bom,format:r.target,timings},[bytes.buffer]);
    }else throw Error('Unknown delimited operation.');
  }catch(error){self.postMessage({kind:'error',error:error instanceof Error?error.message:'Delimited processing failed.'});}
};
