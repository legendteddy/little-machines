import createModule from '/engine.mjs';
try {
 const mod=await createModule();
 let used=false;
 self.onmessage=({data})=>{
  try {
   if(used)throw Error('Single-use worker');
   used=true;
   if (!(data instanceof ArrayBuffer)||data.byteLength<6||data.byteLength>2097152) throw Error('Input bounds');
   const bytes=new Uint8Array(data);
   if(!/^AC10[0-9]{2}$/.test(new TextDecoder().decode(bytes.subarray(0,6))))throw Error('Signature');
   mod.FS.writeFile('/input.dwg',bytes);
   self.postMessage({kind:'started'});
   const status=mod._lm_dwg_to_dxf();
   if(status!==0){self.postMessage({kind:'failed',status});return;}
   const output=Uint8Array.from(mod.FS.readFile('/output.dxf'));
   self.postMessage({kind:'converted',output},[output.buffer]);
  }catch(e){self.postMessage({kind:'failed',message:String(e)});}
 };
 self.postMessage({kind:'ready'});
}catch(e){self.postMessage({kind:'init-failed',message:String(e)});}
