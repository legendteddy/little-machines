import {OperationError} from './operations.mjs';

// Only generated SVG reaches this check. Imported SVG is parsed as text inside the worker.
export function checkDrawing(bytes, entityCount) {
  const text = new TextDecoder().decode(bytes);
  const doc = new DOMParser().parseFromString(text, 'image/svg+xml');
  const root = doc.documentElement;
  const group = root.firstElementChild;
  const dimensions = (root.getAttribute('viewBox') ?? '').split(/\s+/).map(Number);
  const validRoot = root.localName === 'svg' && root.namespaceURI === 'http://www.w3.org/2000/svg' &&
    root.childElementCount === 1 && group?.localName === 'g' && group.childElementCount === entityCount &&
    dimensions.length === 4 && dimensions.every(Number.isFinite) && dimensions[2] > 0 && dimensions[3] > 0;
  const safeShape = shape => shape.childElementCount === 0 && (
    (shape.localName === 'path' && shape.attributes.length === 1 &&
      /^M [0-9eE.+\- A LZ]+$/.test(shape.getAttribute('d') ?? '')) ||
    (shape.localName === 'circle' && shape.attributes.length === 3 &&
      ['cx', 'cy', 'r'].every(key => shape.hasAttribute(key) && Number.isFinite(Number(shape.getAttribute(key)))) &&
      Number(shape.getAttribute('r')) > 0)
  );
  if (!validRoot || !Array.from(group.children).every(safeShape)) {
    throw new OperationError('validation', 'SVG_STRUCTURE', 'Geometry preview failed its SVG structure check. Output was discarded.');
  }
}
