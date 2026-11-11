/* NPPAD manifest / variable metadata loading. */
export async function fetchJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`NPPAD 数据加载失败 HTTP ${res.status}（${url}）`);
  return res.json();
}

export async function loadNppadManifest(file) {
  const manifest = await fetchJson(file);
  if (manifest?.datasetId !== 'nppad') throw new Error('NPPAD manifest datasetId 无效');
  if (!manifest.scenarioId || !manifest.variableFiles) throw new Error('NPPAD manifest 缺少场景/变量文件');
  return manifest;
}

export async function loadNppadVariables(file) {
  const doc = await fetchJson(file);
  if (!Array.isArray(doc?.items)) throw new Error('NPPAD variables.json 缺少 items');
  return doc;
}
