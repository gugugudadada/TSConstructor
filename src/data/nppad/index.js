/* NPPAD adapter 入口：浏览器只加载当前变量。 */
import { fetchJson, loadNppadManifest, loadNppadVariables } from './metadata.js';
import { buildNppadDataset, loadNppadVariable } from './parser.js';

export function nppadBaseOf(metaFile) {
  return metaFile.slice(0, metaFile.lastIndexOf('/') + 1);
}

export async function loadNppadDataset(meta, variableId = null) {
  const base = nppadBaseOf(meta.file);
  const manifest = await loadNppadManifest(meta.file);
  const variables = await loadNppadVariables(`${base}variables.json`);
  const selected = variableId ?? manifest.defaultVariable;
  const doc = await loadNppadVariable(manifest, selected, base);
  const dataset = buildNppadDataset(manifest, variables, doc, selected);
  return { dataset, manifest, variables, variableId: selected, variableDoc: doc, base };
}

export async function loadNppadVariableDoc(manifest, variableId, base = '/data/nppad/') {
  return loadNppadVariable(manifest, variableId, base);
}

export { fetchJson };
