// SPDX-License-Identifier: GPL-3.0-or-later
import init,{browser_convert} from './engine.js';
await init();
self.postMessage({kind:'ready'});
self.onmessage=({data})=>{
  self.postMessage({kind:'started'});
  try {
    const r=browser_convert(data.mode,new Uint8Array(data.bytes));
    try {
      const bytes=r.take_bytes(), notes=r.diagnostics(), summary=r.summary();
      self.postMessage({kind:'converted',bytes,notes,summary},[bytes.buffer]);
    }finally{r.free();}
  }catch(e){self.postMessage({kind:'failed',error:String(e).slice(0,4096)});}
};
