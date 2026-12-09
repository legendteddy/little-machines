import assert from 'node:assert/strict';
import {test} from 'node:test';
import {detectFormat, INPUT_LIMIT, routesFor, runOperation} from './operations.mjs';

const encode = string => new TextEncoder().encode(string);
const svg = [
  '<svg xmlns="http://www.w3.org/2000/svg" width="50mm" height="50mm" viewBox="0 0 50 50">',
  '<circle cx="5" cy="10" r="3" fill="none" stroke="black"/></svg>',
].join('');

test('detection is bounded and uses signatures rather than filenames', () => {
  assert.equal(detectFormat(encode('  <svg/>')), 'svg');
  assert.equal(detectFormat(encode('0\r\nSECTION\r\n2\r\nHEADER\r\n')), 'dxf');
  assert.equal(detectFormat(encode('AutoCAD Binary DXF')), 'dxf');
  assert.equal(detectFormat(encode('AC1015')), 'dwg');
  assert.equal(detectFormat(encode(' '.repeat(4096) + '<svg>')), null);
  assert.equal(detectFormat(encode('document.dxf')), null);
});

test('Smart mode excludes both Lab routes and DWG has no callable route', async () => {
  assert.deepEqual(routesFor('svg', 'node'), []);
  assert.deepEqual(routesFor('dwg', 'browser-worker', {includeLab: true}), []);
  assert.deepEqual(routesFor('svg', 'unknown-runtime', {includeLab: true}), []);
  await assert.rejects(runOperation({operation: 'svg-dxf', bytes: encode(svg).buffer}, 'node'),
    {category: 'unsupported', code: 'ROUTE_UNAVAILABLE'});
});

test('structured results contain DXF readback evidence and opt-in hashes', async () => {
  const result = await runOperation({
    operation: 'svg-dxf', bytes: encode(svg).buffer, includeLab: true, checksum: true,
  }, 'node');
  assert.equal(result.format, 'dxf');
  assert.deepEqual(result.bounds, [2, 37, 8, 43]);
  assert.equal(result.entityCount, 1);
  assert.equal(result.record.validation.status, 'unverified');
  assert.match(result.record.validation.checks[0], /readback matched/);
  assert.match(result.record.input.sha256, /^[a-f0-9]{64}$/);
  const reciprocal = await runOperation({
    operation: 'dxf-svg', bytes: result.output.buffer, includeLab: true,
  }, 'node');
  assert.equal(reciprocal.preview, reciprocal.output);
  assert.equal(reciprocal.record.output.sha256, undefined);
});

test('oversized, invalid and mismatched data have structured failures', async () => {
  await assert.rejects(runOperation({bytes: new ArrayBuffer(INPUT_LIMIT + 1)}, 'node'), {code: 'INPUT_SIZE'});
  await assert.rejects(runOperation({
    operation: 'svg-dxf', bytes: encode('<svg onload="alert(1)"/>').buffer, includeLab: true,
  }, 'node'), {category: 'invalid-input', code: 'SVG_ROOT'});
  await assert.rejects(runOperation({
    operation: 'dxf-svg', bytes: encode(svg).buffer, includeLab: true,
  }, 'node'), {code: 'ROUTE_UNAVAILABLE'});
});
