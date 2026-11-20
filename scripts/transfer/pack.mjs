#!/usr/bin/env node
/* TSC2PACK sender: pack changed/new files (full content) + deletions into
   text parts that can be sent through any text-only channel.

   Usage:
     node scripts/transfer/pack.mjs \
       --base /Users/lanhu/Projects/TSConstructor \
       --current /Users/lanhu/Projects/TSConstructor-main \
       --out ~/tsc2-transfer \
       [--include artifacts] [--parts 3] [--max-chars 400000] [--case name]

   Rules:
   - paths matching .gitignore (checked with read-only `git check-ignore --no-index`)
     are skipped, plus built-in skips (.git, node_modules, dist, .claude, artifacts...).
   - unchanged files (same SHA-256) are not included.
   - changed/new files are included in full; no diff/patch generation.
   - files deleted in --current relative to --base are listed explicitly.
   - output: part-1-of-N.txt ... part-N-of-N.txt + apply.mjs (N+1 text files).
*/
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, statSync, copyFileSync } from 'node:fs';
import { resolve, dirname, join, relative, sep, isAbsolute } from 'node:path';
import { createHash } from 'node:crypto';
import { gzipSync } from 'node:zlib';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const BUILTIN_SKIP = new Set(['.git', 'node_modules', 'dist', 'dist-ssr', 'artifacts', '.claude', '.vite', '.cache', 'coverage', '__pycache__', '.pytest_cache', '.idea', '.vscode']);
const SKIP_FILES = new Set(['.DS_Store', 'Thumbs.db']);

function die(msg) { console.error(`ERROR ${msg}`); process.exit(1); }
function sha(buf) { return createHash('sha256').update(buf).digest('hex'); }
function parseArgs(argv) {
  const out = { include: [], parts: 0, maxChars: 400000 };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--base') out.base = argv[++i];
    else if (a === '--current') out.current = argv[++i];
    else if (a === '--out') out.out = argv[++i];
    else if (a === '--include') out.include.push(argv[++i].replace(/^\.\//, '').replace(/\/$/, ''));
    else if (a === '--parts') out.parts = Number(argv[++i]);
    else if (a === '--max-chars') out.maxChars = Number(argv[++i]);
    else if (a === '--case') out.case = argv[++i];
    else if (a === '--help' || a === '-h') out.help = true;
    else die(`unknown argument: ${a}`);
  }
  return out;
}
function usage() {
  console.log(`TSC2PACK sender

  node scripts/transfer/pack.mjs --base <base-project> --current <current-project> --out <dir> [options]

Options:
  --include <prefix>   include an ignored path prefix (repeatable), e.g. --include artifacts
  --parts <n>          force number of text parts (<=5)
  --max-chars <n>      target payload chars per part (default 400000)
  --case <name>        case id written into every part
  -h, --help           this help`);
}

/* ---------- ignore handling: git first, simple matcher fallback ---------- */
function compileGlob(glob) {
  let re = '';
  for (let i = 0; i < glob.length; i++) {
    const c = glob[i];
    if (c === '*') {
      if (glob[i + 1] === '*') { re += '.*'; i++; if (glob[i + 1] === '/') i++; }
      else re += '[^/]*';
    } else if (c === '?') re += '[^/]';
    else if ('\\^$+.()|{}[]'.includes(c)) re += `\\${c}`;
    else re += c;
  }
  return re;
}
function buildFallbackMatcher(gitignorePath) {
  const rules = [];
  if (existsSync(gitignorePath)) {
    for (let line of readFileSync(gitignorePath, 'utf8').split(/\r?\n/)) {
      line = line.trim();
      if (!line || line.startsWith('#')) continue;
      let negate = false;
      if (line.startsWith('!')) { negate = true; line = line.slice(1); }
      const dirOnly = line.endsWith('/');
      if (dirOnly) line = line.slice(0, -1);
      const anchored = line.startsWith('/');
      if (anchored) line = line.slice(1);
      const glob = compileGlob(line);
      const hasSlash = line.includes('/');
      const re = new RegExp(anchored || hasSlash ? `^${glob}($|/)` : `(^|/)${glob}($|/)`);
      rules.push({ negate, dirOnly, re });
    }
  }
  return (rel) => {
    let ignored = false;
    for (const r of rules) if (r.re.test(rel)) ignored = !r.negate;
    return ignored;
  };
}
function gitIgnored(base, rels) {
  if (!rels.length) return new Set();
  const r = spawnSync('git', ['-C', base, 'check-ignore', '--no-index', '--stdin'], {
    input: rels.join('\n'), encoding: 'utf8', maxBuffer: 64 * 1024 * 1024,
  });
  if (r.error || (r.status !== 0 && r.status !== 1)) return null;
  return new Set(r.stdout.split(/\r?\n/).filter(Boolean));
}

/* ------------------------------- walking ------------------------------- */
function walk(root, extraSkip, allowRoots = new Set()) {
  const files = [];
  const rec = (dir) => {
    for (const name of readdirSync(dir)) {
      /* Explicit --include can override builtin skips (e.g. artifacts/). */
      if ((BUILTIN_SKIP.has(name) || extraSkip.has(name)) && !allowRoots.has(name)) continue;
      const p = join(dir, name);
      const st = statSync(p);
      if (st.isDirectory()) rec(p);
      else if (st.isFile() && !SKIP_FILES.has(name)) {
        files.push({ rel: relative(root, p).split(sep).join('/'), abs: p, size: st.size, mode: st.mode & 0o777 });
      }
    }
  };
  rec(root);
  return files;
}
function isIncluded(rel, include) {
  return include.some((p) => rel === p || rel.startsWith(p + '/'));
}
function filterIgnored(files, base, outRel, include) {
  const candidates = files.filter((f) => !outRel || !(f.rel === outRel || f.rel.startsWith(outRel + '/')));
  const rels = candidates.map((f) => f.rel);
  const gitSet = gitIgnored(base, rels);
  const fallback = gitSet ? null : buildFallbackMatcher(join(base, '.gitignore'));
  return candidates.filter((f) => {
    if (isIncluded(f.rel, include)) return true;
    if (gitSet) return !gitSet.has(f.rel);
    return !fallback(f.rel);
  });
}

/* ------------------------------- main ------------------------------- */
const args = parseArgs(process.argv.slice(2));
if (args.help) { usage(); process.exit(0); }
if (!args.base || !args.current || !args.out) { usage(); die('--base, --current and --out are required'); }
const base = resolve(args.base);
const current = resolve(args.current);
const out = resolve(args.out);
if (!existsSync(base) || !existsSync(current)) die('base or current directory not found');
const caseId = args.case || `tsc2-main-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}`;
mkdirSync(out, { recursive: true });

let outRel = null;
if (out.startsWith(current + sep)) {
  outRel = relative(current, out).split(sep).join('/');
} else if (isAbsolute(out) === false) {
  outRel = out.split(sep).join('/');
}

const allowRoots = new Set(args.include.map((p) => p.split('/')[0]));
const currentFiles = filterIgnored(walk(current, new Set(outRel ? outRel.split('/') : []), allowRoots), base, outRel, args.include);
const baseFiles = filterIgnored(walk(base, new Set(), allowRoots), base, null, args.include);
const baseMap = new Map(baseFiles.map((f) => [f.rel, f]));

const changed = [];
const all = {};
let skippedSame = 0;
for (const f of currentFiles) {
  const buf = readFileSync(f.abs);
  const h = sha(buf);
  all[f.rel] = h;
  const b = baseMap.get(f.rel);
  if (b) {
    const bh = sha(readFileSync(b.abs));
    if (bh === h) { skippedSame++; continue; }
  }
  changed.push({ ...f, buf, sha: h });
}
const currentSet = new Set(currentFiles.map((f) => f.rel));
const deleted = baseFiles.map((f) => f.rel).filter((rel) => !currentSet.has(rel)).sort();

function isBinary(buf) {
  const n = Math.min(buf.length, 8192);
  for (let i = 0; i < n; i++) if (buf[i] === 0) return true;
  try { new TextDecoder('utf-8', { fatal: true }).decode(buf); return false; } catch { return true; }
}

const archive = {
  format: 'tsc2pack/1',
  case: caseId,
  createdAt: new Date().toISOString(),
  base,
  ignoreMode: 'base .gitignore + builtin skips',
  includedOverrides: args.include,
  skipRoots: [...BUILTIN_SKIP],
  skipFiles: [...SKIP_FILES],
  stats: { changed: changed.length, deleted: deleted.length, unchanged: skippedSame, manifest: Object.keys(all).length },
  files: changed.map((f) => ({
    path: f.rel,
    sha256: f.sha,
    size: f.size,
    mode: f.mode,
    encoding: isBinary(f.buf) ? 'base64' : 'utf8',
    content: isBinary(f.buf) ? f.buf.toString('base64') : f.buf.toString('utf8'),
  })),
  deleted,
  all,
};

const raw = JSON.stringify(archive);
const gz = gzipSync(Buffer.from(raw, 'utf8'), { level: 9 });
const b64 = gz.toString('base64');
let parts = args.parts > 0 ? args.parts : Math.ceil(b64.length / args.maxChars);
parts = Math.max(1, Math.min(5, parts));
if (parts > 5) die('payload needs more than 5 parts; raise --max-chars or split manually');
const per = Math.ceil(b64.length / parts);

const fullSha = sha(Buffer.from(b64));
const seen = new Set();
for (let i = 0; i < parts; i++) {
  const chunk = b64.slice(i * per, (i + 1) * per);
  const partSha = sha(Buffer.from(chunk));
  const lines = [];
  for (let k = 0; k < chunk.length; k += 100) lines.push(chunk.slice(k, k + 100));
  const header = [
    'TSC2PACK/1',
    `PART ${i + 1}/${parts}`,
    `CASE ${caseId}`,
    `FULL_SHA256 ${fullSha}`,
    `PART_SHA256 ${partSha}`,
    '---PAYLOAD---',
  ];
  const file = join(out, `part-${i + 1}-of-${parts}.txt`);
  writeFileSync(file, `${header.join('\n')}\n${lines.join('\n')}\n---END---\n`, 'utf8');
  seen.add(file);
}

const applySrc = join(HERE, 'apply.mjs');
/* Ship the receiver as .txt too, so every transferred file stays text-only. */
const applyDst = join(out, 'apply.mjs.txt');
copyFileSync(applySrc, applyDst);

const totalIncluded = changed.reduce((n, f) => n + f.size, 0);
console.log(`TSC2PACK case=${caseId}`);
console.log(`base:    ${base}`);
console.log(`current: ${current}`);
console.log(`changed/new: ${changed.length} files (${(totalIncluded / 1024).toFixed(1)} KiB raw)`);
console.log(`deleted:     ${deleted.length}`);
console.log(`unchanged:   ${skippedSame} (skipped)`);
console.log(`ignored:     excluded per .gitignore + builtin${args.include.length ? `; overrides: ${args.include.join(', ')}` : ''}`);
console.log(`payload:     ${(b64.length / 1024).toFixed(1)} KiB base64, ${parts} part(s)`);
console.log(`out:         ${out}`);
for (const f of [...seen].sort()) console.log(`  ${f}`);
console.log(`  ${applyDst}`);
console.log('\nOn the target machine (base project already present):');
console.log('  cp apply.mjs.txt apply.mjs');
console.log('  node apply.mjs --target <project-dir> --dir <dir-with-parts> --backup');
console.log('Send every .txt file in the output directory; apply.mjs.txt is required.');
if (args.parts === 0 && parts >= 5) {
  console.log('Note: payload reached the 5-part cap; reduce --max-chars if a channel has a smaller file limit.');
}