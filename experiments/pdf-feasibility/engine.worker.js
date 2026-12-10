// SPDX-License-Identifier: GPL-3.0-or-later
// Feasibility only. The product build does not serve this worker.
importScripts('qpdf-core.js');
let running = false;
self.onmessage = async ({data}) => {
  if (running) return;
  running = true;
  try {
    const {limits, readStructure, pageSelection} = await import('./contract.mjs');
    const {wasm, files, operation, selection} = data;
    if (!(wasm instanceof ArrayBuffer) || wasm.byteLength > 3 * 1024 * 1024 ||
        !['inspect', 'extract', 'merge', 'preview'].includes(operation) || !Array.isArray(files) ||
        files.length < 1 || files.length > limits.files ||
        (['extract', 'preview'].includes(operation) && files.length !== 1) || (operation === 'merge' && files.length < 2)) {
      throw Error('Invalid PDF job.');
    }
    let total = 0;
    for (const file of files) {
      if (!(file instanceof ArrayBuffer) || file.byteLength > limits.file ||
          (total += file.byteLength) > limits.aggregate) throw Error('PDF input exceeds the size limit.');
      const prefix = new TextDecoder('ascii').decode(new Uint8Array(file, 0, Math.min(10, file.byteLength)));
      if (!/^%PDF-(?:1\.[0-7]|2\.0)(?:\r|\n)/u.test(prefix)) throw Error('This is not a supported PDF.');
    }
    const inspectArgs = ['--json=2', '--json-key=pages', '--json-key=qpdf', '--json-stream-data=none'];
    const parserArgs = ['--suppress-recovery', '--global', '--parser-max-nesting=64',
      '--parser-max-container-size=12000', '--parser-max-container-size-damaged=4000',
      '--parser-max-errors=2', '--max-stream-filters=4', '--'];
    async function call(args, inputs, output, limit, read) {
      let issue = false;
      const core = await createQpdfCore({
        // The generated core uses wasmBinary with this build's CSP-disabled fetch.
        // Pass the audited bytes (not document data) and fixed virtual paths only.
        wasmBinary: new Uint8Array(wasm),
        print() {},
        printErr() { issue = true; }
      });
      for (const [path, file] of inputs) core.FS.writeFile(path, new Uint8Array(file));
      // Cap writes before the in-memory file can grow, not only before transfer.
      // This relies on the hash-pinned Emscripten MEMFS implementation.
      const node = core.FS.create(output);
      const original = node.stream_ops;
      let exhausted = false, status;
      node.stream_ops = {
        ...original,
        write(stream, buffer, offset, length, position, canOwn) {
          if (!Number.isSafeInteger(position) || position < 0 || length < 0 || length > limit - position) {
            exhausted = true;
            throw Error('Output write budget exceeded.');
          }
          return original.write(stream, buffer, offset, length, position, canOwn);
        }
      };
      try { status = core.callMain([...parserArgs, ...args]); }
      catch (e) {
        if (exhausted) throw Error('The PDF exceeded a processing or output limit.');
        if (typeof e.status !== 'number') throw Error('PDF processing stopped within the engine.');
        status = e.status;
      }
      if (exhausted || core.FS.lookupPath(output).node !== node) throw Error('The PDF exceeded the output write budget.');
      if (status !== 0 || issue) throw Error('The PDF is damaged, encrypted, or outside the supported profile.');
      const stat = core.FS.stat(output);
      if (stat.size <= 0 || stat.size > limit) throw Error('The PDF exceeded a processing or output limit.');
      return read(core.FS.readFile(output));
    }
    const inputs = files.map((file, i) => ['/file-' + i + '.pdf', file]);
    const counts = [];
    let pages = 0;
    for (const entry of inputs) {
      const structure = await call([...inspectArgs, entry[0], '/structure.json'],
        [entry], '/structure.json', limits.structure, bytes => {
          return readStructure(JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(bytes)));
        });
      if ((pages += structure.pages.length) > limits.pages) throw Error('Too many PDF pages in this job.');
      counts.push(structure);
    }
    if (operation === 'inspect') {
      self.postMessage({counts});
      return;
    }
    if (operation === 'preview') {
      const requested = pageSelection(selection, counts[0].pages.length);
      if (requested.length !== 1) throw Error('Choose one page for preview.');
      const normalized = await call(['--empty', '--stream-data=uncompress', '--decode-level=all',
        '--object-streams=disable', '--externalize-inline-images', '--ii-min-bytes=0',
        '--pages', inputs[0][0], String(requested[0]), '--', '/out.pdf'],
      inputs, '/out.pdf', limits.preview, bytes => bytes.buffer);
      const checked = await call([...inspectArgs, '/out.pdf', '/structure.json'], [['/out.pdf', normalized]],
        '/structure.json', limits.structure, bytes =>
          readStructure(JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(bytes)), {preview:true}));
      if (checked.pages.length !== 1) throw Error('Preview did not pass the one-page check.');
      self.postMessage({preview:normalized}, [normalized]);
      return;
    }
    const chosen = operation === 'extract' ? pageSelection(selection, counts[0].pages.length) : null;
    const plan = inputs.flatMap(([name], i) => [name, chosen ? chosen.join(',') : '1-' + counts[i].pages.length]);
    const result = await call(['--empty', '--stream-data=preserve', '--pages', ...plan, '--', '/out.pdf'],
      inputs, '/out.pdf', limits.output, bytes => bytes.buffer);
    const resultStructure = await call([...inspectArgs, '/out.pdf', '/structure.json'], [['/out.pdf', result]],
      '/structure.json', limits.structure, bytes => readStructure(JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(bytes))));
    const expected = chosen ? chosen.map(index => counts[0].pages[index - 1]) : counts.flatMap(doc => doc.pages);
    const geometry = page => JSON.stringify([page.media, page.crop, page.rotation]);
    if (resultStructure.pages.length !== expected.length ||
        resultStructure.pages.some((p, i) => geometry(p) !== geometry(expected[i]))) {
      throw Error('Output page geometry or sequence did not pass the structural check.');
    }
    self.postMessage({pdf: result, pages: expected.length}, [result]);
  } catch (e) {
    self.postMessage({error: e instanceof Error ? e.message : 'PDF processing stopped.'});
  } finally {
    self.close();
  }
};
