// SPDX-License-Identifier: GPL-3.0-or-later
// Experimental legacy Emscripten FS write-bound adapter. Not wired into the Lab bridge.
// Install after loading input and before invoking native code. Disposable module only.
// The caller must discard the module and all output on ANY exception/nonzero status.
export const OUTPUT_LIMIT = 16 * 1024 * 1024;
export function installOutputBound(FS, outputPath, limit = OUTPUT_LIMIT) {
  if (!['/output.dxf', '/output.dwg'].includes(outputPath)
      || !Number.isSafeInteger(limit) || limit < 1 || limit > OUTPUT_LIMIT)
    throw Error('Invalid output-bound configuration');
  for (const method of ['write', 'doTruncate', 'mmap', 'msync', 'isFile', 'getPath'])
    if (typeof FS[method] !== 'function') throw Error('Unsupported FS API: ' + method);
  let breach = null;
  let maxEnd = 0;
  let peakCapacity = 0;
  let acceptedWrites = 0;
  const reject = reason => {
    breach ??= reason;
    throw Error('Output containment: ' + breach);
  };
  const healthy = () => { if (breach !== null) reject(breach); };
  function output(node) {
    healthy();
    if (!node || !Number.isSafeInteger(node.mode)) reject('Unknown file node');
    if (!FS.isFile(node.mode)) return false; // e.g. stdio; not a memory/log bound
    if (FS.getPath(node) !== outputPath) reject('Unexpected regular-file mutation');
    return true;
  }
  function checkEnd(position, length) {
    if (!Number.isSafeInteger(position) || position < 0 ||
        !Number.isSafeInteger(length) || length < 0 ||
        position > limit || length > limit - position)
      reject('Output size limit');
    return position + length;
  }
  function observe(node, end) {
    if (!Number.isSafeInteger(node.usedBytes) || node.usedBytes < 0 ||
        node.usedBytes > limit) reject('Unexpected MEMFS logical size');
    const capacity = node.contents?.byteLength ?? 0;
    if (!Number.isSafeInteger(capacity) || capacity < node.usedBytes)
      reject('Unexpected MEMFS storage');
    // Observe, do not claim this check bounds allocations before they occur.
    peakCapacity = Math.max(peakCapacity, capacity);
    maxEnd = Math.max(maxEnd, end, node.usedBytes);
  }
  const write = FS.write;
  FS.write = function(stream, buffer, offset, length, position, canOwn) {
    if (!output(stream?.node)) return write.call(this, stream, buffer, offset, length, position, canOwn);
    // libfs.js: explicit offset wins; implicit O_APPEND seeks to EOF.
    if (typeof stream.isAppend !== 'number' && typeof stream.isAppend !== 'boolean')
      reject('Unknown append semantics');
    const start = position !== undefined ? position :
      stream.seekable && stream.isAppend ? stream.node.usedBytes : stream.position;
    const end = checkEnd(start, length);
    if (!buffer || !Number.isSafeInteger(buffer.length) ||
        !Number.isSafeInteger(offset) || offset < 0 || offset > buffer.length ||
        length > buffer.length - offset) reject('Invalid write buffer range');
    // Never retain a caller-owned backing ArrayBuffer as MEMFS storage.
    let result;
    try { result = write.call(this, stream, buffer, offset, length, position, false); }
    catch (error) { breach ??= 'Delegated output write failed'; throw error; }
    if (result !== length) reject('Short output write');
    observe(stream.node, end);
    acceptedWrites++;
    return result;
  };
  const doTruncate = FS.doTruncate;
  FS.doTruncate = function(stream, node, length) {
    if (!output(node)) return doTruncate.call(this, stream, node, length);
    const end = checkEnd(0, length);
    let result;
    try { result = doTruncate.call(this, stream, node, length); }
    catch (error) { breach ??= 'Delegated truncate failed'; throw error; }
    if (node.usedBytes !== length) reject('Unexpected truncate result');
    observe(node, end);
    return result;
  };
  const mmap = FS.mmap;
  FS.mmap = function(stream, ...args) {
    healthy();
    if (!stream?.node || FS.isFile(stream.node.mode))
      reject('Regular-file mmap is not supported by this adapter');
    return mmap.call(this, stream, ...args);
  };
  const msync = FS.msync;
  FS.msync = function(stream, ...args) {
    healthy();
    if (!stream?.node || FS.isFile(stream.node.mode))
      reject('Regular-file msync is not supported by this adapter');
    return msync.call(this, stream, ...args);
  };
  return Object.freeze({
    assertUsable(nativeStatus) {
      healthy();
      if (nativeStatus !== 0) reject('Nonzero native status: ' + nativeStatus);
    },
    metrics() { return {limit, maxEnd, peakCapacity, acceptedWrites, breach}; },
  });
}
