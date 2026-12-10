// SPDX-License-Identifier: GPL-3.0-or-later
// Asset-only worker. No message handlers. Never receives documents.
(async () => {
  try {
    const r = await fetch('./qpdf-core.wasm', {credentials:'omit', redirect:'error', referrerPolicy:'no-referrer'});
    if (!r.ok || r.headers.get('content-type')?.split(';')[0] !== 'application/wasm' || !r.body) throw Error();
    const reader = r.body.getReader(), body = new Uint8Array(3 * 1024 * 1024);
    let filled = 0;
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      if (filled + value.length > body.length) { await reader.cancel(); throw Error(); }
      body.set(value, filled);
      filled += value.length;
    }
    const wasm = body.buffer.slice(0, filled);
    self.postMessage({wasm}, [wasm]);
  } catch {
    self.postMessage({error:true});
  } finally {
    self.close();
  }
})();
