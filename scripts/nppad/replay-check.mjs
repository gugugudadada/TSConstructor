#!/usr/bin/env node
/* 冻结候选重放验证：
   读取导出的候选 JSON，对每条候选用其 baseId + steps + noiseSeed 重新执行 runRecipe，
   与导出的 values 逐点比对（容差 = 导出侧 4 位小数舍入），并核对失败步骤状态。

   用法：
     node scripts/nppad/replay-check.mjs artifacts/<case>/candidates/<export>.json \
          [--data public/data/case1118/flb-wspy]

   --data 指向包含 manifest.json / variables.json / 变量文件的目录；
   变量文件按 manifest.variableFiles 解析，不再假定 LOCA 子目录。

   退出码：0 = 全部可重放；1 = 存在不一致/非法值。 */
import { readFileSync } from 'node:fs';
import { resolve, dirname, isAbsolute } from 'node:path';
import { fileURLToPath } from 'node:url';
import { runRecipe } from '../../src/engine/recipe.js';

const here = dirname(fileURLToPath(import.meta.url));

function fail(msg) { console.error(`FAIL ${msg}`); process.exit(1); }

const args = process.argv.slice(2);
const exportPath = args.find((a) => !a.startsWith('--'));
if (!exportPath) fail('用法: node scripts/nppad/replay-check.mjs <candidates.json> [--data <package-dir>]');
const dataFlag = args.indexOf('--data');
const dataArg = dataFlag >= 0 ? args[dataFlag + 1] : resolve(here, '../../public/data/nppad');
const dataRoot = isAbsolute(dataArg) ? dataArg : resolve(process.cwd(), dataArg);

const doc = JSON.parse(readFileSync(resolve(process.cwd(), exportPath), 'utf8'));
/* dataset.id 是注册表 ID（nppad / flb-wspy / locac-scma）；数据身份以 nppad 元数据为准。 */
if (!doc?.dataset?.id) fail('导出缺少 dataset.id');
if (doc?.nppad?.datasetId !== 'nppad') fail(`期望 NPPAD 数据，实际 nppad.datasetId = ${doc?.nppad?.datasetId}`);
const variableId = doc?.nppad?.variableId;
if (!variableId) fail('导出缺少 nppad.variableId');
if (!doc?.nppad?.timeMapping) fail('导出缺少 nppad.timeMapping');

const manifest = JSON.parse(readFileSync(resolve(dataRoot, 'manifest.json'), 'utf8'));
const rel = manifest.variableFiles?.[variableId];
if (!rel) fail(`manifest 中没有变量文件映射：${variableId}`);
const varDoc = JSON.parse(readFileSync(resolve(dataRoot, rel), 'utf8'));
const valuesOf = new Map(varDoc.samples.map((s) => [s.id, s.values]));

const exportedCount = doc?.candidates?.[0]?.values?.length;
if (exportedCount && varDoc.time?.length !== exportedCount) {
  fail(`时间轴不一致：候选 ${exportedCount} 点，数据包 ${varDoc.time?.length} 点`);
}

if (doc?.axes?.residual > 0) {
  fail('axes.residual > 0：残差注入未进入候选 steps（审计 B-06），无法重放。请把 residual 设为 0 后重新生成并冻结。');
}

const cands = Array.isArray(doc?.candidates) ? doc.candidates : [];
if (!cands.length) fail('导出中没有候选。');

const TOL = 1e-4;
let okCount = 0;
const problems = [];
for (const c of cands) {
  const base = valuesOf.get(c.baseId);
  if (!base) { problems.push(`${c.id}: 基源 ${c.baseId} 不在构造池数据中`); continue; }
  const run = runRecipe(base, c.steps ?? [], { sampleValues: (id) => valuesOf.get(id) ?? null, noiseSeed: c.noiseSeed });
  const vals = c.values ?? [];
  let maxDiff = 0, nan = 0;
  for (let i = 0; i < vals.length; i++) {
    if (!Number.isFinite(run.values[i]) || !Number.isFinite(vals[i])) { nan += 1; continue; }
    const d = Math.abs(run.values[i] - vals[i]);
    if (d > maxDiff) maxDiff = d;
  }
  if (nan) problems.push(`${c.id}: ${nan} 个非有限值`);
  else if (maxDiff > TOL) problems.push(`${c.id}: 最大逐点差 ${maxDiff.toExponential(3)} 超过容差 ${TOL}`);
  else okCount += 1;
  const failTags = (c.failedSteps ?? []).length;
  console.log(`${maxDiff <= TOL && !nan ? 'ok ' : 'BAD'} ${c.id} maxDiff=${maxDiff.toExponential(3)} nan=${nan} failedSteps=${failTags}${failTags ? ` [${c.failedSteps.map((f) => f.label).join('+')}]` : ''}`);
}

console.log(`\n重放结果: ${okCount}/${cands.length} 条候选在容差内可复现${problems.length ? '' : ' —— 冻结产物自证通过'}`);
if (problems.length) { problems.forEach((p) => console.log('-', p)); process.exit(1); }