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
let active = null;
let workspace = false;
const labels = {dxf: 'DXF', svg: 'SVG', dwg: 'DWG', json: 'DXF inspection (JSON)'};
const status = message => { element('status').textContent = message; };
const jobRoute = job => routesFor(job.format, runtime, {includeLab: allowLab.checked,includeHybrid})
  .filter(availableRoute).find(op => op.id === job.target);

function clearResult(job) {
  if (job.failureUrl) URL.revokeObjectURL(job.failureUrl);
  job.failureUrl = null;
  if (!job.result) return;
  for (const url of job.result.urls) URL.revokeObjectURL(url);
  job.result = null;
}

function showDetails() {
  const job = selected;
  element('empty').hidden = Boolean(job);
  element('details').hidden = !job;
  const output = element('download');
  const report = element('report');
  const preview = element('preview');
  if (!job?.result) {
    output.removeAttribute('href');
    report.removeAttribute('href');
    preview.removeAttribute('src');
  }
  const failure = element('failure-report');
  failure.hidden = !job?.failureUrl;
  if (job?.failureUrl) failure.href = job.failureUrl;
  else failure.removeAttribute('href');
  if (!job) return;

  const {result} = job;
  const op = jobRoute(job) ?? (result && routesFor(job.format,runtime,{includeLab:true,includeHybrid}).find(o=>o.id===result.record.operation));
  element('selected-name').textContent = job.file.name;
  element('format').textContent = (labels[job.format] ?? 'Undetermined format') + ' · ' +
    job.file.size.toLocaleString() + ' bytes';
  element('scope').textContent = op?.scope ?? (job.format === 'dwg'
    ? 'DWG remains under separate experimental qualification. Choose an available experimental Lab route explicitly.'
    : job.format ? 'Choose a compatible target to review its supported geometry.' : job.message);
  element('loss').hidden = !op;
  element('loss').textContent = op?.warning ?? '';
  element('result').hidden = !result;
  if (!result) return;

  element('result-summary').textContent = labels[result.format] + ' · ' +
    result.record.output.bytes.toLocaleString() + ' bytes · Unverified fidelity';
  element('checks').textContent = result.record.validation.checks.join('. ') + '.';
  const units = result.format === 'dxf' ? 'mm' : result.record.details.units;
  element('drawing').hidden = !result.previewUrl;
  if (result.bounds) {
    const [minX, minY, maxX, maxY] = result.bounds;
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
  element('warnings').replaceChildren(...result.record.details.warnings.map(warning => {
    const item = document.createElement('li');
    item.textContent = warning;
    return item;
  }));
  if (!result.previewUrl) preview.removeAttribute('src');
  else if (preview.getAttribute('src') !== result.previewUrl) {
    preview.src = result.previewUrl;
    element('drawing').dataset.zoom='fit';
    element('zoom').value='fit';
  }
  const stem = job.file.name.replace(/\.[^.]*$/, '').replace(/[^a-zA-Z0-9_. -]/g, '_').slice(0, 100) || 'drawing';
  output.download = stem + (result.format==='json'?'-inspection.json':'-converted.'+result.format);
  output.textContent=op?.hybrid?'Download unverified Lab candidate':'Download output';
  output.href = result.outputUrl;
  report.download = stem + '-processing-record.json';
  report.href = result.reportUrl;
}

function syncControls() {
  const pending = jobs.some(job => job.state === 'queued');
  const ready=jobs.filter(job=>job.state==='ready'&&jobRoute(job)).length;
  element('queue-count').textContent=jobs.length+' '+(jobs.length===1?'file':'files')+' · '+jobs.filter(j=>j.state==='done').length+' complete';
  convertButton.textContent=ready?'Process '+ready+' '+(ready===1?'file':'files'):'Process ready files';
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
    job.targetSelect.disabled = !allowLab.checked || immovable;
    job.retry.hidden = !['failed', 'cancelled'].includes(job.state) || !jobRoute(job);
    job.cancel.hidden = !immovable;
  }
  showDetails();
}

function chooseMode(useWorkspace) {
  workspace = useWorkspace;
  element('quick').setAttribute('aria-pressed', String(!workspace));
  element('workspace').setAttribute('aria-pressed', String(workspace));
  source.multiple = workspace;
  element('source-label').textContent = workspace ? 'Choose local files' : 'Choose a local file';
  element('capacity').textContent = workspace
    ? 'Up to 12 files, 2 MiB per file and 16 MiB of source files in the workspace.'
    : 'One file at a time, up to 2 MiB.';
  syncControls();
}

function requestFor(job) {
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
    const record = failureRecord(job.request,runtime,issue,{phase,inputBytes:job.file.size,elapsedMs});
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
    const outputUrl = url(new Blob([result.output], {type: result.mime}));
    const previewUrl = result.preview === null ? null : separatePreview ? url(new Blob([result.preview], {type: 'image/svg+xml'})) : outputUrl;
    job.result = {
      format: result.format, bounds: result.bounds, entityCount: result.entityCount, record,
      outputUrl, previewUrl, reportUrl: url(report), urls, bytes,
    };
  } catch (error) {
    for (const value of urls) URL.revokeObjectURL(value);
    throw error;
  }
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
    state: 'detecting', message: 'Detecting format…', target: '', hasTargets: false,
  };
  inspect.textContent = file.name;
  targetSelect.setAttribute('aria-label', 'Target format for ' + file.name);
  for (const button of [retry, cancel, row.querySelector('.remove')]) {
    button.setAttribute('aria-label', button.textContent + ' ' + file.name);
  }
  inspect.onclick = () => { selected = job; syncControls(); };
  targetSelect.onchange = () => {
    clearResult(job);
    job.target = targetSelect.value;
    job.state = job.target ? 'ready' : 'detected';
    job.message = job.target ? 'Ready · Laboratory route' : 'Choose a target.';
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
    job.format = detectFormat(new Uint8Array(prefix));
    const routes = routesFor(job.format, runtime, {includeLab: true,includeHybrid}).filter(availableRoute);
    for (const route of routes) targetSelect.add(new Option((route.title??labels[route.target]) + ' · Lab', route.id));
    job.hasTargets = routes.length > 0;
    job.state = 'detected';
    job.message = job.format ? labels[job.format] + ' detected' : 'Format not recognised';
    if (job.format && !job.hasTargets) job.message += ' · No available route';
  } catch {
    job.state = 'failed';
    job.message = 'Unable to detect the local file format.';
  }
  syncControls();
}

function intake(files){
  if(source.disabled){if(!initialised)status('Preparing converter. Add files when ready.');return;}
  if(!workspace)files=files.slice(0,1);
  const skipped = [];
  let total = jobs.reduce((sum, job) => sum + job.file.size, 0);
  for (const file of files) {
    if (!file.size || file.size > INPUT_LIMIT) {
      skipped.push(file.name + ' must be between 1 byte and 2 MiB.');
    } else if (workspace && (jobs.length >= MAX_FILES || total + file.size > MAX_INPUT_BYTES)) {
      skipped.push('Workspace capacity reached. Remove files to add more.');
      break;
    } else {
      if (!workspace && jobs.length) remove(jobs[0]);
      total += file.size;
      void add(file);
    }
  }
  element('intake-note').textContent = skipped.slice(0, 3).join(' ');
  if (files.length > 0 && jobs.length > 0) status('Review the detected formats and choose targets.');
}
source.addEventListener('change',()=>{const files=[...source.files];source.value='';intake(files);});
const drop=element('drop-zone');
drop.addEventListener('dragover',e=>{if(e.dataTransfer.types.includes('Files')){e.preventDefault();drop.dataset.drag='true';}});
drop.addEventListener('dragleave',e=>{if(!drop.contains(e.relatedTarget))delete drop.dataset.drag;});
drop.addEventListener('drop',e=>{e.preventDefault();delete drop.dataset.drag;intake([...e.dataTransfer.files]);});
document.addEventListener('dragover',e=>{if(e.dataTransfer.types.includes('Files'))e.preventDefault();});
document.addEventListener('drop',e=>{if(e.dataTransfer.files.length)e.preventDefault();});
element('zoom').addEventListener('change',e=>{element('drawing').dataset.zoom=e.target.value;});

element('quick').onclick = () => hybridAvailability=await availability;
initialised=true;
chooseMode(false);
status(includeHybrid&&!hybridAvailability.length?'Core converter ready. CAD rewrite engines unavailable.':'Choose a source file.');
document.documentElement.dataset.ready='true';
element('workspace').onclick = () => chooseMode(true);
allowLab.onchange = () => {
  element('routing-title').textContent = allowLab.checked ? 'Manual laboratory routing' : 'Smart Mode';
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
chooseMode(false);
