// SPDX-License-Identifier: GPL-3.0-or-later
// Inspect QPDF's typed JSON IR after parsing. This is not a PDF parser or a
// substitute for limits that apply before IR construction.
export const limits = Object.freeze({
  file: 4 * 1024 * 1024,
  aggregate: 8 * 1024 * 1024,
  output: 8 * 1024 * 1024,
  structure: 4 * 1024 * 1024,
  stream: 4 * 1024 * 1024,
  preview: 2 * 1024 * 1024,
  decodedImagePixels: 12_000_000,
  imageEdge: 6000,
  files: 6, pages: 100, objects: 12000, structureNodes: 200000, depth: 64,
  pageEdgePt: 4320, coordinatePt: 8640
});
const bad = message => { throw new Error(message); };
const isObject = o => o !== null && typeof o === 'object' && !Array.isArray(o);
const ref = /^[1-9]\d{0,8} \d{1,5} R$/u;
const unsupportedKeys = new Set([
  '/AA', '/AF', '/AcroForm', '/Annots', '/Collection', '/Dest', '/Dests',
  '/EF', '/EmbeddedFiles', '/ImportData', '/JavaScript', '/JS', '/Movie',
  '/Names', '/OC', '/OCProperties', '/OpenAction', '/Outlines', '/PageLabels',
  '/Perms', '/PieceInfo', '/PresSteps', '/RichMedia', '/SeparationInfo', '/Sound', '/StructParent', '/StructParents', '/VP',
  '/StructTreeRoot', '/Threads', '/XFA'
]);
const unsupportedNames = new Set([
  '/Action', '/Annot', '/EmbeddedFile', '/Filespec', '/GoToE', '/GoToR',
  '/ImportData', '/JavaScript', '/Launch', '/OCG', '/OCMD', '/Rendition',
  '/RichMedia', '/Sig', '/SubmitForm', '/URI'
]);
const catalogKeys = new Set(['/Type', '/Pages', '/Version', '/Lang', '/Metadata', '/PageLayout', '/PageMode']);
const allowedFilters = new Set(['/FlateDecode', '/ASCII85Decode', '/ASCIIHexDecode', '/DCTDecode', '/RunLengthDecode']);
const failPage = () => bad('Page geometry or ancestry is unsupported.');
const failStructure = () => bad('PDF object structure is incomplete.');
const failUnsupported = () => bad('Interactive or unsupported PDF features are present.');

export function pageSelection(value, count) {
  if (!Number.isSafeInteger(count) || count < 1 || count > limits.pages) bad('Page count exceeds the limit.');
  if (typeof value !== 'string' || !value.trim() || value.length > 1000) bad('Enter a page number or range.');
  const seen = new Set();
  for (const part of value.split(',')) {
    const match = /^([1-9]\d{0,2})(?:\s*-\s*([1-9]\d{0,2}))?$/u.exec(part.trim());
    if (!match) bad('Use page numbers and ascending ranges, separated by commas.');
    const a = Number(match[1]), b = Number(match[2] ?? match[1]);
    if (a > b || b > count) bad('A page range is outside this document.');
    for (let i = a; i <= b; i++) {
      if (seen.has(i)) bad('A page can only be included once.');
      seen.add(i);
    }
  }
  return [...seen];
}

export function readStructure(value, {preview = false} = {}) {
  if (value?.version !== 2 || !Array.isArray(value.qpdf) || value.qpdf.length !== 2) failStructure();
  const [header, objects] = value.qpdf;
  if (!isObject(objects) || !Number.isSafeInteger(header?.maxobjectid) ||
      header.maxobjectid > limits.objects || Object.keys(objects).length > limits.objects) bad('Object limit exceeded.');
  if (!Array.isArray(value.pages) || !value.pages.length || value.pages.length > limits.pages) bad('Page count exceeds the limit.');
  const trailer = objects.trailer?.value;
  if (!isObject(trailer)) failStructure();
  if (Object.hasOwn(trailer, '/Encrypt')) bad('Encrypted PDFs are not supported.');

  const get = id => {
    if (typeof id !== 'string' || !ref.test(id) || !Object.hasOwn(objects, 'obj:' + id)) failStructure();
    return objects['obj:' + id];
  };
  const resolve = value => typeof value === 'string' && ref.test(value) ? get(value).value : value;
  const catalog = get(trailer['/Root']).value;
  if (!isObject(catalog) || catalog['/Type'] !== '/Catalog') failStructure();
  if (Object.keys(catalog).some(key => !catalogKeys.has(key))) failUnsupported();
  const pagesRoot = catalog['/Pages'];
  if (get(pagesRoot).value?.['/Type'] !== '/Pages') failStructure();
  let remaining = limits.structureNodes, imagePixels = 0;

  function scan(item, depth, orphanPageIndex = false) {
    if (--remaining < 0 || depth > limits.depth) bad('Object graph exceeds the inspection limit.');
    if (Array.isArray(item)) {
      for (const part of item) scan(part, depth + 1);
    } else if (isObject(item)) {
      for (const [key, part] of Object.entries(item)) {
        if (unsupportedKeys.has(key)) {
          // Chromium can leave a page index when printing without a structure tree.
          // A real tagged catalogue was already refused; only this orphan is inert.
          if (!(orphanPageIndex && key === '/StructParents' && Number.isSafeInteger(part) && part >= 0)) failUnsupported();
        }
        scan(part, depth + 1);
      }
    } else if (unsupportedNames.has(item)) {
      failUnsupported();
    }
  }

  for (const [key, object] of Object.entries(objects)) {
    if ((key !== 'trailer' && !key.startsWith('obj:')) || !isObject(object)) failStructure();
    if (isObject(object.stream)) {
      const dict = object.stream.dict;
      if (!isObject(dict)) failStructure();
      if (['/F', '/FFilter', '/FDecodeParms'].some(name => Object.hasOwn(dict, name))) bad('An external stream is not supported.');
      const length = resolve(dict['/Length'] ?? 0);
      if (!Number.isSafeInteger(length) || length < 0 || length > limits.stream) bad('Stream size exceeds the limit.');
      const filter = resolve(dict['/Filter']);
      const filters = filter === undefined ? [] : Array.isArray(filter) ? filter : [filter];
      if ((preview && filters.length) || filters.length > 4 || filters.some(x => !allowedFilters.has(x))) bad('Stream encoding is not supported.');
      if (dict['/Subtype'] === '/Image') {
        const w = resolve(dict['/Width']), h = resolve(dict['/Height']);
        if (![w, h].every(n => Number.isSafeInteger(n) && n > 0 && n <= limits.imageEdge) ||
            (imagePixels += w * h) > (preview ? 1_000_000 : limits.decodedImagePixels)) bad('Image resource exceeds the limit.');
      }
      scan(dict, 0);
    } else if (Object.hasOwn(object, 'value')) {
      scan(object.value, 0, object.value?.['/Type'] === '/Page');
    } else {
      failStructure();
    }
  }

  const visited = new Set();
  function box(arr) {
    if (!Array.isArray(arr) || arr.length !== 4 ||
      !arr.every(x => Number.isFinite(x) && Math.abs(x) <= limits.coordinatePt) ||
      arr[2] <= arr[0] || arr[3] <= arr[1] ||
      arr[2] - arr[0] > limits.pageEdgePt || arr[3] - arr[1] > limits.pageEdgePt) failPage();
    return arr;
  }
  const pages = value.pages.map((page, i) => {
    if (!page || page.pageposfrom1 !== i + 1 || visited.has(page.object)) failStructure();
    visited.add(page.object);
    let nodeId = page.object, leaf = true;
    const chain = new Set(), inherited = Object.create(null);
    while (true) {
      if (chain.has(nodeId) || chain.size >= 24 || typeof nodeId !== 'string' || !ref.test(nodeId) ||
          !Object.hasOwn(objects, 'obj:' + nodeId)) failPage();
      chain.add(nodeId);
      const node = get(nodeId).value;
      if (!isObject(node) || node['/Type'] !== (leaf ? '/Page' : '/Pages')) failPage();
      if (node['/UserUnit'] !== undefined && resolve(node['/UserUnit']) !== 1) failPage();
      for (const key of ['/MediaBox', '/CropBox', '/Rotate']) {
        if (Object.hasOwn(node, key) && !Object.hasOwn(inherited, key)) inherited[key] = resolve(node[key]);
      }
      if (nodeId === pagesRoot) break;
      leaf = false;
      nodeId = node['/Parent'];
    }
    const media = box(inherited['/MediaBox']);
    const crop = box(inherited['/CropBox'] ?? media);
    const rotation = inherited['/Rotate'] ?? 0;
    if (![0, 90, 180, 270].includes(rotation) ||
      crop[0] < media[0] || crop[1] < media[1] || crop[2] > media[2] || crop[3] > media[3]) failPage();
    return { number: i + 1, media, crop, rotation };
  });
  return { pages, metadataOmitted: ['/Info'].some(k => Object.hasOwn(trailer, k)) ||
    ['/Metadata', '/Lang', '/PageLayout', '/PageMode'].some(k => Object.hasOwn(catalog, k)) };
}
