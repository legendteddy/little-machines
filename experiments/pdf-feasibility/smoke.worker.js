// SPDX-License-Identifier: GPL-3.0-or-later
// Fixed synthetic smoke harness: no user document, filename or CLI argument input.
importScripts('qpdf-core.js');
self.onmessage = async ({ data: { files, operation } }) => {
  try {
    let blockedWorkerFetch = false;
    await fetch('./qpdf-core.wasm').catch(() => { blockedWorkerFetch = true; });
    if (!blockedWorkerFetch) throw Error('Worker network policy did not block fetch.');
    const t = performance.now();
    const q = await createQpdfCore({ wasmBinary: new Uint8Array(files[0]), print() {}, printErr() {} });
    const initMs = Math.round(performance.now() - t);
    q.FS.writeFile('/first.pdf', new Uint8Array(files[1]));
    q.FS.writeFile('/second.pdf', new Uint8Array(files[2]));
    const plan = operation === 'extract' ? ['/first.pdf', '2,1,3'] : ['/second.pdf', '1-2', '/first.pdf', '1-3'];
    let code;
    try {
      code = q.callMain(['--suppress-recovery', '--global', '--parser-max-nesting=64',
        '--parser-max-container-size=12000', '--parser-max-errors=2', '--max-stream-filters=4',
        '--', '--empty', '--stream-data=preserve', '--pages', ...plan, '--', '/out.pdf']);
    } catch (e) {
      if (typeof e.status !== 'number') throw e;
      code = e.status;
    }
    if (code !== 0) throw Error('QPDF exited with code ' + code);
    const size = q.FS.stat('/out.pdf').size;
    if (size <= 0 || size > 8 * 1024 * 1024) throw Error('Output exceeds experiment bound.');
    const pdf = q.FS.readFile('/out.pdf').buffer;
    self.postMessage({ pdf, blockedWorkerFetch, initMs, engineMs: Math.round(performance.now() - t) }, [pdf]);
  } catch (e) {
    self.postMessage({ error: e.message });
  }
};
