// SPDX-License-Identifier: GPL-3.0-or-later
// Asset-only worker; never accepts document data. Processing worker retains connect-src none.
export function loadEngine(operation,signal){
  return new Promise((resolve,reject)=>{
    if(signal?.aborted){reject(Error('CANCELLED'));return;}
    const worker=new Worker(new URL('./asset-loader.worker.mjs',import.meta.url),{type:'module'});
    const finish=(error,value)=>{
      worker.terminate();signal?.removeEventListener('abort',abort);
      if(error)reject(Error(error));else resolve(value);
    };
    const abort=()=>finish('CANCELLED');
    signal?.addEventListener('abort',abort,{once:true});
    worker.onerror=()=>finish('ENGINE_ASSET');
    worker.onmessageerror=()=>finish('ENGINE_ASSET');
    worker.onmessage=({data})=>data?.bytes instanceof ArrayBuffer?finish(null,data.bytes):finish('ENGINE_ASSET');
    worker.postMessage(operation);
  });
}
