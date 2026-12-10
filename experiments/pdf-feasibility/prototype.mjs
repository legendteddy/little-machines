// SPDX-License-Identifier: GPL-3.0-or-later
import {limits, pageSelection} from './contract.mjs';
const get = name => document.getElementById(name);
const workerBase = new URL('.', import.meta.url);
let docs = [], jobId = 0, worker, timer, loader, busy = false, outputUrl, previewUrl, reviewed = false;
let engineAsset, rejectLoad;
const status = (text, state = 'info') => {
  const node = get('status');
  node.dataset.state = state;
  if (node.textContent !== text) node.textContent = text;
};

function loadEngine() {
  if (engineAsset) return Promise.resolve(engineAsset.slice(0));
  return new Promise((resolve, reject) => {
    loader = new Worker(new URL('prototype-assets.worker.js', workerBase));
    rejectLoad = reject;
    loader.onerror = loader.onmessageerror = () => reject(Error('The PDF engine could not load.'));
    loader.onmessage = ({data}) => {
      const bytes = data?.wasm;
      if (!(bytes instanceof ArrayBuffer) || !bytes.byteLength || bytes.byteLength > 3 * 1024 * 1024)
        return reject(Error('The PDF engine could not load.'));
      // Cache only immutable engine bytes for this page. The asset worker never
      // receives a document, and each job gets a transferable copy.
      engineAsset = bytes;
      resolve(engineAsset.slice(0));
    };
  });
}

function clearDownload() {
  if (outputUrl) URL.revokeObjectURL(outputUrl);
  outputUrl = null;
  get('download').removeAttribute('href');
  get('download').hidden = true;
}

function clearPreview() {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  get('thumbnail').removeAttribute('src');
  get('thumbnail').hidden = true;
}

function stop() {
  jobId++;
  clearTimeout(timer);
  timer = null;
  worker?.terminate();
  loader?.terminate();
  rejectLoad?.(Error('Cancelled.'));
  rejectLoad = null;
  worker = loader = null;
  busy = false;
}

function plan() {
  if (!reviewed) throw Error('Select and inspect a PDF first.');
  if (get('mode').value === 'extract') {
    if (docs.length !== 1) throw Error('Choose one document for extraction.');
    return pageSelection(get('pages').value, docs[0].info.pages.length).map(n => docs[0].info.pages[n - 1]);
  }
  if (docs.length < 2) throw Error('Choose at least two documents to merge.');
  return docs.flatMap(d => d.info.pages);
}

function redraw(focus = null) {
  const list = get('documents');
  list.replaceChildren();
  docs.forEach((doc, i) => {
    const row = document.createElement('li');
    const name = document.createElement('span');
    name.textContent = doc.file.name + (doc.info ? ' · ' + doc.info.pages.length + ' pages' : '');
    row.append(name);
    const buttons = document.createElement('div');
    buttons.className = 'ordering';
    for (const [label, delta] of [['Move up', -1], ['Move down', 1]]) {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = label;
      b.setAttribute('aria-label', label + ': ' + doc.file.name);
      b.disabled = busy || i + delta < 0 || i + delta >= docs.length;
      b.addEventListener('click', () => {
        [docs[i], docs[i + delta]] = [docs[i + delta], docs[i]];
        clearDownload();
        clearPreview();
        redraw({index: i + delta, label});
        status(doc.file.name + ' moved to position ' + (i + delta + 1) + '.');
      });
      if (docs.length > 1) buttons.append(b);
    }
    if (buttons.children.length) row.append(buttons);
    list.append(row);
    if (focus?.index === i) {
      const orderButtons = [...buttons.children];
      (orderButtons.find(b => !b.disabled && b.textContent === focus.label) ??
        orderButtons.find(b => !b.disabled))?.focus();
    }
  });
  get('range').hidden = get('mode').value !== 'extract';
  get('review').hidden = !reviewed;
  get('omission').hidden = !docs.some(d => d.info?.metadataOmitted);
  const geometry = get('geometry');
  geometry.replaceChildren();
  let valid = false, issue = '';
  try {
    const pages = plan();
    valid = true;
    get('page-count').textContent = pages.length + (pages.length === 1 ? ' page in output' : ' pages in output');
    pages.slice(0, 12).forEach((p, i) => {
      const li = document.createElement('li');
      li.textContent = 'Output ' + (i + 1) + ' · Source page ' + p.number + ' · ' +
        (p.crop[2] - p.crop[0]) + ' × ' + (p.crop[3] - p.crop[1]) + ' pt · ' + p.rotation + '°';
      geometry.append(li);
    });
    if (pages.length > 12) {
      const li = document.createElement('li');
      li.textContent = 'Showing the first 12 pages.';
      geometry.append(li);
    }
  } catch (e) {
    issue = reviewed ? e.message : '';
    get('page-count').textContent = issue;
  }
  get('start').disabled = !valid || busy;
  get('preview-page').disabled = !valid || busy;
  get('cancel').disabled = !busy;
  get('mode').disabled = busy;
  get('pages').disabled = busy;
  get('pages').setAttribute('aria-invalid', String(Boolean(issue) && get('mode').value === 'extract'));
  return issue;
}

function start(operation, page = null) {
  stop();
  if (operation === 'preview') clearPreview();
  else clearDownload();
  const id = jobId, sources = operation === 'preview' ? [docs[0].file] : docs.map(item => item.file);
  busy = true;
  redraw();
  status(operation === 'inspect' ? 'Checking PDF structure…' : operation === 'preview' ? 'Preparing page preview…' : 'Copying pages…');
  const fail = message => {
    if (id !== jobId) return;
    stop();
    redraw();
    status(message, 'error');
  };
  timer = setTimeout(() => fail('The PDF job exceeded the 12-second limit.'), 12000);
  const engine = loadEngine();
  Promise.all([engine, Promise.all(sources.map(file => file.arrayBuffer()))]).then(([wasm, files]) => {
    if (id !== jobId) return;
    loader?.terminate();
    loader = null;
    rejectLoad = null;
    worker = new Worker(new URL('engine.worker.js', workerBase));
    worker.onerror = () => fail('The browser could not finish this PDF job.');
    worker.onmessage = ({data}) => {
      if (id !== jobId) return;
      if (data.error) return fail(operation === 'preview' ?
        'Preview unavailable. ' + data.error + ' You can still create the PDF.' : data.error);
      if (operation === 'preview' && data.preview instanceof ArrayBuffer) {
        worker.terminate();
        worker = new Worker(new URL('thumbnail.worker.mjs', workerBase), {type:'module'});
        worker.onerror = () => fail('Page preview is unavailable. You can still create the PDF.');
        worker.onmessage = ({data}) => {
          if (id !== jobId || data?.type !== 'thumbnail') return;
          if (!(data.png instanceof Blob) || data.png.size > 600000) {
            fail('Page preview is unavailable within the limits. You can still create the PDF.');
            return;
          }
          stop();
          previewUrl = URL.createObjectURL(data.png);
          get('thumbnail').src = previewUrl;
          get('thumbnail').hidden = false;
          redraw();
          status('Page preview ready.');
        };
        worker.postMessage({type:'render', bytes:data.preview}, [data.preview]);
        return;
      }
      stop();
      if (operation === 'inspect') {
        docs.forEach((d, i) => d.info = data.counts[i]);
        reviewed = true;
        if (docs.length === 1) {
          const count = docs[0].info.pages.length;
          get('pages').value = count === 1 ? '1' : '1-' + count;
        }
        status('PDF review ready.');
      } else if (data.pdf instanceof ArrayBuffer) {
        const link = get('download');
        outputUrl = URL.createObjectURL(new Blob([data.pdf], {type:'application/pdf'}));
        link.href = outputUrl;
        link.download = operation === 'merge' ? 'merged.pdf' : 'extracted.pdf';
        link.hidden = false;
        status('PDF ready to download.');
      }
      redraw();
    };
    worker.postMessage({wasm, files, operation, selection: page === null ? get('pages').value : String(page)}, [wasm, ...files]);
  }).catch(error => fail(error.message));
}

get('files').addEventListener('change', event => {
  stop();
  clearDownload();
  clearPreview();
  const files = Array.from(event.target.files);
  reviewed = false;
  docs = [];
  let bytes = 0;
  if (files.length > limits.files || files.some(f => !f.size || f.size > limits.file || (bytes += f.size) > limits.aggregate)) {
    redraw();
    status('Choose nonempty PDFs within the stated size and file limits.');
    return;
  }
  docs = files.map(file => ({file}));
  get('mode').value = docs.length > 1 ? 'merge' : 'extract';
  get('pages').value = '';
  if (docs.length) start('inspect');
  else { redraw(); status('No files selected.'); }
});
function updateOutputSettings() {
  const changedOutput = Boolean(outputUrl || previewUrl);
  clearDownload();
  clearPreview();
  const issue = redraw();
  if (issue) status(issue, 'error');
  else if (reviewed && (changedOutput || get('status').dataset.state === 'error'))
    status('Settings updated. Create a PDF to download the new selection.');
}
get('mode').addEventListener('change', updateOutputSettings);
get('pages').addEventListener('input', updateOutputSettings);
get('preview-page').addEventListener('click', () => {
  try { start('preview', plan()[0].number); }
  catch (e) { status(e.message); }
});
get('start').addEventListener('click', () => {
  try { plan(); start(get('mode').value); }
  catch (e) { status(e.message); }
});
get('cancel').addEventListener('click', () => {
  stop();
  clearDownload();
  if (!reviewed) {
    // Reset the input so the user can reselect the same documents after cancelling review.
    get('files').value = '';
    docs = [];
  }
  redraw();
  status('Cancelled. The original files were not changed.');
});
window.addEventListener('pagehide', () => { stop(); engineAsset = null; clearDownload(); clearPreview(); });
