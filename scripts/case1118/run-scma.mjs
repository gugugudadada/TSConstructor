#!/usr/bin/env node
/* LOCAC/SCMA case execution: two frozen hypothesis batches.
   A = early near-zero non-negative + smooth recovery.
   B = deliberately allowed short negative trough + smooth recovery. */
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../..');
const pkg = resolve(root, 'public/data/case1118/locac-scma');
const outDir = resolve(root, 'artifacts/case1118/locac-scma');
mkdirSync(resolve(outDir, 'candidates'), { recursive: true });
mkdirSync(resolve(outDir, 'recipes'), { recursive: true });

const urls = {
  '/data/case1118/locac-scma/manifest.json': JSON.parse(readFileSync(resolve(pkg, 'manifest.json'), 'utf8')),
  '/data/case1118/locac-scma/variables.json': JSON.parse(readFileSync(resolve(pkg, 'variables.json'), 'utf8')),
  '/data/case1118/locac-scma/SCMA.json': JSON.parse(readFileSync(resolve(pkg, 'SCMA.json'), 'utf8')),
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
await api.init('locac-scma');

api.setTargetNew({
  name: 'LOCAC cold-leg subcooling critical transient',
  desc: 'Researcher-defined hypothesis: early subcooling margin stays near zero (test both non-negative and short negative trough), then recovers smoothly. SCMA semantics and negative values require expert confirmation.',
});
api.addRef('LOCAC_044', ['base']);
api.addRef('LOCAC_056', ['segment']);
api.addRef('LOCAC_075', ['segment']);
api.selectBase('LOCAC_044');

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
  const crossings = (v) => { let n = 0; for (let i = 0; i < v.length - 1; i++) { if ((v[i] > 0 && v[i + 1] < 0) || (v[i] < 0 && v[i + 1] > 0)) n += 1; } return n; };
  for (const c of st.candidates) {
    const v = c.values;
    const imin = v.indexOf(Math.min(...v));
    let maxJump = 0;
    for (let i = 0; i < v.length - 1; i++) maxJump = Math.max(maxJump, Math.abs(v[i + 1] - v[i]));
    console.log(`${label} ${c.id}: allStepsOk=${c.allStepsOk} min=${v[imin].toFixed(2)}@${imin * 10}s neg=${v.filter((x) => x < 0).length} cross=${crossings(v)} end=${v.at(-1).toFixed(1)} maxJump=${maxJump.toFixed(2)}`);
  }
}

/* A: early non-negative + smooth recovery (trough lift + gaussian tail). */
api.addDeform({ anchor: 35, width: 5, amp: 0.15 });
const troughId = st.steps.at(-1).id;
api.addDeform({ anchor: 300, width: 100, amp: 25 });
const tailId = st.steps.at(-1).id;
for (const id of [troughId, tailId]) api.setStepVary(id, 'pos', false);
api.setStepVary(troughId, 'amp', false);
api.setStepVary(troughId, 'width', false);
/* 已知缺陷：deform 的 amp 在启用变异时被硬钳制到 ±10（instantiateSteps），
   无法表达 SCMA 所需的 25°C 恢复量。案例中锁定 amp，仅变化恢复时间宽度。 */
api.setStepVary(tailId, 'amp', false);
api.setStepVary(tailId, 'width', true);
st.axes = { source: false, segment: false, param: 0, anchor: 0, width: 0.08, residual: 0 };
st.seed = 20261119; st.count = 6;
console.log('A generate:', JSON.stringify(api.generateCandidates()));
summary('A');
const A = freeze('A-nonnegative-recovery');

/* B: deliberately allowed short negative trough, same smooth recovery. */
api.updateStep(troughId, { amp: -1.5 });
st.axes = { source: false, segment: false, param: 0, anchor: 0, width: 0.08, residual: 0 };
st.seed = 20261119; st.count = 3;
console.log('B generate:', JSON.stringify(api.generateCandidates()));
summary('B');
const B = freeze('B-negative-trough');

const manifest = {
  case: 'locac-scma',
  builtAtFromData: urls['/data/case1118/locac-scma/manifest.json'].preprocessVersion,
  seed: 20261119,
  window: '0-3000 s, 301 points',
  reference: 'LOCAC_050 (excluded from browser package; retrospective comparison only)',
  batches: { A, B },
  notes: [
    'A tests early non-negative subcooling margin plus smooth recovery.',
    'B deliberately allows a short negative trough; which hypothesis is physically admissible is for domain experts to decide.',
    'Both use smooth deform operations because SCMA is a continuous thermal state variable; discrete-level mixing rules from WSPY do not apply.',
  ],
};
writeFileSync(resolve(outDir, 'freeze-manifest.json'), JSON.stringify(manifest, null, 2));
console.log('\nfreeze manifest:', resolve(outDir, 'freeze-manifest.json'));
console.log('A', A.candHash, A.recHash);
console.log('B', B.candHash, B.recHash);