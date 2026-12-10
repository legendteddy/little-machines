// SPDX-License-Identifier: GPL-3.0-or-later
const button = document.querySelector('button');
const result = document.querySelector('#result');
button.addEventListener('click', async () => {
  button.disabled = true;
  result.textContent = '';
  const operation = document.querySelector('#operation').value;
  let worker, timer;
  try {
    const t = performance.now();
    // Only fixed synthetic fixtures are fetched, never user document data.
    const files = await Promise.all(['qpdf-core.wasm', 'mupdf.pdf', 'reportlab.pdf'].map(async name => {
      const response = await fetch(name);
      if (!response.ok) throw Error(name);
      return response.arrayBuffer();
    }));
    const { pdf, ...timings } = await new Promise((resolve, reject) => {
      worker = new Worker('smoke.worker.js');
      timer = setTimeout(() => reject(Error('Engine timed out.')), 10000);
      worker.onerror = () => reject(Error('Engine worker failed.'));
      worker.onmessage = ({ data }) => data.pdf ? resolve(data) : reject(Error(data.error));
      worker.postMessage({ files, operation }, files);
    });
    result.textContent = JSON.stringify({ ms: Math.round(performance.now() - t), ...timings });
    const url = URL.createObjectURL(new Blob([pdf], { type: 'application/pdf' }));
    const download = document.createElement('a');
    download.href = url;
    download.download = operation + '.pdf';
    download.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (e) {
    result.textContent = e.message;
  } finally {
    clearTimeout(timer);
    worker?.terminate();
    button.disabled = false;
  }
});
