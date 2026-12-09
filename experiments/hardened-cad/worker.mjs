import createModule from '/engine.mjs';

try {
  const mod = await createModule();
  let used = false;
  self.onmessage = ({data}) => {
    try {
      if (used) throw Error('Single-use worker');
      used = true;
      const {bytes: input, operation} = data instanceof ArrayBuffer
        ? {bytes: data, operation: 'dwg-dxf'}
        : data ?? {};
      if (operation !== 'dwg-dxf' && operation !== 'dxf-dwg') throw Error('Operation');
      if (!(input instanceof ArrayBuffer) || input.byteLength < 6 || input.byteLength > 2 * 1024 * 1024) {
        throw Error('Input bounds');
      }
      const bytes = new Uint8Array(input);
      const reverse = operation === 'dxf-dwg';
      const prefix = new TextDecoder().decode(bytes.subarray(0, reverse ? 1024 : 6));
      if (reverse ? !/^\s*0\s*\r?\nSECTION\s*\r?\n\s*2\s*\r?\nHEADER\s*\r?\n/.test(prefix)
                  : !/^AC10[0-9]{2}$/.test(prefix)) throw Error('Signature');

      const inputPath = reverse ? '/input.dxf' : '/input.dwg';
      const outputPath = reverse ? '/output.dwg' : '/output.dxf';
      mod.FS.writeFile(inputPath, bytes);
      self.postMessage({kind: 'started'});
      const status = reverse ? mod._lm_dxf_to_dwg() : mod._lm_dwg_to_dxf();
      if (status !== 0) {
        self.postMessage({kind: 'failed', status});
        return;
      }
      const {size} = mod.FS.stat(outputPath);
      if (!size || size > 16 * 1024 * 1024) throw Error('Output bounds');
      const output = mod.FS.readFile(outputPath);
      if (reverse && new TextDecoder().decode(output.subarray(0, 6)) !== 'AC1015') {
        throw Error('Output signature');
      }
      self.postMessage({kind: 'converted', output, heapBytes: mod.HEAPU8.byteLength}, [output.buffer]);
    } catch (error) {
      self.postMessage({kind: 'failed', message: String(error)});
    }
  };
  self.postMessage({kind: 'ready'});
} catch (error) {
  self.postMessage({kind: 'init-failed', message: String(error)});
}
