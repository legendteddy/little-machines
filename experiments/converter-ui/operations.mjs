// Callable laboratory operations. Released capabilities remain in the root manifest.
import {dxfToSvg} from '../dxf-svg/dxf-svg.mjs';
import {svgToDxf} from '../svg-dxf/svg-dxf.mjs';

export const INPUT_LIMIT = 2 * 1024 * 1024;
export const OUTPUT_LIMIT = 8 * 1024 * 1024;
export const PROBE_LIMIT = 4096;
export const TIMEOUT_MS = 15_000;
const MIME = {svg: 'image/svg+xml', dxf: 'application/dxf'};
const svgInput = 'Lines, circles, unrounded rectangles, polygons, polylines and restricted circular paths. The viewport must use mm or inches. Transforms and scripts are blocked.';
const dxfInput = 'ASCII DXF in mm or inches with planar lines, circles, circular arcs and lightweight polylines. Paper space, hidden geometry and unsupported entities are blocked.';

export const operations = [
  {
    id: 'dxf-svg', input: 'dxf', target: 'svg', schemaVersion: 1, engine: 'dxf-svg-lab@1',
    runtimes: ['browser-worker', 'node'], maturity: 'lab', loss: 'lossy',
    scope: dxfInput,
    warning: 'Exports a centreline drawing. Layers, styling, metadata and CAD editability are lost.',
    run: dxfToSvg,
  },
  {
    id: 'svg-dxf', input: 'svg', target: 'dxf', schemaVersion: 1, engine: 'svg-dxf-lab@2',
    runtimes: ['browser-worker', 'node'], maturity: 'lab', loss: 'reconstructive',
    scope: svgInput,
    warning: 'Reconstructs centrelines in mm relative to the lower-left viewport. Original CAD coordinates, layers and styling are lost.',
    run: svgToDxf,
  },
];

const inputMessages = {
  ASCII_ONLY: 'This operation requires an ASCII file',
  UNITS_UNSUPPORTED: 'DXF must declare millimetres or inches',
  PHYSICAL_UNITS_REQUIRED: 'SVG must specify physical width and height in millimetres or inches',
  PAPER_SPACE: 'Drawings with paper-space geometry are outside this Lab route',
  LAYER_VISIBILITY_UNSUPPORTED: 'The drawing contains hidden geometry or an undefined layer',
  NONPLANAR_ENTITY: 'Only geometry in the XY plane is supported',
  UNSUPPORTED_ENTITY: 'The drawing contains an unsupported DXF entity',
  DEGENERATE_SEGMENT: 'A converted segment would have zero length',
};

const decoder = new TextDecoder();
const encoder = new TextEncoder();

export class OperationError extends Error {
  constructor(category, code, message) {
    super(message);
    this.category = category;
    this.code = code;
  }
}

export function detectFormat(prefix) {
  const head = decoder.decode(prefix.subarray(0, PROBE_LIMIT)).trimStart();
  if (/^AC10[0-9]{2}/.test(head)) return 'dwg';
  if (head.startsWith('AutoCAD Binary DXF') || /^\s*0\s*\r?\n\s*SECTION\s*\r?\n\s*2\s*\r?\n/.test(head)) {
    return 'dxf';
  }
  if (/^(?:<\?xml[^>]*\?>\s*)?<svg(?=[\s/>])/.test(head)) return 'svg';
  return null;
}

export function routesFor(input, runtime, {includeLab = false} = {}) {
  return operations.filter(op => op.input === input && op.runtimes.includes(runtime) &&
    (includeLab || op.maturity === 'stable'));
}

export function problem(error) {
  if (error instanceof OperationError) {
    return {category: error.category, code: error.code, message: error.message};
  }
  return {category: 'internal', code: 'INTERNAL', message: 'The operation failed unexpectedly.'};
}

function convert(op, input) {
  try {
    return op.run(input);
  } catch (error) {
    const [code, entity] = (error?.message ?? '').split(':');
    if (!/^[A-Z][A-Z_]{2,40}$/.test(code)) throw error;
    const unsupported = /UNSUPPORTED|SUBSET|UNITS_REQUIRED|NONPLANAR|PAPER_SPACE|ASCII_ONLY/.test(code);
    const category = code.includes('LIMIT') ? 'resource' : unsupported ? 'unsupported' : 'invalid-input';
    const detail = /^[A-Z][A-Z0-9_]{0,30}$/.test(entity ?? '') ? ' · ' + entity : '';
    const message = inputMessages[code] ?? 'Input could not be converted';
    throw new OperationError(category, code, message + ' (' + code + detail + ').');
  }
}

async function describe(bytes, checksum) {
  const identity = {bytes: bytes.byteLength};
  if (checksum) {
    if (!globalThis.crypto?.subtle) {
      throw new OperationError('runtime', 'CHECKSUM_UNAVAILABLE', 'SHA-256 requires a secure browser context.');
    }
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    identity.sha256 = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
  }
  return identity;
}

export async function runOperation({operation, bytes, includeLab, checksum = false}, runtime) {
  if (!(bytes instanceof ArrayBuffer) || !bytes.byteLength || bytes.byteLength > INPUT_LIMIT) {
    throw new OperationError('resource', 'INPUT_SIZE', 'Use a file between 1 byte and 2 MiB.');
  }
  const input = new Uint8Array(bytes);
  const format = detectFormat(input);
  const op = routesFor(format, runtime, {includeLab: includeLab === true}).find(item => item.id === operation);
  if (!op) {
    throw new OperationError('unsupported', 'ROUTE_UNAVAILABLE', 'No authorised operation matches the detected file format and target.');
  }

  const start = performance.now();
  const converted = convert(op, input);
  const output = encoder.encode(converted[op.target]);
  if (!output.length || output.length > OUTPUT_LIMIT) {
    throw new OperationError('resource', 'OUTPUT_SIZE', 'Output exceeds the 8 MiB laboratory limit.');
  }

  let preview = output;
  let bounds = converted.report.bounds;
  const entityCount = converted.report.entityCount ?? Object.values(converted.report.entityCounts).reduce((sum, value) => sum + value, 0);
  const checks = [];
  if (op.target === 'dxf') {
    try {
      // The DXF reader is independent of the DXF writer. This is a readback check, not a full CAD audit.
      const readback = dxfToSvg(output, {readback: true});
      const count = Object.values(readback.report.entityCounts).reduce((sum, value) => sum + value, 0);
      if (readback.report.version !== 'AC1015' || readback.report.units !== 'mm' ||
          count !== entityCount) throw Error('DXF readback mismatch');
      preview = encoder.encode(readback.svg);
      bounds = readback.report.bounds;
      checks.push('DXF readback matched R2000, mm units and entity count');
    } catch {
      throw new OperationError('validation', 'DXF_READBACK', 'DXF readback failed. Output was discarded.');
    }
  }

  if (preview.length > OUTPUT_LIMIT) {
    throw new OperationError('resource', 'PREVIEW_SIZE', 'The geometry preview exceeds the 8 MiB laboratory limit.');
  }
  return {
    format: op.target,
    mime: MIME[op.target],
    output,
    preview,
    bounds,
    entityCount,
    record: {
      schemaVersion: 2,
      operation: op.id,
      operationSchemaVersion: op.schemaVersion,
      engine: op.engine,
      runtime,
      maturity: op.maturity,
      loss: op.loss,
      settings: {checksum, target: op.target},
      input: {format, ...await describe(input, checksum)},
      output: {format: op.target, ...await describe(output, checksum)},
      elapsedMs: performance.now() - start,
      validation: {status: 'unverified', checks},
      details: converted.report,
    },
  };
}
