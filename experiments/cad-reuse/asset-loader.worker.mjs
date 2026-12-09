// SPDX-License-Identifier: GPL-3.0-or-later
import {assets} from './dist/availability.mjs';
const routes=Object.freeze({'dxf-ascii':'craft','dxf-binary':'craft','dwg-dxf-experimental':'acadrust','dxf-dwg-experimental':'acadrust'});
self.onmessage=async({data})=>{
  try{
    if(typeof data!=='string'||!Object.hasOwn(routes,data))throw Error('ROUTE');
    const name=routes[data],expected=assets[name]?.bytes;
    if(!Number.isSafeInteger(expected)||expected<1||expected>8*1024*1024)throw Error('SIZE');
    const response=await fetch(new URL('./dist/'+name+'_bg.wasm',import.meta.url),{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer'});
    if(!response.ok||response.headers.get('content-type')?.split(';')[0]!=='application/wasm'||!response.body)throw Error('ASSET');
    const reader=response.body.getReader(),bytes=new Uint8Array(expected);let pos=0;
    while(true){const {done,value}=await reader.read();if(done)break;
      if(pos+value.length>expected){await reader.cancel();throw Error('SIZE');}
      bytes.set(value,pos);pos+=value.length;
    }
    if(pos!==expected)throw Error('SIZE');
    self.postMessage({bytes:bytes.buffer},[bytes.buffer]);
  }catch{self.postMessage({error:'ENGINE_ASSET'});}
  self.close();
};
