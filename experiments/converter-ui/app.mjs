import {
  detectFormat, INPUT_LIMIT, PROBE_LIMIT, OperationError, problem, routesFor, TIMEOUT_MS,
  SCHEMA_VERSION, MAX_FILES, MAX_INPUT_BYTES, MAX_RESULT_BYTES, validateResult, failureRecord, validateFailureRecord,
} from './operations.mjs';
const runtime = 'browser-worker';
// Explicit private Lab entry point; the ordinary interface never advertises these routes.
const includeHybrid = new URLSearchParams(location.search).get('hybrid')==='1';
const availability=includeHybrid?import('../cad-reuse/dist/availability.mjs').then(m=>m.engines).catch(()=>[]):Promise.resolve([]);
let hybridAvailability=[];
let initialised=false;
const availableRoute=op=>!op.hybrid||hybridAvailability.includes(op.mode==='ascii'||op.mode==='binary'?'craft':'acadrust');
const element = id => document.getElementById(id);
const source = element('source');
const allowLab = element('allow-lab');
const checksum = element('checksum');
const convertButton = element('convert');
const cancelButton = element('cancel');
const jobs = [];
let selected = null;
let detailJob=null, detailRoute=null, detailResult=null;
let active = null;
let workspace = false;
let warningSequence=0;
let makingZip=false, archiveUrl=null, archiveTimer=null;
const narrowLayout=matchMedia('(max-width:850px)');
const zipButton=element('download-zip');
const zipStatus=element('zip-status');
function focusInView(target){
  target.focus({preventScroll:true});
  target.scrollIntoView({block:'start'});
}
const routeGuidance={
  'dxf-svg':'SVG exports supported planar geometry for viewing.',
  'dxf-inspect':'JSON lists metadata and entity counts; it does not check geometry.',
  'svg-dxf':'DXF reconstructs supported SVG centrelines, not the original CAD.',
  'dxf-ascii':'ASCII DXF rewrites the DXF as text.',
  'dxf-binary':'Binary DXF rewrites the DXF as binary.',
  'dwg-dxf-experimental':'Experimental DXF decoding is available only in this Lab.',
  'dxf-dwg-experimental':'Experimental DWG encoding is available only in this Lab.',
};
const RASTER_INPUT=8*1024*1024;
let rasterReady, rasterModule;
const imageFormats=['png','jpeg','webp'];
const rasterPrefix=b=>b[0]===137&&b[1]===80&&b[2]===78&&b[3]===71||
  b[0]===255&&b[1]===216&&b[2]===255||
  b[0]===82&&b[1]===73&&b[2]===70&&b[3]===70&&b[8]===87&&b[9]===69&&b[10]===66&&b[11]===80;
function rasterCapabilities(){
  if(rasterReady)return rasterReady;
  rasterReady=new Promise(resolve=>{
    let worker,timer,complete=false;
    const done=formats=>{if(complete)return;complete=true;clearTimeout(timer);worker?.terminate();resolve(formats);};
    try{
      worker=new Worker('./raster.worker.mjs',{type:'module'});
      timer=setTimeout(()=>done([]),5000);
      worker.onerror=()=>done([]);
      worker.onmessage=({data})=>done(imageFormats.filter(f=>data?.supported?.includes(f)));
      worker.postMessage({kind:'probe'});
    }catch{done([]);}
  });
  return rasterReady;
}
const imageWarning=target=>target==='jpeg'?'JPEG is lossy and fills transparency with the selected background.':
  target==='webp'?'WebP is re-encoded using the quality setting.':'PNG does not restore detail previously lost in compression.';
const labels = {xlsx:'XLSX',csv:'CSV',tsv:'TSV',png:'PNG',jpeg:'JPEG',webp:'WebP',dxf: 'DXF', svg: 'SVG', dwg: 'DWG', json: 'DXF inspection (JSON)'};
const dataLabel=f=>f==='xlsx'?'XLSX':f==='json'?'Tabular JSON':labels[f];
const outputLabel=job=>job.data?dataLabel(job.result.format):labels[job.result.format];
const tableTargets=f=>f==='csv'?['tsv','json','xlsx']:f==='tsv'?['csv','json','xlsx']:f==='json'?['csv','tsv','xlsx']:f==='xlsx'?['csv','tsv','json']:[];
const xlsxWarning='One worksheet of literal text. No formulas, formatting or automatic number/date conversion. Empty and missing cells may look alike.';
const spreadsheetWarning='Cell text stays unchanged. Import columns as text in your spreadsheet; opening directly may evaluate formulas or reinterpret values.';
const status = message => { const node=element('status'); if (node.textContent !== message) node.textContent = message; };
const intakeNote=element('intake-note'), useBatch=element('use-batch');
function reportIntake(message='',batch=false){
  intakeNote.textContent=message;
  useBatch.hidden=!batch;
}
const eligibleRoutes=(job,includeLab)=>job.raster
  ? (job.rasterTargets??[]).map(target=>({id:'image-'+target,target,warning:imageWarning(target),scope:'Still images only. Pixels are decoded and re-encoded in this browser.'}))
  : job.data ? (job.hasTargets?tableTargets(job.format).map(target=>({id:'table-'+target,target,
      warning:target==='xlsx'?xlsxWarning:target==='json'?'Every field becomes a JSON string. No dates, numbers, booleans or nulls are inferred.':spreadsheetWarning,
      scope:job.workbook?workbookNotice:target==='xlsx'?'Workbook export only, up to 4 MiB. Blank records without fields and unsupported cell text are rejected. Exact workbook round trips are not guaranteed.':job.format==='json'||target==='json'?'Tabular JSON is an array of row arrays of strings. Header text stays in its original record.':
        'UTF-8 quoted delimited text only. Record endings and quoting can change; fields and record order are checked.'})):[])
  : routesFor(job.format,runtime,{includeLab,includeHybrid})
  .filter(op=>availableRoute(op)&&(!job.binary||op.id==='dxf-ascii'||op.id==='dxf-binary'));
const jobRoute = job => eligibleRoutes(job,allowLab.checked).find(op=>op.id===job.target);
const detectedLabel=job=>job.binary?'Binary DXF':(labels[job.format]??'Unknown format');
const routeTitles={'dxf-svg':'SVG · Planar export','svg-dxf':'DXF · Planar reconstruction','dxf-inspect':'JSON · DXF metadata'};
// Synthetic, supported SVG geometry. No external asset, user file or automatic routing.
const SAMPLE_SVG='<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="80mm" viewBox="0 0 120 80"><polygon points="5 5 115 5 115 60 100 60 100 75 5 75" fill="none" stroke="black"/><circle cx="25" cy="25" r="5" fill="none" stroke="black"/><circle cx="90" cy="25" r="5" fill="none" stroke="black"/><circle cx="25" cy="55" r="5" fill="none" stroke="black"/></svg>';
function outputFilename(job){
  const stem=job.file.name.replace(/\.[^.]*$/, '').replace(/[^a-zA-Z0-9_. -]/g, '_').slice(0,100)||'drawing';
  return stem+(job.result.format==='json'&&!job.data?'-inspection.json':'-converted.'+(job.result.format==='jpeg'?'jpg':job.result.format));
}

function clearResult(job) {
  if (job.failureUrl) URL.revokeObjectURL(job.failureUrl);
  job.failureUrl = null;
  if (!job.result) return;
  for (const url of job.result.urls) URL.revokeObjectURL(url);
  job.result = null;
}

// The viewer presents only the validated, generated SVG Blob already owned by the
// selected result. Display settings never modify output bytes or processing records.
const drawing=element('drawing'), viewport=element('viewport'), zoom=element('zoom');
const viewerDialog=element('viewer-dialog'), viewerHost=element('viewer-host');
const zoomLevels=['fit','125','150','200','300','400'];
let pan=null, viewerReturnFocus=false;
function stopPan(){
  const id=pan?.id;
  pan=null;
  delete viewport.dataset.panning;
  if(id!==undefined&&viewport.hasPointerCapture(id))viewport.releasePointerCapture(id);
}
function setZoom(value){
  if(!zoomLevels.includes(value))return;
  stopPan();
  const x=(viewport.scrollLeft+viewport.clientWidth/2)/Math.max(1,viewport.scrollWidth);
  const y=(viewport.scrollTop+viewport.clientHeight/2)/Math.max(1,viewport.scrollHeight);
  drawing.dataset.zoom=value;
  zoom.value=value;
  const index=zoomLevels.indexOf(value);
  element('zoom-out').disabled=index===0;
  element('zoom-in').disabled=index===zoomLevels.length-1;
  if(value==='fit')viewport.scrollTo(0,0);
  else viewport.scrollTo(x*viewport.scrollWidth-viewport.clientWidth/2,y*viewport.scrollHeight-viewport.clientHeight/2);
}
function stepZoom(delta){
  const i=zoomLevels.indexOf(zoom.value);
  setZoom(zoomLevels[Math.max(0,Math.min(zoomLevels.length-1,i+delta))]);
}
function restoreViewer(focus=false){
  if(viewerDialog.open)return;
  if(drawing.parentNode!==viewerHost)viewerHost.append(drawing);
  element('expand-view').textContent='Expand';
  element('expand-view').removeAttribute('aria-label');
  element('expand-view').setAttribute('aria-expanded','false');
  if(focus&&!drawing.hidden){
    const trigger=element('expand-view');
    trigger.focus({preventScroll:true});
    // WebKit may restore native focus after the moved controls have been reattached.
    requestAnimationFrame(()=>{
      if(!viewerDialog.open&&!drawing.hidden&&drawing.parentNode===viewerHost&&
         [document.body,document.documentElement,viewerDialog].includes(document.activeElement)){
        trigger.focus({preventScroll:true});
      }
    });
  }
}
function closeViewer(focus=false){
  stopPan();
  viewerReturnFocus=focus;
  if(viewerDialog.open)viewerDialog.close();
  restoreViewer(focus);
}
function toggleViewer(){
  if(viewerDialog.open){closeViewer(true);return;}
  if(drawing.hidden||typeof viewerDialog.showModal!=='function')return;
  stopPan();
  viewerDialog.append(drawing);
  try{viewerDialog.showModal();}
  catch{restoreViewer(true);return;}
  viewerReturnFocus=true;
  element('expand-view').textContent='Close';
  element('expand-view').setAttribute('aria-label','Close expanded view');
  element('expand-view').setAttribute('aria-expanded','true');
  element('expand-view').focus({preventScroll:true});
}
function formatDimension(n){
  const rounded=Number(n.toPrecision(7));
  return (rounded===n?'':'≈')+String(rounded);
}
function setPreview(img,url){
  if(!url){img.removeAttribute('src');return;}
  if(img.getAttribute('src')!==url)img.src=url;
}
function showRaster(job){
  const info=job?.rasterInfo, result=info&&job.result;
  const sourceImage=element('raster-source'), outputImage=element('raster-output');
  element('raster-options').hidden=!info;
  element('raster-output-card').hidden=!result;
  element('raster-comparison').dataset.compare=String(Boolean(result));
  element('jpeg-background-field').hidden=!(info&&job.target==='image-jpeg');
  setPreview(sourceImage,info?job.sourceUrl:null);
  setPreview(outputImage,result?.outputUrl);
  if(!info)return;
  const s=job.settings;
  element('raster-source-caption').textContent='Source · '+info.width+' × '+info.height+' px · '+sizeLabel(job.file.size);
  if(result){
    const difference=Math.round((result.outputBlob.size-job.file.size)*100/job.file.size);
    element('raster-output-caption').textContent='Output · '+result.width+' × '+result.height+' px · '+sizeLabel(result.outputBlob.size)+
      (difference===0?' · Similar size':' · '+Math.abs(difference)+'% '+(difference>0?'larger':'smaller'));
  }
  element('raster-settings').hidden=!job.target;
  element('raster-fields').disabled=['running','queued'].includes(job.state);
  element('jpeg-background').disabled=element('raster-fields').disabled;
  element('quality-field').hidden=job.target==='image-png';
  element('raster-size').hidden=!s.resize;
  for(const [id,value] of [['raster-quality',s.quality],['raster-width',s.width],['raster-height',s.height],['jpeg-background',s.background]]){
    if(document.activeElement!==element(id))element(id).value=value;
  }
  element('raster-resize').checked=s.resize;
  element('raster-lock').checked=s.lock;
  element('raster-error').hidden=!job.settingsError;
  element('raster-error').textContent=job.settingsError??'';
}
const sizeLabel=n=>n>=1048576?(n/1048576).toFixed(2)+' MiB':n>=1024?(n/1024).toFixed(1)+' KiB':n+' bytes';
function rasterSetting(e){
  const job=selected;
  if(!job?.rasterInfo||['queued','running'].includes(job.state))return;
  const s=job.settings,field=e.target.id,base=job.rasterInfo;
  s.quality=element('raster-quality').valueAsNumber;
  s.resize=element('raster-resize').checked;
  s.lock=element('raster-lock').checked;
  s.background=element('jpeg-background').value;
  s.width=element('raster-width').valueAsNumber;
  s.height=element('raster-height').valueAsNumber;
  if(s.resize&&s.lock){
    if(field==='raster-height'){s.width=Math.max(1,Math.round(s.height*base.width/base.height));element('raster-width').value=Number.isFinite(s.width)?s.width:'';}
    else if(['raster-width','raster-lock','raster-resize'].includes(field)){
      s.height=Math.max(1,Math.round(s.width*base.height/base.width));element('raster-height').value=Number.isFinite(s.height)?s.height:'';
    }
  }
  clearResult(job);
  try{
    if(s.resize)rasterModule.dimensions(s.width,s.height);
    if(!Number.isInteger(s.quality)||s.quality<1||s.quality>100)throw Error('Enter a quality from 1 to 100.');
    job.settingsError=null;job.state=job.target?'ready':'detected';
  }catch(error){job.settingsError=error.message;job.state='detected';}
  job.message=job.settingsError?'Check image settings.':'Ready to convert';
  syncControls();
}
for(const id of ['raster-quality','raster-width','raster-height','raster-resize','raster-lock','jpeg-background'])
  element(id).addEventListener('change',rasterSetting);
element('raster-source').addEventListener('load',()=>element('raster-preview-error').hidden=true);
element('raster-source').addEventListener('error',()=>element('raster-preview-error').hidden=false);
const DATA_OUTPUT=4*1024*1024, WORKBOOK_INPUT=DATA_OUTPUT;
const workbookFile=file=>/\.xlsx$/i.test(file.name)||file.type==='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
const zipPrefix=b=>b[0]===80&&b[1]===75&&b[2]===3&&b[3]===4;
const workbookNotice='Exports the selected worksheet’s stored values, not its display. Dates saved as numbers remain serials; displayed leading zeros and formatting are not applied. Formulas, merged cells and hidden rows/columns are rejected.';
const reimportWarning='This output exceeds 2 MiB. You can download it, but it cannot be re-imported into this converter as one file.';
let dataScan=Promise.resolve(), lastTable=null, lastHeader=false;
const dataFile=file=>/\.(csv|tsv)$/i.test(file.name)||/^(text\/csv|text\/tab-separated-values)$/i.test(file.type);
const jsonFile=file=>/\.json$/i.test(file.name)||/^application\/json$/i.test(file.type);
function looksDelimited(file,header){
  if(dataFile(file)||jsonFile(file))return true;
  if(!header.length||(!/\.txt$/i.test(file.name)&&/\.[^./]+$/.test(file.name)))return false;
  if(/^[\t\n\r \uFEFF]*[\[{]/.test(new TextDecoder().decode(header)))return true;
  // A filename alone never chooses a delimiter. Unknown binary/signature-based files stay out.
  if(header.some(byte=>byte<32&&![9,10,13].includes(byte)))return false;
  return header.includes(9)||header.includes(44);
}
function classifyData(job,sheet){
  const oldTarget=job.target;
  job.data=true;
  job.state='detecting';
  job.hasTargets=false;
  if(sheet!==undefined){clearResult(job);job.sheetPending=sheet;job.message='Reading worksheet…';syncControls();}
  const scan=async()=>{
    if(!jobs.includes(job))return;
    const bytes=await job.file.arrayBuffer();
    if(!jobs.includes(job))return;
    await new Promise(resolve=>{
      let worker,timer;
      const end=()=>{
        clearTimeout(timer);worker?.terminate();job.stopInspect=null;resolve();
      };
      const fail=message=>{
        job.state='failed';job.message=message;end();syncControls();
      };
      try{
        worker=new Worker('./delimited.worker.mjs',{type:'module'});
        job.stopInspect=end;
        timer=setTimeout(()=>fail('Delimited inspection timed out.'),TIMEOUT_MS);
        worker.onerror=worker.onmessageerror=()=>fail('Delimited worker unavailable. Reload and try again.');
        worker.onmessage=({data})=>{
          if(data?.kind!=='inspected')return fail(data?.error??'Invalid delimited inspection.');
          job.dataInfo=data;
          job.sheetPending=undefined;
          setDataFormat(job,data.format??'');
          if(job.hasTargets&&oldTarget&&tableTargets(job.format).some(f=>'table-'+f===oldTarget)){
            job.target=oldTarget;job.targetSelect.value=oldTarget;
          }
          end();syncControls();
        };
        worker.postMessage({kind:'inspect',bytes,workbook:job.workbook,sheet,jsonNamed:jsonFile(job.file),delimitedNamed:dataFile(job.file)},[bytes]);
      }catch{fail('Unable to inspect this file in a local worker.');}
    });
  };
  const task=dataScan.then(scan).catch(()=>{
    if(!jobs.includes(job))return;
    job.state='failed';
    job.message='Unable to read the local file. Add it again from a location you can access.';
    job.sheetPending=undefined;
    syncControls();
  });
  dataScan=task;
  return task;
}
function setDataFormat(job,format){
  clearResult(job);
  job.format=format;
  job.target='';
  job.hasTargets=false;
  job.targetSelect.replaceChildren(new Option('Choose target',''));
  job.state='detected';
  const info=job.dataInfo,choice=info?.choices[format];
  if(!format){
    if(info&&Object.values(info.choices).every(v=>v.error)){
      job.state='failed';
      const descriptions=['csv','tsv'].map(f=>labels[f]+': '+info.choices[f].error);
      job.message=descriptions[0].slice(descriptions[0].indexOf(': '))===descriptions[1].slice(descriptions[1].indexOf(': '))?
        info.choices.csv.error:descriptions.join(' · ');
    }else job.message='Choose comma or tab to resolve the source delimiter.';
  }else if(!choice||choice.error){
    job.state='failed';job.message=choice?.error??'Unable to read the selected delimiter.';
  }else{
    const targets=tableTargets(format);
    const preferred=targets[0];
    job.target='table-'+preferred;
    for(const f of targets)job.targetSelect.add(new Option(dataLabel(f)+(f===preferred?' · Suggested':''),'table-'+f));
    job.targetSelect.value=job.target;
    job.hasTargets=Boolean(preferred);
    job.state='ready';
    const sheet=job.workbook?info.sheets[info.index]?.name:null;
    job.message=dataLabel(format)+(sheet?' · '+sheet:'')+' · '+choice.rows.toLocaleString()+' records · '+dataLabel(preferred)+' suggested';
  }
}
function showData(job){
  const opts=element('data-options'), ambiguity=element('data-dialect'), select=element('data-source');
  const header=element('data-header'), table=element('data-preview');
  const info=job?.dataInfo, summary=info?.choices[job?.format];
  opts.hidden=!job?.data;
  const sheets=element('workbook-sheet'), settings=element('workbook-settings');
  settings.hidden=!job?.workbook||!info?.sheets?.length;
  if(!settings.hidden){
    if(sheets.dataset.job!==job.warning.id){
      sheets.dataset.job=job.warning.id;
      sheets.replaceChildren(...info.sheets.map(s=>{
        const option=new Option(s.name+(s.available?'':' · unavailable'),String(s.index));
        option.disabled=!s.available;return option;
      }));
    }
    sheets.value=String(job.sheetPending??info.index??'');
    sheets.disabled=['running','queued','detecting'].includes(job.state);
  }
  if(!job?.data){
    if(lastTable){table.replaceChildren();lastTable=null;}
    element('data-stats').textContent='';
    element('data-risks').textContent='';
    return;
  }
  ambiguity.hidden=!info||!Object.hasOwn(info.choices,'csv');
  if(!ambiguity.hidden){
    const disclosure=element('data-settings');
    if(disclosure.dataset.job!==job.warning.id){
      disclosure.dataset.job=job.warning.id;
      disclosure.open=!job.format;
    }
    select.value=job.format||'';
    select.disabled=['running','queued'].includes(job.state);
  }
  element('data-heading').textContent=job.workbook?'Workbook':'Structured text';
  element('workbook-extraction').hidden=!job.workbook;
  element('workbook-policy').textContent=job.workbook?workbookNotice:'';
  element('data-summary').textContent=job.workbook?'One worksheet only. Exports stored values, not Excel display formatting.':job.target==='table-xlsx'?
    'Exports one worksheet named Data, with every field stored as literal text.':
    job.target==='table-json'?
    'Output is UTF-8 tabular JSON: one array per record, with every field stored as text.':
    job.format==='json'?'Only row arrays of strings are accepted. Output uses UTF-8 without BOM and CRLF between records.':
    'Cell text and order stay unchanged. CSV/TSV output uses UTF-8 without BOM and CRLF between records.';
  const ready=summary&&!summary.error;
  const reimport=element('data-reimport');
  reimport.hidden=!job.result||job.result.format==='xlsx'||job.result.outputBlob.size<=INPUT_LIMIT;
  reimport.textContent=reimport.hidden?'':reimportWarning;
  element('data-stats').hidden=!ready;
  element('data-risks').hidden=!ready||(!summary.ragged&&!info.counts?.padded);
  header.checked=!!job.dataHeader;
  header.closest('label').hidden=!ready||!summary.rows;
  element('data-table-wrap').hidden=!ready||!summary.rows;
  element('data-preview-note').hidden=!ready||!summary.rows;
  if(!ready){lastTable=null;table.replaceChildren();return;}
  element('data-stats').textContent=summary.rows.toLocaleString()+' records · up to '+summary.columns.toLocaleString()+' columns · Source '+sizeLabel(job.file.size)+
    (job.result?' → Output '+sizeLabel(job.result.outputBlob.size):'')+(info.bom?' · Source has UTF-8 BOM':'');
  element('data-risks').textContent=job.workbook?
    'Missing cells before the last stored cell become empty fields to preserve column positions. Trailing missing cells remain omitted.':
    summary.ragged?'Records have different field counts. Missing fields are not filled.':'';
  element('data-preview-note').textContent=(summary.shortened?'Preview is limited to the first 12 records, 8 fields and 120 code units per field. ':'')+
    'Scroll to see more fields. The first-record header setting changes the preview only.';
  if(lastTable===summary&&lastHeader===header.checked)return;
  lastTable=summary;lastHeader=header.checked;
  const columns=Math.min(8,Math.max(1,summary.columns));
  const head=document.createElement('thead'), hr=document.createElement('tr');
  const no=document.createElement('th');no.scope='col';no.textContent='Record';hr.append(no);
  const row0=summary.preview[0];
  for(let i=0;i<columns;i++){
    const cell=document.createElement('th');cell.scope='col';
    cell.textContent=header.checked?(row0[i]??'—'):'Field '+(i+1);
    hr.append(cell);
  }
  head.append(hr);
  const body=document.createElement('tbody');
  for(const [number,row] of summary.preview.entries()){
    if(number===0&&header.checked)continue;
    const tr=document.createElement('tr'), count=document.createElement('th');
    count.scope='row';count.textContent=String(number+1);tr.append(count);
    for(let i=0;i<columns;i++){
      const td=document.createElement('td');
      if(i<row.length)td.textContent=row[i];
      else{td.textContent='—';td.setAttribute('aria-label','Missing field');td.dataset.missing='';}
      tr.append(td);
    }
    body.append(tr);
  }
  table.replaceChildren(head,body);
}
element('data-source').addEventListener('change',e=>{
  if(!selected?.dataInfo||!Object.hasOwn(selected.dataInfo.choices,'csv')||['running','queued'].includes(selected.state))return;
  setDataFormat(selected,e.target.value);syncControls();
});
element('workbook-sheet').addEventListener('change',e=>{
  if(!selected?.workbook||['running','queued','detecting'].includes(selected.state))return;
  const sheet=Number(e.target.value);
  if(selected.dataInfo.sheets.some(s=>s.index===sheet&&s.available))void classifyData(selected,sheet);
});
element('data-header').addEventListener('change',e=>{if(selected?.data){selected.dataHeader=e.target.checked;showData(selected);}});
async function acceptData(job,d,run){
  if(d?.kind==='progress')return;
  if(d?.kind==='error')throw Error(d.error);
  if(d?.kind!=='converted'||d.format!==job.request.target||!(d.bytes instanceof ArrayBuffer)||d.bytes.byteLength>DATA_OUTPUT||
     !d.summary||!Number.isSafeInteger(d.summary.rows)||!Number.isSafeInteger(d.summary.columns))throw Error('Invalid delimited result; nothing was retained.');
  const info=job.dataInfo.choices[job.format], s=d.summary;
  if((job.workbook&&d.index!==job.request.sheet)||s.rows!==info.rows||s.columns!==info.columns||s.cells!==info.cells||s.risky!==info.risky||s.ragged!==info.ragged)
    throw Error('Source inspection and conversion counts differ.');
  const xlsx=d.format==='xlsx';
  if(xlsx){
    const header=new DataView(d.bytes);
    if(header.byteLength<22||header.getUint32(0,true)!==0x04034b50)throw Error('Invalid XLSX container; nothing was retained.');
  }
  const outputBlob=new Blob([d.bytes],{type:xlsx?'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet':d.format==='json'?'application/json':d.format==='csv'?'text/csv;charset=utf-8':'text/tab-separated-values;charset=utf-8'});
  const record={schema:'little-machines-delimited-v1',runtime:'browser-worker',preview:true,
    input:{format:job.format,bytes:job.file.size,bom:d.bom,...(job.workbook?{worksheet:job.dataInfo.sheets[d.index]?.name,extraction:'stored-values',counts:d.counts}:{})},
    output:{format:d.format,bytes:outputBlob.size,...(xlsx?{representation:'literal-inline-text',worksheet:'Data'}:
      {bom:false,...(d.format==='json'?{representation:'array-of-string-arrays'}:{recordSeparator:'CRLF'})})},
    counts:{records:s.rows,maxFields:s.columns,cells:s.cells,formulaLike:s.risky,ragged:s.ragged},timings:d.timings,
    validation:xlsx?{status:'bounded-workbook-generation',checks:['Input and generated worksheet dimensions and cell count matched',
      'Archive format checked; workbook uses fixed internal parts and literal inline text cells']}:
      {status:'field-values-and-record-order',checks:['Canonical output was reparsed and every field and record matched the input',job.workbook?'Stored values extracted as text; displayed formatting is not inferred':'No cell transformations were applied']},
    details:{warnings:[xlsx?xlsxWarning:d.format==='json'?'All values are strings, including text that may look like spreadsheet formulas.':spreadsheetWarning]}};
  if(job.workbook)record.details.warnings.push(workbookNotice);
  if(!xlsx&&outputBlob.size>INPUT_LIMIT)record.details.warnings.push(reimportWarning);
  if(job.request.checksum){
    const hash=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
    record.input.sha256=await hash(await job.file.arrayBuffer());record.output.sha256=await hash(d.bytes);
  }
  if(active!==run)return;
  const report=new Blob([JSON.stringify(record,null,2)],{type:'application/json'});
  const bytes=outputBlob.size+report.size;
  if(bytes+jobs.reduce((sum,j)=>sum+(j.result?.bytes??0),0)>MAX_RESULT_BYTES)throw Error('Results exceed 24 MiB. Download and remove a result before retrying.');
  const outputUrl=URL.createObjectURL(outputBlob),reportUrl=URL.createObjectURL(report);
  job.result={format:d.format,record,outputBlob,outputUrl,reportUrl,previewUrl:null,urls:[outputUrl,reportUrl],bytes};
  finish(job,'done',xlsx?'Text workbook ready.':'Field values and record order checked.');
}

function showDetails() {
  const job = selected;
  showRaster(job);showData(job);
  element('empty').hidden = Boolean(job);
  element('details').hidden = !job;
  const output = element('download');
  const report = element('report');
  const preview = element('preview');
  if (!job?.result) {
    closeViewer();
    drawing.hidden=true;
    element('viewer-dimensions').textContent='';
    setZoom('fit');
    output.removeAttribute('href');
    report.removeAttribute('href');
    preview.removeAttribute('src');
  }
  const failure = element('failure-report');
  failure.hidden = !job?.failureUrl;
  if (job?.failureUrl) failure.href = job.failureUrl;
  else failure.removeAttribute('href');
  const jump=element('view-result');
  jump.hidden=!(job?.result||job?.failureUrl||job?.dataInfo&&!job.format);
  jump.textContent=job?.result?'View output':job?.dataInfo&&!job.format?'Choose delimiter':'Review error';
  if (!job) {detailJob=null;return;}

  const {result} = job;
  const op = jobRoute(job) ?? (result && routesFor(job.format,runtime,{includeLab:true,includeHybrid}).find(o=>o.id===result.record.operation));
  element('selected-name').textContent = job.file.name;
  element('format').textContent = (job.data?(dataLabel(job.format)??'Structured text')+' · '+sizeLabel(job.file.size):detectedLabel(job) + ' · ' + job.file.size.toLocaleString()+ ' bytes · Detected from contents');
  const hint=element('selection-hint');
  hint.hidden=Boolean(op)||Boolean(job.data);
  hint.textContent=!job.format?job.message:!job.hasTargets
    ? 'No compatible operation is available in this build.'
    : !job.raster&&!job.data&&!allowLab.checked?'Enable manual Lab routes, then choose a target.'
    : eligibleRoutes(job,true).map(route=>routeGuidance[route.id]).filter(Boolean).join(' ')+' Choose a target to review its limits.';
  const scope=element('route-scope');
  scope.hidden=!op||Boolean(job.raster);
  element('scope').textContent=op?.scope??'';
  if(detailJob!==job||detailRoute!==op?.id||detailResult!==result){
    scope.open=Boolean(op&&!result);
    detailJob=job;detailRoute=op?.id;detailResult=result;
  }
  element('loss').hidden = !op||Boolean(job.raster&&op.target!=='jpeg');
  const risky=job.dataInfo?.choices[job.format]?.risky??0;
  element('loss').textContent=job.data&&op&&['csv','tsv'].includes(op.target)&&risky?
    risky.toLocaleString()+' potentially formula-like cells are unchanged. Import columns as text; opening directly may evaluate formulas or reinterpret values.':
    op?.warning??'';
  const feedback=element('selection-feedback');
  feedback.hidden=!['running','queued','failed','cancelled'].includes(job.state);
  feedback.dataset.state=job.state;
  feedback.textContent=job.message;
  element('result').hidden = !result;
  if (!result) return;

  element('result-summary').textContent = job.data?(result.format==='xlsx'?'Literal-text workbook ready':'Field values and record order checked'):job.raster?'Format and dimensions checked · Visual fidelity unverified':labels[result.format] + ' · ' +
    result.record.output.bytes.toLocaleString() + ' bytes · Unverified fidelity';
  element('checks').textContent = result.record.validation.checks.join('. ') + '.';
  const units = result.format === 'dxf' ? 'mm' : result.record.details.units;
  if(!result.previewUrl)closeViewer();
  drawing.hidden = !result.previewUrl;
  element('viewer-dimensions').textContent='';
  if(job.raster||job.data){element('bounds').hidden=true;}
  else if (result.bounds) {
    const [minX, minY, maxX, maxY] = result.bounds;
    if(result.previewUrl)element('viewer-dimensions').textContent=
      formatDimension(maxX-minX)+' × '+formatDimension(maxY-minY)+' '+units+' · '+result.entityCount+(result.entityCount===1?' entity':' entities');
    element('bounds').textContent = result.entityCount + (result.entityCount === 1 ? ' entity · ' : ' entities · ') +
    'X ' + minX + ' to ' + maxX + ' · Y ' + minY + ' to ' + maxY + ' ' + units;
    element('bounds').hidden = false;
  } else if(op?.hybrid) {
    const d=result.record.details;
    element('bounds').textContent=d.kind==='typed-tag-readback'?'Revision: '+d.version+'; '+d.tagCount+' typed group tags; no geometry preview.':'Experimental DWG candidate; diagnostics in processing record. No geometry preview.';
    element('bounds').hidden=false;
  } else {
    const d=result.record.details;
    element('bounds').textContent = 'Revision: '+(d.version??'unknown')+'; units: '+(d.units??'unknown')+'; top-level records: '+result.entityCount+'; '+Object.entries(d.entityCounts).map(([k,v])=>k+': '+v).join(', ');
    element('bounds').hidden = false;
  }
  const warnings=result.record.details.warnings.filter(warning=>warning!==op?.warning);
  element('warnings').hidden=job.data||!warnings.length;
  element('warnings').replaceChildren(...warnings.map(warning => {
    const item = document.createElement('li');
    item.textContent = warning;
    return item;
  }));
  if (!result.previewUrl) preview.removeAttribute('src');
  else if (preview.getAttribute('src') !== result.previewUrl) {
    closeViewer();
    preview.src = result.previewUrl;
    setZoom('fit');
  }
  const stem = job.file.name.replace(/\.[^.]*$/, '').replace(/[^a-zA-Z0-9_. -]/g, '_').slice(0, 100) || 'drawing';
  output.download = outputFilename(job);
  element('output-name').textContent=output.download;
  output.textContent=op?.hybrid?'Download unverified Lab candidate':result.format==='json'&&!job.data?'Download inspection JSON':'Download '+outputLabel(job);
  output.href = result.outputUrl;
  report.download = stem + '-processing-record.json';
  report.href = result.reportUrl;
}

function syncControls() {
  const pending = jobs.some(job => job.state === 'queued');
  const ready=jobs.filter(job=>job.state==='ready'&&jobRoute(job)).length;
  const done=jobs.filter(j=>j.state==='done').length;
  const failed=jobs.filter(j=>j.state==='failed').length;
  const cancelled=jobs.filter(j=>j.state==='cancelled').length;
  const running=jobs.filter(j=>j.state==='running'||j.state==='queued').length;
  zipButton.hidden=!workspace||done<2;
  zipButton.disabled=makingZip||running>0;
  if(zipButton.hidden){zipStatus.textContent='';zipStatus.hidden=true;}
  element('queue-title').textContent=workspace?'Queue':'File';
  element('status').classList.toggle('visually-hidden',jobs.some(j=>j.message===element('status').textContent));
  element('queue-count').textContent=[jobs.length+' '+(jobs.length===1?'file':'files'),done+' complete',failed?failed+' failed':'',cancelled?cancelled+' cancelled':'',running?running+' pending':''].filter(Boolean).join(' · ');
  const guide=element('queue-guide');
  guide.textContent=ready?ready+' ready. Review each selected route’s warning before processing.'
    : running?'Processing on this device. You can cancel pending work.'
    : jobs.some(j=>j.state==='detecting')?'Detecting file formats…'
    : !allowLab.checked&&jobs.some(j=>!j.raster&&!j.data&&j.state==='detected'&&j.hasTargets)?'Enable manual laboratory routes to select a CAD operation.'
    : jobs.some(j=>j.data&&j.state==='detected'&&!j.format)?'Choose a source delimiter in Review & output.'
    : jobs.some(j=>j.state==='detected'&&j.hasTargets)?'Choose a target for each file you want to process.'
    : done?jobs.filter(j=>j.result).every(j=>j.data&&j.result.format!=='xlsx')?'Outputs ready. Field values and record order checked.':
      'Outputs are ready to download. See each file’s validation notes.'
    : failed||cancelled?'Review the message for each affected file. Retry where available.'
    : 'No compatible operation is selected.';
  element('queue-section').hidden=!jobs.length;
  element('drop-zone').dataset.hasFiles=String(Boolean(jobs.length));
  element('source-label').textContent=workspace?(jobs.length?'Add files':'Choose local files'):(jobs.length?'Replace file':'Choose a local file');
  element('drop-hint').textContent=jobs.length?(workspace?'or drop more files':'or drop a replacement'):'or drag and drop here';
  element('routing-description').textContent=allowLab.checked
    ? 'Choose a compatible target and review its limitations. No automatic experimental routing.'
    : 'Images and tables use suggested targets when recognised. CAD Lab routes always require manual selection.';
  convertButton.textContent=ready?(workspace?'Process '+ready+' '+(ready===1?'file':'files'):'Process file'):'Process ready files';
  element('sample').hidden=Boolean(jobs.length);
  element('sample').disabled=!initialised||Boolean(active);
  allowLab.disabled = !initialised || Boolean(active) || pending;
  source.disabled = !initialised || (!workspace && Boolean(active));
  element('drop-zone').setAttribute('aria-disabled',String(source.disabled));
  element('quick').disabled = !initialised || jobs.length > 1;
  element('workspace').disabled = !initialised;
  convertButton.disabled = !jobs.some(job => job.state === 'ready' && jobRoute(job));
  cancelButton.disabled = !active && !pending;
  for (const job of jobs) {
    const immovable = job.state === 'queued' || job.state === 'running';
    job.inspect.setAttribute('aria-pressed', String(job === selected));
    job.line.textContent = job.message;
    job.row.dataset.state=job.state;
    job.targetSelect.closest('label').hidden = !job.hasTargets;
    job.targetSelect.disabled = (!job.raster&&!job.data&&!allowLab.checked) || immovable;
    // Every ready route exposes its loss warning next to the file, not only in the selected detail pane.
    const route=jobRoute(job);
    job.warning.hidden=!route||job.state==='done';
    job.warning.textContent=route?.warning??'';
    // Downloads are available directly from each completed batch row, with the same unverified status.
    job.download.hidden=!workspace||!job.result;
    if(workspace&&job.result){
      job.download.href=job.result.outputUrl;
      job.download.download=outputFilename(job);
      job.download.textContent='Download '+outputLabel(job);
      job.download.setAttribute('aria-label','Download '+outputLabel(job)+' for '+job.file.name+(job.data?(job.result.format==='xlsx'?' (literal text workbook)':' (fields and record order checked)'):' (unverified)'));
    }else{job.download.removeAttribute('href');job.download.removeAttribute('download');}
    job.retry.hidden = !['failed', 'cancelled'].includes(job.state) || !jobRoute(job);
    job.cancel.hidden = !immovable;
  }
  showDetails();
}

function chooseMode(useWorkspace) {
  workspace = useWorkspace;
  reportIntake();
  element('quick').setAttribute('aria-pressed', String(!workspace));
  element('workspace').setAttribute('aria-pressed', String(workspace));
  source.multiple = workspace;
  element('capacity').textContent = workspace
    ? 'Up to 12 files and 16 MiB total. Per file: images 8 MiB; XLSX 4 MiB; CAD and text tables 2 MiB.'
    : 'One file: images up to 8 MiB; XLSX up to 4 MiB; CAD and text tables up to 2 MiB.';
  syncControls();
}

function requestFor(job) {
  if(job.data)return {source:job.format,target:jobRoute(job).target,sheet:job.dataInfo.index,checksum:checksum.checked};
  if(job.raster){
    const s=job.settings,info=job.rasterInfo;
    return {target:jobRoute(job).target,width:s.resize?s.width:info.width,height:s.resize?s.height:info.height,
      quality:s.quality,background:s.background,checksum:checksum.checked};
  }
  return {schemaVersion: SCHEMA_VERSION, operation: jobRoute(job).id, includeLab: allowLab.checked, checksum: checksum.checked};
}

function enqueue(job) {
  clearResult(job);
  job.request = requestFor(job);
  job.state = 'queued';
  job.message = 'Queued';
}

function finish(job, state, message, continueQueue = true, error = null, phase = 'queue') {
  const elapsedMs = active?.job === job ? performance.now()-active.started : 0;
  if (active?.job === job) {
    const run = active;
    active = null;
    clearTimeout(run.timer);
    run.abort?.abort();
    run.worker?.terminate();
    if (run.reader.readyState === FileReader.LOADING) run.reader.abort();
  }
  if (state === 'failed' || state === 'cancelled') {
    clearResult(job);
    const issue = error ?? new OperationError(state==='cancelled'?'cancelled':'runtime',state==='cancelled'?'CANCELLED':'WORKER_FAILURE',message);
    const record = job.data?{schema:'little-machines-delimited-failure-v1',inputBytes:job.file.size,phase,elapsedMs,error:message}:job.raster?{schema:'little-machines-raster-failure-v1',inputBytes:job.file.size,settings:job.request,phase,elapsedMs,error:message}:failureRecord(job.request,runtime,issue,{phase,inputBytes:job.file.size,elapsedMs});
    job.failureUrl = URL.createObjectURL(new Blob([JSON.stringify(record,null,2)],{type:'application/json'}));
  }
  job.state = state;
  job.message = message;
  status(message);
  syncControls();
  if (continueQueue) pump();
}

function accept(job, result, deadline) {
  const checkDeadline=()=>{if(performance.now()>=deadline)throw new OperationError('resource','TIMEOUT','Processing timed out. No output retained.');};
  checkDeadline();
  validateResult(result,job.request,job.file.size,runtime);
  checkDeadline();
  const {record} = result;
  const report = new Blob([JSON.stringify(record, null, 2)], {type: 'application/json'});
  const separatePreview = result.preview !== null && result.format !== 'svg';
  const bytes = result.output.byteLength + (separatePreview ? result.preview.byteLength : 0) + report.size;
  if (bytes + jobs.reduce((sum, item) => sum + (item.result?.bytes ?? 0), 0) > MAX_RESULT_BYTES) {
    throw new OperationError('resource', 'RESULT_BUDGET', 'Results exceed 24 MiB. Download and remove a result before retrying.');
  }
  const urls = [];
  function url(blob) {
    const value = URL.createObjectURL(blob);
    urls.push(value);
    return value;
  }
  try {
    const outputBlob = new Blob([result.output], {type: result.mime});
    const outputUrl = url(outputBlob);
    const previewUrl = result.preview === null ? null : separatePreview ? url(new Blob([result.preview], {type: 'image/svg+xml'})) : outputUrl;
    job.result = {
      format: result.format, bounds: result.bounds, entityCount: result.entityCount, record,
      outputBlob, outputUrl, previewUrl, reportUrl: url(report), urls, bytes,
    };
  } catch (error) {
    for (const value of urls) URL.revokeObjectURL(value);
    throw error;
  }
}

async function acceptRaster(job,data,run){
  const error=m=>{throw Error(m);};
  if(data?.error)error(data.error);
  const r=job.request;
  if(!(data?.bytes instanceof ArrayBuffer)||data.bytes.byteLength>rasterModule.RASTER_OUTPUT||
     r.target!==data.format||r.width!==data.width||r.height!==data.height)error('Invalid image output. Nothing was retained.');
  const checked=rasterModule.rasterInfo(new Uint8Array(data.bytes));
  if(checked.format!==r.target||checked.width!==r.width||checked.height!==r.height||checked.orientation!==1)error('Output format or dimensions did not match.');
  const outputBlob=new Blob([data.bytes],{type:rasterModule.MIME[r.target]});
  const record={schema:'little-machines-raster-v1',runtime:'browser-worker',preview:true,
    input:{...job.rasterInfo,bytes:job.file.size},settings:r,
    output:{format:r.target,width:r.width,height:r.height,bytes:outputBlob.size},
    validation:{status:'structural-only',checks:['Container signature matched','Output dimensions matched','Canvas output decoded again successfully']},
    details:{warnings:['Visual fidelity and colour matching are unverified.','Source metadata is not retained; source colour profiles are not preserved.']}};
  if(r.checksum){
    const hash=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
    record.input.sha256=await hash(await job.file.arrayBuffer());record.output.sha256=await hash(data.bytes);
  }
  if(active!==run)return;
  const report=new Blob([JSON.stringify(record,null,2)],{type:'application/json'});
  const bytes=outputBlob.size+report.size;
  if(bytes+jobs.reduce((total,item)=>total+(item.result?.bytes??0),0)>MAX_RESULT_BYTES)error('Results exceed 24 MiB. Download and remove a result before retrying.');
  const outputUrl=URL.createObjectURL(outputBlob),reportUrl=URL.createObjectURL(report);
  job.result={...record.output,record,outputBlob,outputUrl,reportUrl,previewUrl:null,urls:[outputUrl,reportUrl],bytes};
  finish(job,'done','Image ready to download.');
}
function pump() {
  if (active) return;
  const job = jobs.find(item => item.state === 'queued');
  if (!job) return;
  const reader = new FileReader();
  const run = {job, reader, worker: null, timer: null, started: performance.now()};
  active = run;
  job.state = 'running';
  job.message = 'Processing locally…';
  status(job.message);
  syncControls();

  run.timer = setTimeout(() => {
    if (active === run) finish(job, 'failed', 'Processing timed out. No output retained.', true, new OperationError('resource','TIMEOUT','Processing timed out. No output retained.'), 'deadline');
  }, TIMEOUT_MS);
  reader.onerror = () => {
    if (active === run) finish(job, 'failed', 'Unable to read the local file.');
  };
  reader.onload = async () => {
    if (active !== run) return;
    try {
      let asset;
      if(job.data){
        const worker=new Worker('./delimited.worker.mjs',{type:'module'});run.worker=worker;
        worker.onerror=worker.onmessageerror=()=>{if(active===run)finish(job,'failed','Delimited worker unavailable. Reload and try again.');};
        worker.onmessage=({data})=>{if(active===run)void acceptData(job,data,run).catch(error=>{
          if(active===run)finish(job,'failed',error.message);
        });};
        const bytes=reader.result;worker.postMessage({kind:'convert',...job.request,bytes},[bytes]);return;
      }
      if(job.raster){
        const worker=new Worker('./raster.worker.mjs',{type:'module'});run.worker=worker;
        worker.onerror=worker.onmessageerror=()=>{if(active===run)finish(job,'failed','Image worker unavailable. Try reloading the page.');};
        worker.onmessage=({data})=>{if(active===run)void acceptRaster(job,data,run).catch(error=>{
          if(active===run)finish(job,'failed',error.message);
        });};
        const bytes=reader.result;worker.postMessage({...job.request,bytes},[bytes]);return;
      }
      if(jobRoute(job)?.hybrid){
        run.abort=new AbortController();
        job.message='Preparing conversion engine…';
        status(job.message);syncControls();
        const {loadEngine}=await import('../cad-reuse/load-assets.mjs');
        if(active!==run)return;
        asset=await loadEngine(job.request.operation,run.abort.signal);
        if(active!==run)return;
      }
      const worker = new Worker('./worker.mjs', {type: 'module'});
      run.worker = worker;
      const workerError = () => {
        if (active === run) finish(job, 'failed', 'The conversion worker failed.');
      };
      worker.onerror = workerError;
      worker.onmessageerror = workerError;
      worker.onmessage = ({data}) => {
        if (active !== run) return;
        if (!data || typeof data!=='object' || Array.isArray(data)) {
          finish(job,'failed','Invalid worker response. No output retained.',true,new OperationError('validation','RESULT_SCHEMA','Invalid worker response. No output retained.'),'validation');
          return;
        }
        if(data.kind==='ready'&&jobRoute(job)?.hybrid&&!run.sent){
          job.message='Processing locally…';status(job.message);syncControls();
          run.sent=true;const bytes=reader.result;worker.postMessage({...job.request,bytes},[bytes]);return;
        }
        if(data.kind==='prepare-failed'&&jobRoute(job)?.hybrid&&!run.sent){
          finish(job,'failed','Local pinned engine unavailable. No input processed.',true,new OperationError('runtime','ENGINE_UNAVAILABLE','Local pinned engine unavailable. No input processed.'));
          return;
        }
        if (data.error) {
          try {
            const record=validateFailureRecord(data.record,job.request,job.file.size,runtime);
            const e=record.error;
            if(data.error.code!==e.code||data.error.category!==e.category||data.error.message!==e.message)throw new OperationError('validation','FAILURE_SCHEMA','Invalid failure record.');
            const safe=new OperationError(e.category,e.code,e.message);
            finish(job,'failed',safe.message,true,safe,'operation');
          } catch(error) {
            finish(job,'failed',problem(error).message,true,error,'validation');
          }
          return;
        }
        try {
          accept(job, data.result, run.started+TIMEOUT_MS);
          if(performance.now()>=run.started+TIMEOUT_MS)throw new OperationError('resource','TIMEOUT','Processing timed out. No output retained.');
          finish(job, 'done', data.result.format==='json'?'Inspection complete. Geometry remains unverified.':'Conversion complete. Fidelity remains unverified.');
        } catch (error) {
          finish(job, 'failed', problem(error).message, true, error, error?.code==='TIMEOUT'?'deadline':'validation');
        }
      };
      if(jobRoute(job)?.hybrid)worker.postMessage({kind:'prepare',operation:job.request.operation,asset},[asset]);
      else{const bytes=reader.result;worker.postMessage({...job.request,bytes},[bytes]);}
    } catch {
      if(active===run)finish(job, 'failed', 'Unable to prepare the conversion engine. No output retained.');
    }
  };
  try {
    reader.readAsArrayBuffer(job.file);
  } catch {
    finish(job, 'failed', 'Unable to read the local file.');
  }
}

function remove(job) {
  if (job.state === 'running') finish(job, 'cancelled', 'Cancelled. No output retained.', false);
  clearResult(job);
  if(job.sourceUrl)URL.revokeObjectURL(job.sourceUrl);
  job.stopInspect?.();
  const index = jobs.indexOf(job);
  jobs.splice(index, 1);
  job.row.remove();
  if (selected === job) selected = jobs[index] ?? jobs.at(-1) ?? null;
  if (!jobs.length) status('Choose a source file.');
  (selected?.inspect ?? source).focus();
  syncControls();
  pump();
}

async function add(file) {
  const row = element('job-template').content.firstElementChild.cloneNode(true);
  const inspect = row.querySelector('.inspect');
  const targetSelect = row.querySelector('.target');
  const retry = row.querySelector('.retry');
  const cancel = row.querySelector('.cancel-job');
  const job = {
    file, row, inspect, targetSelect, retry, cancel, line: row.querySelector('.job-status'),
    warning:row.querySelector('.job-warning'),download:row.querySelector('.job-download'),
    state: 'detecting', message: 'Detecting format…', target: '', hasTargets: false,
  };
  inspect.textContent = file.name;
  targetSelect.setAttribute('aria-label', 'Target format for ' + file.name);
  job.warning.id='route-warning-'+(++warningSequence);
  targetSelect.setAttribute('aria-describedby',job.warning.id);
  for (const button of [retry, cancel, row.querySelector('.remove')]) {
    button.setAttribute('aria-label', button.textContent + ' ' + file.name);
  }
  inspect.setAttribute('aria-controls','details');
  inspect.onclick = () => {
    selected = job;
    syncControls();
    if(narrowLayout.matches)focusInView(element('details-heading'));
  };
  targetSelect.onchange = () => {
    clearResult(job);
    job.target = targetSelect.value;
    job.state = job.target&&!job.settingsError ? 'ready' : 'detected';
    job.message = job.target ? (job.raster||job.data?'Ready to convert':'Ready · Laboratory route') : 'Choose a target.';
    selected = job;
    syncControls();
  };
  retry.onclick = () => { enqueue(job); pump(); syncControls(); };
  cancel.onclick = () => finish(job, 'cancelled', 'Cancelled. No output retained.');
  row.querySelector('.remove').onclick = () => remove(job);
  jobs.push(job);
  element('jobs').append(row);
  if (!selected) selected = job;
  syncControls();

  try {
    const prefix = await file.slice(0, PROBE_LIMIT).arrayBuffer();
    if (!jobs.includes(job)) return;
    const header=new Uint8Array(prefix);
    if(rasterPrefix(header)){
      job.raster=true;
      rasterModule??=await import('./raster.mjs');
      const data=new Uint8Array(await file.arrayBuffer());
      const info=rasterModule.rasterInfo(data);
      const targets=await rasterCapabilities();
      if(!jobs.includes(job))return;
      job.rasterInfo=info;job.format=info.format;
      job.rasterTargets=targets.filter(f=>f!==info.format);
      job.settings={width:info.width,height:info.height,quality:85,background:'white',lock:true,resize:false};
      job.sourceUrl=URL.createObjectURL(rasterModule.rasterInputBlob(data,file,info));
      const suggested=(info.format==='webp'?'png':'webp');
      const preferred=job.rasterTargets.includes(suggested)?suggested:job.rasterTargets[0];
      for(const f of job.rasterTargets)targetSelect.add(new Option(labels[f]+(f===preferred?' · Suggested':''),'image-'+f));
      job.target=preferred?'image-'+preferred:'';
      targetSelect.value=job.target;
      job.hasTargets=Boolean(preferred);
      job.state=preferred?'ready':'detected';
      job.message=detectedLabel(job)+' detected'+(preferred?' · '+labels[preferred]+' suggested':' · No compatible encoder in this browser');
      syncControls();return;
    }
    if(workbookFile(file)||zipPrefix(header)){
      job.workbook=true;await classifyData(job);return;
    }
    if(file.size>INPUT_LIMIT)throw Error('CAD preview accepts files up to 2 MiB.');
    job.format = detectFormat(header);
    if(!job.format&&looksDelimited(file,header)){await classifyData(job);return;}
    job.binary=job.format==='dxf'&&new TextDecoder().decode(prefix.slice(0,18)).startsWith('AutoCAD Binary DXF');
    const routes = eligibleRoutes(job,true);
    for (const route of routes) targetSelect.add(new Option((route.title??routeTitles[route.id]??labels[route.target])+' · Lab',route.id));
    job.hasTargets = routes.length > 0;
    job.state = 'detected';
    job.message = job.format ? detectedLabel(job)+' detected' : 'Format not recognised';
    if (job.format && !job.hasTargets) job.message += ' · No available route';
  } catch (error) {
    job.state = 'failed';
    job.message = error.message||'Unable to detect the local file format.';
  }
  syncControls();
}

let intakeEpoch=0;
async function intake(files){
  const epoch=++intakeEpoch;
  if(source.disabled){if(!initialised)status('Preparing converter. Add files when ready.');return;}
  const skipped = [];
  if(!workspace&&files.length>1){
    reportIntake('Quick Convert accepts one file. No files were changed. Switch to Batch workspace, then add the files again.',true);
    return;
  }
  reportIntake();
  let total = jobs.reduce((sum, job) => sum + job.file.size, 0);
  for (const file of files) {
    if ((!file.size&&!dataFile(file)&&!jsonFile(file)) || file.size > RASTER_INPUT) {
      skipped.push(file.name + ' must be between 1 byte and 8 MiB.');
      continue;
    }
    if(file.size>INPUT_LIMIT){
      let image=false,workbook=false;
      try{const head=new Uint8Array(await file.slice(0,12).arrayBuffer());image=rasterPrefix(head);workbook=workbookFile(file)||zipPrefix(head);}catch{}
      if(epoch!==intakeEpoch||source.disabled)return;
      if(!image&&(!workbook||file.size>WORKBOOK_INPUT)){
        if(workbook){skipped.push(file.name+' exceeds the 4 MiB XLSX limit.');continue;}
        const type=dataFile(file)||jsonFile(file)?'structured text':'CAD';
        skipped.push(file.name+' exceeds the 2 MiB '+type+' limit. Use a smaller CAD or structured text source.');continue;
      }
      total=jobs.reduce((sum,job)=>sum+job.file.size,0);
    }
    if (workspace && (jobs.length >= MAX_FILES || total + file.size > MAX_INPUT_BYTES)) {
      skipped.push('Workspace capacity reached. Remove files to add more.');
      break;
    } else {
      if (!workspace && jobs.length) remove(jobs[0]);
      total += file.size;
      void add(file);
    }
  }
  reportIntake(skipped.slice(0, 3).join(' '));
  if (files.length > 0 && jobs.length > 0) status('Review the detected formats and choose targets.');
}
source.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&!e.repeat&&!source.disabled){e.preventDefault();source.click();}});
source.addEventListener('change',()=>{const files=[...source.files];source.value='';intake(files);});
element('sample').addEventListener('click',()=>{
  if(!initialised||source.disabled||jobs.length)return;
  intake([new File([SAMPLE_SVG],'sample-panel.svg',{type:'image/svg+xml'})]);
  selected?.inspect.focus();
});
const drop=element('drop-zone');
drop.addEventListener('dragover',e=>{if(e.dataTransfer.types.includes('Files')){e.preventDefault();drop.dataset.drag='true';}});
drop.addEventListener('dragleave',e=>{if(!drop.contains(e.relatedTarget))delete drop.dataset.drag;});
drop.addEventListener('drop',e=>{e.preventDefault();delete drop.dataset.drag;intake([...e.dataTransfer.files]);});
document.addEventListener('dragover',e=>{if(e.dataTransfer.types.includes('Files'))e.preventDefault();});
document.addEventListener('drop',e=>{if(e.dataTransfer.files.length)e.preventDefault();});
zoom.addEventListener('change',e=>setZoom(e.target.value));
element('zoom-in').addEventListener('click',()=>stepZoom(1));
element('zoom-out').addEventListener('click',()=>stepZoom(-1));
element('grid-toggle').addEventListener('click',e=>{
  drawing.dataset.grid=String(drawing.dataset.grid!=='true');
  e.currentTarget.setAttribute('aria-pressed',drawing.dataset.grid);
});
element('background-toggle').addEventListener('click',e=>{
  drawing.dataset.background=drawing.dataset.background==='dark'?'light':'dark';
  e.currentTarget.setAttribute('aria-pressed',String(drawing.dataset.background==='dark'));
});
element('expand-view').disabled=typeof viewerDialog.showModal!=='function';
element('expand-view').addEventListener('click',toggleViewer);
viewerDialog.addEventListener('cancel',e=>{e.preventDefault();closeViewer(true);});
viewerDialog.addEventListener('close',()=>{
  const focus=viewerReturnFocus;
  viewerReturnFocus=false;
  restoreViewer(focus);
});
viewport.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  const step=e.shiftKey?160:40;
  const moves={ArrowLeft:[-step,0],ArrowRight:[step,0],ArrowUp:[0,-step],ArrowDown:[0,step]};
  if(Object.hasOwn(moves,e.key)){e.preventDefault();viewport.scrollBy(...moves[e.key]);}
  else if(e.key==='+'||e.key==='='){e.preventDefault();stepZoom(1);}
  else if(e.key==='-'){e.preventDefault();stepZoom(-1);}
  else if(e.key==='0'){e.preventDefault();setZoom('fit');}
});
// Touch keeps native overflow scrolling and browser pinch magnification.
// Mouse/pen drag pans only a magnified drawing; never intercept page scroll.
viewport.addEventListener('pointerdown',e=>{
  if(e.button!==0||!e.isPrimary||e.pointerType==='touch'||pan||
     (viewport.scrollWidth<=viewport.clientWidth&&viewport.scrollHeight<=viewport.clientHeight))return;
  // Keep the native scrollbar available.
  const rect=viewport.getBoundingClientRect();
  if(e.clientX>=rect.left+viewport.clientWidth||e.clientY>=rect.top+viewport.clientHeight)return;
  e.preventDefault();
  viewport.focus({preventScroll:true});
  pan={id:e.pointerId,x:e.clientX,y:e.clientY,left:viewport.scrollLeft,top:viewport.scrollTop};
  viewport.setPointerCapture(e.pointerId);
  viewport.dataset.panning='true';
});
viewport.addEventListener('pointermove',e=>{
  if(!pan||pan.id!==e.pointerId)return;
  viewport.scrollTo(pan.left+pan.x-e.clientX,pan.top+pan.y-e.clientY);
});
for(const type of ['pointerup','pointercancel','lostpointercapture']){
  viewport.addEventListener(type,e=>{if(pan?.id===e.pointerId)stopPan();});
}
element('view-result').addEventListener('click',e=>{
  e.preventDefault();focusInView(element('details-heading'));
});

element('back-to-file').addEventListener('click',()=>{if(selected)focusInView(selected.inspect);});
zipButton.addEventListener('click',async()=>{
  const entries=jobs.filter(job=>job.result).map(job=>({job,result:job.result,name:outputFilename(job)}));
  if(makingZip||!workspace||entries.length<2||entries.length>MAX_FILES||active)return;
  makingZip=true;
  zipStatus.hidden=false;
  zipStatus.textContent='Preparing completed outputs on this device…';
  syncControls();
  try{
    const {makeZip}=await import('./zip.mjs');
    const zip=await makeZip(entries.map(e=>({name:e.name,blob:e.result.outputBlob})),MAX_RESULT_BYTES);
    if(!workspace||entries.length!==jobs.filter(job=>job.result).length||entries.some(e=>!jobs.includes(e.job)||e.job.result!==e.result)){
      zipStatus.hidden=false;
      zipStatus.textContent='The queue changed. Download again to include only current results.';
      return;
    }
    if(archiveUrl){clearTimeout(archiveTimer);URL.revokeObjectURL(archiveUrl);}
    const url=archiveUrl=URL.createObjectURL(zip);
    const link=document.createElement('a');
    link.href=url;
    link.download=entries.some(e=>e.job.data)?'little-machines-outputs.zip':'little-machines-lab-outputs.zip';
    document.body.append(link);
    try{link.click();}
    finally{link.remove();archiveTimer=setTimeout(()=>{URL.revokeObjectURL(url);archiveUrl=null;},30000);}
    zipStatus.textContent='ZIP requested: '+entries.length+' completed outputs. '+
      (entries.some(e=>e.job.data)?'See each file’s validation notes.':'Fidelity remains unverified.');
  }catch{
    zipStatus.hidden=false;
    zipStatus.textContent='Could not build the ZIP. Individual downloads are still available.';
  }finally{
    makingZip=false;
    syncControls();
  }
});
element('quick').onclick = () => chooseMode(false);
element('workspace').onclick = () => chooseMode(true);
useBatch.onclick = () => { chooseMode(true); source.focus(); };
allowLab.onchange = () => {
  element('routing-title').textContent = allowLab.checked ? 'Manual laboratory routing' : 'Conversion options';
  syncControls();
};
convertButton.onclick = () => {
  for (const job of jobs) if (job.state === 'ready' && jobRoute(job)) enqueue(job);
  pump();
  syncControls();
};
cancelButton.onclick = () => {
  for (const job of jobs) {
    if (job.state === 'queued') {
      finish(job, 'cancelled', 'Cancelled before processing.', false);
    }
  }
  if (active) finish(active.job, 'cancelled', 'Queue cancelled. No pending output retained.', false);
  syncControls();
};
hybridAvailability=await availability;
initialised=true;
chooseMode(false);
status(includeHybrid&&!hybridAvailability.length?'Core converter ready. CAD rewrite engines unavailable.':'Choose a source file.');
document.documentElement.dataset.ready='true';
