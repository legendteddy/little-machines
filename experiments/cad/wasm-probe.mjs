// Bounded Node feasibility probe; not a public converter.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { Dwg_File_Type, LibreDwg } from '@mlightcad/libredwg-web';

const [syntheticDxf, sourceDwg, outputDxf] = process.argv.slice(2);
assert(syntheticDxf && sourceDwg && outputDxf);
const wasmDir = resolve('node_modules/@mlightcad/libredwg-web/wasm') + '/';
const engine = await LibreDwg.create(wasmDir);
function bytes(path) {
  const buffer = readFileSync(path);
  return buffer.buffer.slice(buffer.byteOffset, buffer.byteOffset + buffer.byteLength);
}
const ptr = engine.dwg_read_data(bytes(syntheticDxf), Dwg_File_Type.DXF);
assert(ptr, 'DXF read returned no pointer');
try {
  const {database, stats} = engine.convertEx(ptr);
  assert.equal(database.entities.length, 5, 'DXF entity count differs');
  assert.equal(stats.unknownEntityCount, 0, 'Unknown DXF entities');
  console.log('DXF parse smoke check passed');
} finally {
  engine.dwg_free(ptr);
}
const dwg = bytes(sourceDwg);
assert.equal(Buffer.from(dwg).subarray(0,6).toString(), 'AC1015');
const start = performance.now();
const output = engine.dwg_write_dxf(dwg);
assert(output instanceof Uint8Array && output.length > 0, 'No DXF bytes returned');
writeFileSync(outputDxf, output, {flag:'wx'});
console.log(JSON.stringify({operation:'DWG-to-DXF',elapsedMs:performance.now()-start,outputBytes:output.length,validation:'pending independent DXF check'}));
