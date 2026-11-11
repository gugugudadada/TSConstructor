import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import {
  store, init, addRef, addRegion, addScale, setNppadVariable, undoDepth,
} from '../src/store.js';

const root = resolve(import.meta.dirname, '..', 'public/data/nppad');
const docs = {
  '/data/nppad/manifest.json': JSON.parse(readFileSync(resolve(root, 'manifest.json'), 'utf8')),
  '/data/nppad/variables.json': JSON.parse(readFileSync(resolve(root, 'variables.json'), 'utf8')),
  '/data/nppad/LOCA/P.json': JSON.parse(readFileSync(resolve(root, 'LOCA/P.json'), 'utf8')),
  '/data/nppad/LOCA/TAVG.json': JSON.parse(readFileSync(resolve(root, 'LOCA/TAVG.json'), 'utf8')),
};

test('NPPAD 初始加载与 P ↔ TAVG 状态切换', async () => {
  const oldFetch = globalThis.fetch;
  globalThis.fetch = async (url) => {
    const key = String(url);
    if (!(key in docs)) return { ok: false, status: 404, json: async () => ({}) };
    return { ok: true, json: async () => docs[key] };
  };
  try {
    await init('nppad');
    assert.equal(store.datasetId, 'nppad');
    assert.equal(store.dataset.samples.length, 89);
    assert.equal(store.dataset.nppad.variableId, 'P');
    assert.equal(store.dataset.nppad.unit, 'bar');
    assert.equal(store.dataset.samples[0].values.length, 301);
    assert.equal(store.nppad.variables.map((v) => v.id).join(','), 'P,TAVG');

    addRef('LOCA_001', ['base']);
    addRef('LOCA_002', ['segment']);
    addRegion([100, 150]);
    addScale({ span: [100, 150], factor: 1.2, feather: 0 });
    store.target = { mode: 'new', key: 'NEW', name: 'LOCA-P target' };
    store.candidates = [{ id: 'old-cand', values: [1] }];
    store.batches = [{ id: 1, candidates: [{ id: 'old-cand' }] }];
    store.activeTarget = { id: 'region:1', kind: 'region', label: 'R1', span: [100, 150] };
    const before = {
      refs: store.refs.map((r) => ({ id: r.sampleId, roles: [...r.roles] })),
      base: store.activeBaseId,
      steps: store.steps.length,
      regions: store.regions.length,
      candidates: store.candidates.length,
      undo: undoDepth(),
    };
    assert.ok(before.steps > 0);
    assert.ok(before.regions > 0);

    const r = await setNppadVariable('TAVG');
    assert.equal(r.ok, true);
    assert.equal(store.dataset.nppad.variableId, 'TAVG');
    assert.equal(store.dataset.nppad.unit, '°C');
    assert.equal(store.dataset.samples[0].values[0], 310);
    assert.deepEqual(store.refs.map((x) => ({ id: x.sampleId, roles: [...x.roles] })), before.refs);
    assert.equal(store.activeBaseId, before.base);
    assert.equal(store.target.name, 'LOCA-P target');
    assert.equal(store.steps.length, 0);
    assert.equal(store.regions.length, 0);
    assert.equal(store.candidates.length, 0);
    assert.equal(store.activeTarget, null);
    assert.equal(undoDepth(), 0);

    const r2 = await setNppadVariable('P');
    assert.equal(r2.ok, true);
    assert.equal(store.dataset.nppad.unit, 'bar');
    assert.ok(Math.abs(store.dataset.samples[0].values[0] - 155.5) < 0.01);
  } finally {
    globalThis.fetch = oldFetch;
  }
});
