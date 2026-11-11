/* NPPAD 单变量文件 → 现有 store/dataset 可使用的单变量样本集合。 */
import { fetchJson } from './metadata.js';

export function validateVariableDoc(manifest, variablesDoc, doc, variableId) {
  if (!doc || doc.variableId !== variableId) throw new Error(`NPPAD 变量文件不匹配：${variableId}`);
  if (!Array.isArray(doc.time) || doc.time.length !== manifest.time.count) throw new Error('NPPAD 时间轴长度不匹配');
  for (let i = 0; i < doc.time.length; i++) {
    if (doc.time[i] !== manifest.time.start + i * manifest.time.step) {
      throw new Error(`NPPAD 时间轴不在 ${manifest.time.start}–${manifest.time.end}s / ${manifest.time.step}s 网格上`);
    }
  }
  if (!Array.isArray(doc.samples) || doc.samples.length !== manifest.counts.constructionPool) {
    throw new Error('NPPAD 构造池样本数不匹配');
  }
  const seen = new Set();
  for (const s of doc.samples) {
    if (!s.id || seen.has(s.id)) throw new Error(`NPPAD 样本 ID 重复/缺失：${s.id}`);
    seen.add(s.id);
    if (s.severity >= 45 && s.severity <= 55) throw new Error(`NPPAD held-out severity 进入浏览器包：${s.id}`);
    if (!Array.isArray(s.values) || s.values.length !== doc.time.length) throw new Error(`NPPAD 样本长度错误：${s.id}`);
    if (s.values.some((v) => !Number.isFinite(v))) throw new Error(`NPPAD 样本含非有限值：${s.id}`);
  }
  const meta = variablesDoc.items.find((x) => x.id === variableId);
  if (!meta) throw new Error(`NPPAD 变量字典缺少 ${variableId}`);
  return meta;
}

export function buildNppadDataset(manifest, variablesDoc, doc, variableId) {
  const variable = validateVariableDoc(manifest, variablesDoc, doc, variableId);
  const time = [...doc.time];
  const samples = doc.samples.map((s) => ({
    id: s.id,
    class: manifest.scenarioId,
    values: [...s.values],
    severity: s.severity,
    sourceFile: s.sourceFile,
    variableId,
  }));
  const classes = [{
    key: manifest.scenarioId,
    label: manifest.scenarioId,
    count: samples.length,
    ratio: 1,
  }];
  return {
    name: `NPPAD · ${manifest.scenarioId} · ${variable.name} (${variable.unit})`,
    length: time.length,
    samples,
    classes,
    nppad: {
      datasetId: manifest.datasetId,
      scenarioId: manifest.scenarioId,
      scenarioName: manifest.scenarioName,
      variableId,
      variableName: variable.name,
      unit: variable.unit,
      time,
      timeMeta: { ...manifest.time },
      constructionPool: { ...manifest.constructionPool },
      heldout: { ...manifest.heldout },
      manifestVersion: manifest.spec,
      preprocessVersion: manifest.preprocessVersion,
      source: { ...manifest.source },
      sampleMeta: Object.fromEntries(samples.map((s) => [s.id, {
        severity: s.severity,
        sourceFile: s.sourceFile,
        variableId,
      }])),
    },
  };
}

export async function loadNppadVariable(manifest, variableId, base = '/data/nppad/') {
  const rel = manifest.variableFiles?.[variableId];
  if (!rel) throw new Error(`NPPAD 没有变量文件：${variableId}`);
  return fetchJson(`${base}${rel}`);
}
