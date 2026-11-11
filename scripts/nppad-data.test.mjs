import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { buildNppadDataset, validateVariableDoc } from '../src/data/nppad/parser.js';
import { nppadBaseOf } from '../src/data/nppad/index.js';

const root = resolve(import.meta.dirname, '..', 'public/data/nppad');
const manifest = JSON.parse(readFileSync(resolve(root, 'manifest.json'), 'utf8'));
const variables = JSON.parse(readFileSync(resolve(root, 'variables.json'), 'utf8'));
const pdoc = JSON.parse(readFileSync(resolve(root, 'LOCA/P.json'), 'utf8'));

test('NPPAD P 数据构建为单变量 301 点 / 89 构造样本', () => {
  const ds = buildNppadDataset(manifest, variables, pdoc, 'P');
  assert.equal(ds.length, 301);
  assert.equal(ds.samples.length, 89);
  assert.deepEqual(ds.nppad.time.slice(0, 3), [0, 10, 20]);
  assert.deepEqual(ds.nppad.time.slice(-1), [3000]);
  assert.equal(ds.nppad.variableName, 'Press RCS');
  assert.equal(ds.nppad.unit, 'bar');
  assert.deepEqual(ds.classes.map((c) => c.key), ['LOCA']);
  assert.equal(ds.samples[0].id, 'LOCA_001');
  assert.equal(ds.samples[0].severity, 1);
  assert.equal(ds.samples[0].values.length, 301);
});

test('held-out severity 45-55 不在浏览器数据中', () => {
  const ds = buildNppadDataset(manifest, variables, pdoc, 'P');
  assert.equal(ds.samples.some((s) => s.severity >= 45 && s.severity <= 55), false);
  assert.equal(manifest.heldout.inBrowser, false);
  assert.equal(manifest.samples.some((s) => s.severity >= 45 && s.severity <= 55), false);
});

test('非法时间网格/held-out 注入会被拒绝', () => {
  const badTime = { ...pdoc, time: pdoc.time.slice(0, -1) };
  assert.throws(() => validateVariableDoc(manifest, variables, badTime, 'P'), /时间轴长度/);
  const badHoldout = {
    ...pdoc,
    samples: [{ ...pdoc.samples[0], id: 'HACK', severity: 50 }, ...pdoc.samples.slice(1)],
  };
  assert.throws(() => validateVariableDoc(manifest, variables, badHoldout, 'P'), /held-out/);
});

test('变量 base path 可从 manifest URL 推导', () => {
  assert.equal(nppadBaseOf('/data/nppad/manifest.json'), '/data/nppad/');
});
