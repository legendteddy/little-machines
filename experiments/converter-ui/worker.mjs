import {dxfToSvg} from '../dxf-svg/dxf-svg.mjs';
import {svgToDxf} from '../svg-dxf/svg-dxf.mjs';
self.onmessage=async({data})=>{
 try{
  if(!['dxf-svg','svg-dxf'].includes(data.operation))throw Error('OPERATION');
  const input=new Uint8Array(data.bytes);
  const hash=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join('');
  const start=performance.now();
  const converted=data.operation==='dxf-svg'?dxfToSvg(input):svgToDxf(input);
  const output=new TextEncoder().encode(converted.svg??converted.dxf);
  const record={schemaVersion:1,operation:data.operation,implementation:'lab-ui-1',input:{bytes:input.length,sha256:await hash(input)},output:{bytes:output.length,sha256:await hash(output)},elapsedMs:performance.now()-start,validation:{status:'unverified',independentChecks:'not-run'},details:converted.report};
  self.postMessage({output,record},[output.buffer]);
 }catch(e){self.postMessage({error:String(e.message)});}
};
