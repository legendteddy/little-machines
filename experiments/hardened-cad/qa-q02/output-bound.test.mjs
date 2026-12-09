// SPDX-License-Identifier: GPL-3.0-or-later
// Node simulation ONLY: not a generated Emscripten module or native/browser measurement.
import test from 'node:test';
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {installOutputBound, OUTPUT_LIMIT} from './output-bound.mjs';

function simulatedFS(path = '/output.dxf') {
  const node = {path, mode: 0x8000, usedBytes: 0, contents: new Uint8Array(0)};
  const stream = {node, position: 0, seekable: true, isAppend: 0};
  let calls = 0;
  const FS = {
    isFile(mode) { return mode === 0x8000; },
    getPath(n) { return n.path; },
    write(s, buffer, offset, length, position, canOwn) {
      calls++;
      if (!this.isFile(s.node.mode)) return length;
      assert.equal(canOwn, false);
      if (s.seekable && s.isAppend) s.position = s.node.usedBytes;
      const seeking = position !== undefined;
      const p = seeking ? position : s.position;
      const end = p + length;
      if (end > s.node.contents.length) {
        // Growth-model proxy based on Emscripten 6.0.0 libmemfs.js:110-123.
        const prev = s.node.contents.length;
        const capacity = Math.max(end, Math.floor(prev * (prev < 1048576 ? 2 : 1.125)), prev ? 256 : 0);
        const storage = new Uint8Array(capacity);
        storage.set(s.node.contents.subarray(0, s.node.usedBytes));
        s.node.contents = storage;
      }
      s.node.contents.set(buffer.subarray(offset, offset + length), p);
      s.node.usedBytes = Math.max(s.node.usedBytes, end);
      if (!seeking) s.position = end;
      return length;
    },
    doTruncate(s, n, length) {
      calls++;
      const data = new Uint8Array(length);
      data.set(n.contents.subarray(0, Math.min(length, n.usedBytes)));
      n.contents = data;
      n.usedBytes = length;
    },
    mmap() { calls++; },
    msync() { calls++; },
  };
  return {FS, stream, node, calls: () => calls};
}
function job(limit=16, path='/output.dxf') {
  const f = simulatedFS(path);
  return {...f, bound: installOutputBound(f.FS, path, limit)};
}
function bytes(n) { return new Uint8Array(n).fill(65); }

test('exact limit, then one-byte overflow before backing write; sticky', () => {
  const {FS, stream, node, calls, bound} = job();
  assert.equal(FS.write(stream, bytes(16), 0, 16), 16);
  bound.assertUsable(0);
  assert.throws(() => FS.write(stream, bytes(1), 0, 1), /limit/);
  assert.equal(calls(), 1);
  assert.equal(node.usedBytes, 16);
  assert.throws(() => bound.assertUsable(0), /containment/);
  assert.throws(() => FS.doTruncate(stream, node, 0), /containment/);
});
test('sparse and non-finite positions cannot allocate', () => {
  for (const p of [17, Infinity, NaN, -1, Number.MAX_SAFE_INTEGER]) {
    const {FS, stream, calls} = job();
    assert.throws(() => FS.write(stream, bytes(1), 0, 1, p));
    assert.equal(calls(), 0);
  }
});
test('append uses EOF and explicit positional overwrite remains bounded', () => {
  const {FS, stream, node, calls} = job();
  FS.write(stream, bytes(16), 0, 16);
  stream.isAppend = 1024;
  stream.position = 0;
  assert.equal(FS.write(stream, bytes(1), 0, 1, 0), 1);
  assert.equal(node.usedBytes, 16);
  assert.throws(() => FS.write(stream, bytes(1), 0, 1), /limit/);
  assert.equal(calls(), 2);
});
test('truncate rejects expansion before backing allocation', () => {
  const {FS, stream, node, calls} = job();
  FS.doTruncate(stream, node, 16);
  assert.throws(() => FS.doTruncate(stream, node, 17), /limit/);
  assert.equal(calls(), 1);
});
test('mmap and msync are disallowed for regular files', () => {
  for (const method of ['mmap', 'msync']) {
    const {FS, stream, calls, bound} = job();
    assert.throws(() => FS[method](stream), /not supported/);
    assert.equal(calls(), 0);
    assert.throws(() => bound.assertUsable(0));
  }
});
test('unexpected regular-file write rejected; non-file stream allowed', () => {
  const {FS, stream, calls} = job();
  const tty = {...stream, node: {mode: 0x2000, path: '/dev/stdout'}};
  assert.equal(FS.write(tty, bytes(1), 0, 1), 1);
  stream.node.path = '/input.dwg';
  assert.throws(() => FS.write(stream, bytes(1), 0, 1), /Unexpected/);
  assert.equal(calls(), 1);
});
test('invalid write buffer ranges fail before delegation', () => {
  for (const [offset,length] of [[0,2],[-1,1],[2,0],[0,-1],[0,NaN]]) {
    const {FS, stream, calls} = job();
    assert.throws(() => FS.write(stream, bytes(1), offset, length));
    assert.equal(calls(), 0);
  }
});
test('reverse path, nonzero native status and fresh-module recovery', () => {
  const first = job(16, '/output.dwg');
  first.FS.write(first.stream, bytes(6), 0, 6, 0, true);
  assert.throws(() => first.bound.assertUsable(4), /Nonzero native status/);
  assert.throws(() => first.bound.assertUsable(0), /Nonzero native status/);
  const fresh = job(16, '/output.dwg');
  fresh.FS.write(fresh.stream, bytes(6), 0, 6);
  fresh.bound.assertUsable(0);
  assert.equal(fresh.node.usedBytes, 6);
});
test('unsupported FS API rejected without installing', () => {
  const {FS} = simulatedFS();
  delete FS.doTruncate;
  assert.throws(() => installOutputBound(FS, '/output.dxf'), /Unsupported FS API/);
});
test('16 MiB repeated-write expansion proxy records real Node snapshots', () => {
  const {FS, stream, calls, bound} = job(OUTPUT_LIMIT);
  const chunk = bytes(65536);
  const before = process.memoryUsage();
  const t = performance.now();
  for (let i=0; i<256; i++) FS.write(stream, chunk, 0, chunk.length);
  const atLimit = process.memoryUsage();
  assert.throws(() => FS.write(stream, chunk, 0, 1), /limit/);
  assert.equal(calls(), 256);
  const metrics = bound.metrics();
  assert.equal(metrics.maxEnd, OUTPUT_LIMIT);
  assert.ok(metrics.peakCapacity <= Math.ceil(OUTPUT_LIMIT * 1.125));
  console.log(JSON.stringify({kind:'node-memfs-growth-simulation', node:process.version,
    ...metrics, elapsedMs:performance.now()-t, before, atLimit,
    caveat:'Snapshots and simulated backing storage only; not browser/wasm peak'}));
});

test('delegated write errors and short writes invalidate output', () => {
  for (const failure of [() => { throw Error('allocation failure'); }, () => 0]) {
    const {FS, stream} = simulatedFS();
    FS.write = failure;
    const bound = installOutputBound(FS, '/output.dxf', 16);
    assert.throws(() => FS.write(stream, bytes(1), 0, 1));
    assert.throws(() => bound.assertUsable(0), /containment/);
  }
});
test('delegated truncate errors and mismatched lengths invalidate output', () => {
  for (const failure of [() => { throw Error('allocation failure'); }, () => {}]) {
    const {FS, stream, node} = simulatedFS();
    FS.doTruncate = failure;
    const bound = installOutputBound(FS, '/output.dxf', 16);
    assert.throws(() => FS.doTruncate(stream, node, 1));
    assert.throws(() => bound.assertUsable(0), /containment/);
  }
});
