// Experimental worker, not production hardening.
let engine;
try {
  const { LibreDwg } = await import('/engine.js');
  engine = await LibreDwg.create(new URL('/wasm/', self.location.href).href);
  self.postMessage({kind:'ready'});
} catch (error) {
  self.postMessage({kind:'init-failed',message:String(error)});
  throw error;
}
self.onmessage = ({data}) => {
  try {
    const bytes = new Uint8Array(data);
    if (bytes.length < 6 || bytes.length > 2 * 1024 * 1024 ||
        !/^AC10[0-9]{2}$/.test(new TextDecoder().decode(bytes.subarray(0,6)))) {
      self.postMessage({kind:'rejected', code:'INPUT_SIGNATURE_OR_SIZE'});
      return;
    }
    const start = performance.now();
    const result = engine.dwg_write_dxf(data);
    if (!(result instanceof Uint8Array) || !result.length) throw new Error('No output');
    const output = Uint8Array.from(result);
    self.postMessage({kind:'converted', output, elapsedMs:performance.now()-start}, [output.buffer]);
  } catch {
    self.postMessage({kind:'failed', code:'ENGINE_FAILURE'});
  }
};
