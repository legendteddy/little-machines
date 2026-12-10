// SPDX-License-Identifier: GPL-3.0-or-later
import test from 'node:test';
import assert from 'node:assert/strict';
import { readStructure, pageSelection } from './contract.mjs';

const plain = () => ({
  version: 2,
  pages: [ {object: '4 0 R', pageposfrom1: 1}, {object: '5 0 R', pageposfrom1: 2} ],
  qpdf: [
    {maxobjectid: 6},
    {
      trailer: {value: {'/Root': '1 0 R', '/Info': '6 0 R'}},
      'obj:1 0 R': {value: {'/Type': '/Catalog', '/Pages': '2 0 R'}},
      'obj:2 0 R': {value: {'/Type': '/Pages', '/MediaBox': [0, 0, 400, 300], '/Kids': ['4 0 R', '5 0 R'], '/Count': 2}},
      'obj:4 0 R': {value: {'/Type': '/Page', '/Parent': '2 0 R'}},
      'obj:5 0 R': {value: {'/Type': '/Page', '/Parent': '2 0 R', '/Rotate': 90, '/CropBox': [20, 15, 300, 270]}},
      'obj:6 0 R': {value: {'/Author': 'u:Synthetic'}}
    }
  ]
});
const objects = d => d.qpdf[1];

test('reject ambiguous, repeated or oversized page ranges; keep definite ordering', () => {
  assert.deepEqual(pageSelection('4, 1-3', 5), [4, 1, 2, 3]);
  for (const s of ['', '0', '001', '1-0', '1-6', '3-1', '1,1', '1,', '1;2', '1,e', '6', '1-9999999999']) {
    assert.throws(() => pageSelection(s, 5));
  }
});
test('reads inherited boxes, rotated crop and document metadata warning', () => {
  assert.deepEqual(readStructure(plain()), {
    pages: [
       {number: 1, media: [0, 0, 400, 300], crop: [0, 0, 400, 300], rotation: 0},
       {number: 2, media: [0, 0, 400, 300], crop: [20, 15, 300, 270], rotation: 90}
    ], metadataOmitted: true
  });
});
test('does not mistake metadata text for a PDF dictionary name or action', () => {
  const d = plain();
  objects(d)['obj:6 0 R'].value['/Title'] = 'u:Use /JavaScript in the title';
  assert.equal(readStructure(d).pages.length, 2);
});
test('rejects annotations, file references, optional content and unknown catalog features', () => {
  for (const key of ['/Annots', '/AA', '/AF', '/OC', '/StructParents', '/OpenAction']) {
    const d = plain();
    objects(d)['obj:4 0 R'].value[key] = '7 0 R';
    assert.throws(() => readStructure(d), /Interactive or unsupported/);
  }
  for (const key of ['/AcroForm', '/Outlines', '/OutputIntents', '/FutureFeature']) {
    const d = plain();
    objects(d)['obj:1 0 R'].value[key] = '7 0 R';
    assert.throws(() => readStructure(d), /Interactive or unsupported/);
  }
  const d = plain();
  objects(d)['obj:8 0 R'] = {stream: {dict: {'/F': 'u:external'}}};
  assert.throws(() => readStructure(d), /external stream/i);
});
test('rejects encryption, unresolved ancestry, nonstandard and oversized page geometry', () => {
  const d = plain();
  objects(d).trailer.value['/Encrypt'] = '7 0 R';
  assert.throws(() => readStructure(d), /Encrypted/);
  for (const patch of [
    {'/Parent': '4 0 R'}, {'/Parent': '300 0 R'}, {'/Rotate': 45},
    {'/MediaBox': [0, 0, 20000, 100]}, {'/CropBox': [-1, 0, 200, 100]},
    {'/UserUnit': 5}, {'/MediaBox': [0, 0, 0, 200]},
  ]) {
    const d = plain();
    Object.assign(objects(d)['obj:4 0 R'].value, patch);
    assert.throws(() => readStructure(d), /Page/);
  }
});
test('rejects image declared sizes above the budget, unsupported filters and excessive object IDs', () => {
  const d = plain();
  objects(d)['obj:8 0 R'] = {stream: {dict: {'/Type': '/XObject', '/Subtype': '/Image', '/Width': 10000, '/Height': 2000}}};
  assert.throws(() => readStructure(d), /Image resource/);
  objects(d)['obj:8 0 R'].stream.dict = {'/Filter': '/JBIG2Decode'};
  assert.throws(() => readStructure(d), /Stream encoding/);
  d.qpdf[0].maxobjectid = 900000;
  assert.throws(() => readStructure(d), /Object limit/);
});


test('Chromium non-tagged print may carry an orphan page index, never an actual structure tree', () => {
  const d = plain();
  objects(d)['obj:4 0 R'].value['/StructParents'] = 0;
  objects(d)['obj:4 0 R'].value['/Tabs'] = '/S';
  assert.equal(readStructure(d).pages.length, 2);
  objects(d)['obj:1 0 R'].value['/StructTreeRoot'] = '7 0 R';
  assert.throws(() => readStructure(d), /Interactive or unsupported/);
});
