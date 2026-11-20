import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildNppadDataset, validateVariableDoc } from '../src/data/nppad/parser.js';
import { init, store } from '../src/store.js';

const here = dirname(fileURLToPath(import.meta.url));
const load = (root, file) => JSON.parse(readFileSync(resolve(here, '../public/data/case1118', root, file), 'utf8'));

for (const [root, variable, count, points] of [
  ['flb-wspy', 'WSPY', 298, 151],
  ['locac-scma', 'SCMA', 99, 301],
]) {
  test(`${root} 数据包构建、时间轴与场景标签`, async () => {
    const manifest = load(root, 'manifest.json');
    const variables = load(root, 'variables.json');
    const doc = load(root, `${variable}.json`);
    const ds = buildNppadDataset(manifest, variables, doc, variable);
    assert.equal(ds.length, points);
    assert.equal(ds.samples.length, count);
    assert.equal(ds.samples.every((s) => s.scenarioId && Number.isInteger(s.severity)), true);
    assert.equal(ds.nppad.variableId, variable);
    assert.equal(ds.nppad.timeMeta.count, points);
    const total = ds.classes.reduce((n, c) => n + c.count, 0);
    assert.equal(total, count);
    assert.equal(ds.samples.some((s) => manifest.heldout.sampleIds.includes(s.id)), false);

    const urls = {
      [`/data/case1118/${root}/manifest.json`]: manifest,
      [`/data/case1118/${root}/variables.json`]: variables,
      [`/data/case1118/${root}/${variable}.json`]: doc,
    };
    const oldFetch = globalThis.fetch;
    globalThis.fetch = async (url) => ({ ok: true, json: async () => urls[String(url)] });
    try {
      await init(root);
      assert.equal(store.datasetId, root);
      assert.equal(store.dataset.samples.length, count);
      assert.equal(store.nppad.variableId, variable);
    } finally {
      globalThis.fetch = oldFetch;
    }
  });
}

test('多场景样本 held-out、未知场景和非法 severity 均 fail closed', () => {
  const root = 'flb-wspy';
  const manifest = load(root, 'manifest.json');
  const variables = load(root, 'variables.json');
  const doc = load(root, 'WSPY.json');
  const heldout = {
    ...doc,
    samples: [{ id: 'FLB_080', scenarioId: 'FLB', severity: 80, sourceFile: 'Operation_csv_data/FLB/80.csv', values: doc.samples[0].values }, ...doc.samples.slice(1)],
  };
  assert.throws(() => validateVariableDoc(manifest, variables, heldout, 'WSPY'), /held-out/);
  const unknown = {
    ...doc,
    samples: [{ ...doc.samples[0], scenarioId: 'LOCA' }, ...doc.samples.slice(1)],
  };
  assert.throws(() => validateVariableDoc(manifest, variables, unknown, 'WSPY'), /未知场景/);
  const missing = {
    ...doc,
    samples: [{ ...doc.samples[0], severity: undefined }, ...doc.samples.slice(1)],
  };
  assert.throws(() => validateVariableDoc(manifest, variables, missing, 'WSPY'), /severity/);
});
