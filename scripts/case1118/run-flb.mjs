#!/usr/bin/env node
/* FLB/WSPY case execution: three frozen batches (A shift-only, B level-preserving
   donor transfer, C rejected alpha-blend control). Same store API path as the UI. */
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../..');
const pkg = resolve(root, 'public/data/case1118/flb-wspy');
const outDir = resolve(root, 'artifacts/case1118/flb-wspy');
mkdirSync(resolve(outDir, 'candidates'), { recursive: true });
mkdirSync(resolve(outDir, 'recipes'), { recursive: true });

const urls = {
  '/data/case1118/flb-wspy/manifest.json': JSON.parse(readFileSync(resolve(pkg, 'manifest.json'), 'utf8')),
  '/data/case1118/flb-wspy/variables.json': JSON.parse(readFileSync(resolve(pkg, 'variables.json'), 'utf8')),
  '/data/case1118/flb-wspy/WSPY.json': JSON.parse(readFileSync(resolve(pkg, 'WSPY.json'), 'utf8')),
};
globalThis.fetch = async (url) => {
  const doc = urls[String(url)];
  if (!doc) return { ok: false, status: 404, json: async () => ({}) };
  return { ok: true, json: async () => doc };
};
let captured = null;
globalThis.Blob = class { constructor(parts) { captured = parts[0]; } };
globalThis.URL = { createObjectURL: () => 'blob:x', revokeObjectURL() {} };
globalThis.document = { createElement: () => ({ click() {}, remove() {} }), body: { appendChild() {} } };

const api = await import('../../src/store.js');
const st = api.store;
await api.init('flb-wspy');

api.setTargetNew({
  name: 'FLB spray timing study',
  desc: 'Researcher-defined event-level construction target: align the first spray activation and test whether same/cross-scenario pulse groups can be reused without fabricating non-existent actuator levels.',
});
api.addRef('FLB_074', ['base']);
api.addRef('FLB_086', ['segment']);
api.addRef('RW_080', ['segment']);
api.addRef('RW_086', ['segment']);
api.selectBase('FLB_074');

const hashOf = (p) => createHash('sha256').update(readFileSync(p)).digest('hex');
function freeze(tag) {
  api.exportCandidates();
  const cand = resolve(outDir, 'candidates', `frozen-${tag}.json`);
  writeFileSync(cand, captured);
  api.exportRecipe();
  const rec = resolve(outDir, 'recipes', `frozen-${tag}-recipe.json`);
  writeFileSync(rec, captured);
  return { cand, rec, candHash: hashOf(cand), recHash: hashOf(rec) };
}
function summary(label) {
  const segs = (v) => { const o = []; let s = null; for (let i = 0; i < v.length; i++) { const a = Math.abs(v[i]) > 1e-6; if (a && s === null) s = i; else if (!a && s !== null) { o.push([s * 10, (i - 1) * 10]); s = null; } } if (s !== null) o.push([s * 10, v.length * 10 - 10]); return o; };
  for (const c of st.candidates) {
    const v = c.values;
    const levels = [...new Set(v.filter((x) => Math.abs(x) > 1e-6).map((x) => +x.toFixed(1)))].sort((a, b) => a - b);
    console.log(`${label} ${c.id}: base=${c.baseId} allStepsOk=${c.allStepsOk} first=${segs(v)[0]?.[0] ?? '—'}s events=${segs(v).length} active=${v.filter((x) => Math.abs(x) > 1e-6).length} levels=${levels.join('/')}`);
  }
}

/* A: minimal level-safe alignment of the whole spray block. */
api.addShift({ span: [59, 129], delta: -1, feather: 0 });
api.setStepVary(st.steps.at(-1).id, 'pos', false);
st.axes = { source: false, segment: false, param: 0, anchor: 0, width: 0, residual: 0 };
st.seed = 20261119; st.count = 1;
console.log('A generate:', JSON.stringify(api.generateCandidates()));
summary('A');
const A = freeze('A-shift');

/* B: keep actuator levels, transfer a late pulse window from a donor (full replacement). */
api.addTransplant({ source: 'RW_080', srcSpan: [100, 119], dstSpan: [100, 119], alpha: 1, seam: 1 });
const trId = st.steps.at(-1).id;
api.setStepVary(trId, 'pos', false);
api.setStepVary(trId, 'width', false);
api.setStepVary(trId, 'amp', false);
api.setStepVary(trId, 'src', true);
st.axes = { source: false, segment: true, param: 0, anchor: 0, width: 0, residual: 0 };
st.seed = 20261119; st.count = 6;
console.log('B generate:', JSON.stringify(api.generateCandidates()));
summary('B');
const B = freeze('B-level-preserving');

/* C: rejected control — alpha blending fabricates intermediate actuator levels. */
api.updateStep(trId, { alpha: 0.6, seam: 2 });
st.axes = { source: false, segment: false, param: 0, anchor: 0, width: 0, residual: 0 };
st.seed = 20261119; st.count = 2;
console.log('C generate:', JSON.stringify(api.generateCandidates()));
summary('C');
const C = freeze('C-alpha-control');

const manifest = {
  case: 'flb-wspy',
  builtAtFromData: urls['/data/case1118/flb-wspy/manifest.json'].preprocessVersion,
  seed: 20261119,
  window: '0-1500 s, 151 points',
  reference: 'FLB_080 (excluded from browser package; retrospective comparison only)',
  batches: { A, B, C },
  notes: [
    'A is the pre-declared minimal construction (level-safe, whole-block alignment).',
    'B tests whether full replacement of a late pulse window preserves actuator levels; results may be worse than A.',
    'C is a negative control: alpha blending is expected to create levels absent from the reference pool.',
  ],
};
writeFileSync(resolve(outDir, 'freeze-manifest.json'), JSON.stringify(manifest, null, 2));
console.log('\nfreeze manifest:', resolve(outDir, 'freeze-manifest.json'));
console.log('A', A.candHash, A.recHash);
console.log('B', B.candHash, B.recHash);
console.log('C', C.candHash, C.recHash);