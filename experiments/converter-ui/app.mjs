const $=id=>document.getElementById(id);
const operation=$('operation'),source=$('source'),convert=$('convert'),cancel=$('cancel');
const scopes={'dxf-svg':'ASCII planar DXF: lines, circles, circular arcs and polylines. Explicit mm/in units. Styling, layers and metadata are not preserved.', 'svg-dxf':'Restricted centreline SVG: lines, circles, polygons and circular paths. Explicit mm/in viewport; no transforms or scripts. Output in mm relative to the viewport.'};
let active=null,urls=[];
function clearResult(){for(const url of urls)URL.revokeObjectURL(url);urls=[];$('result').hidden=true;$('empty').hidden=false;$('preview').hidden=true;$('preview').removeAttribute('src');for(const id of ['download','report'])$(id).removeAttribute('href');}
function controls(){convert.disabled=!!active||!operation.value||!source.files.length;cancel.disabled=!active;source.disabled=!!active;operation.disabled=!!active;}
function stop(message){if(active){clearTimeout(active.timer);active.worker?.terminate();active=null;}$('status').textContent=message;controls();}
function changed(){clearResult();$('scope').textContent=scopes[operation.value]??'Choose a direction to see its supported geometry and limitations.';$('status').textContent='Select an operation and file.';controls();}
operation.addEventListener('change',changed);source.addEventListener('change',changed);
cancel.addEventListener('click',()=>{stop('Cancelled. No output retained.');clearResult();});
convert.addEventListener('click',async()=>{
 if(active||!operation.value||!source.files.length)return;
 clearResult();const op=operation.value,file=source.files[0];
 if(file.size===0||file.size>2*1024*1024){$('status').textContent='Rejected: laboratory file size limit is 2 MiB.';return;}
 const job={worker:null,timer:null};active=job;controls();$('status').textContent='Processing locally…';
 try{
  const bytes=await file.arrayBuffer();if(active!==job)return;
  const worker=new Worker('./worker.mjs',{type:'module'});job.worker=worker;
  job.timer=setTimeout(()=>{if(active===job)stop('Failed: processing timeout.');},15000);
  worker.onerror=()=>{if(active===job)stop('Failed: worker error.');};
  worker.onmessage=({data})=>{
   if(active!==job)return;
   if(data.error){stop('Rejected: '+data.error);return;}
   try{
    const svg=op==='dxf-svg',extension=svg?'svg':'dxf';
    const output=URL.createObjectURL(new Blob([data.output],{type:svg?'image/svg+xml':'application/dxf'}));urls.push(output);
    const record=URL.createObjectURL(new Blob([JSON.stringify(data.record,null,2)],{type:'application/json'}));urls.push(record);
    $('download').href=output;$('download').download='converted.'+extension;$('report').href=record;
    $('result-summary').textContent=data.output.length+' bytes · Unverified output · Laboratory only';
    $('warnings').replaceChildren(...data.record.details.warnings.map(w=>{const li=document.createElement('li');li.textContent=w;return li;}));
    if(svg){$('preview').src=output;$('preview').hidden=false;}
    $('result').hidden=false;$('empty').hidden=true;stop('Conversion completed. Independent per-file validation not performed.');
   }catch{clearResult();stop('Failed: unable to present output.');}
  };
  worker.postMessage({operation:op,bytes},[bytes]);
 }catch{if(active===job)stop('Failed: unable to read file.');}
});
controls();
