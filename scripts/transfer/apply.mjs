#!/usr/bin/env node
/* TSC2PACK receiver.
   Usage:
     node apply.mjs --target /path/to/TSConstructor [--dir ./pack] [--dry-run] [--backup] [--prune]
   Reads part-*-of-*.txt in --dir (default: current directory), verifies hashes,
   writes changed/new files, removes files deleted relative to the base project,
   then verifies every manifest entry.

   No npm dependencies. Node 18+. */
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, statSync, rmSync, copyFileSync, chmodSync } from 'node:fs';
import { resolve, dirname, join, relative, sep } from 'node:path';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';

const BUILTIN_SKIP = new Set(['.git', 'node_modules', 'dist', 'dist-ssr', 'artifacts', '.claude', '.vite', '.cache', 'coverage', '__pycache__', '.pytest_cache', '.idea', '.vscode']);
const SKIP_FILES = new Set(['.DS_Store', 'Thumbs.db']);

function die(msg) { console.error(`ERROR ${msg}`); process.exit(1); }
function sha(buf) { return createHash('sha256').update(buf).digest('hex'); }
function parseArgs(argv) {
  const out = { parts: [], dir: '.', dry: false, backup: false, prune: false, target: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--target') out.target = argv[++i];
    else if (a === '--dir') out.dir = argv[++i];
    else if (a === '--part') out.parts.push(argv[++i]);
    else if (a === '--dry-run') out.dry = true;
    else if (a === '--backup') out.backup = true;
    else if (a === '--prune') out.prune = true;
    else if (a === '--help' || a === '-h') out.help = true;
    else die(`unknown argument: ${a}`);
  }
  return out;
}
function usage() {
  console.log(`TSC2PACK receiver

  node apply.mjs --target <project-dir> [options]

Options:
  --dir <dir>      directory containing part-*-of-*.txt (default: .)
  --part <file>    explicit part file (repeatable; overrides --dir scan)
  --dry-run        verify and print actions without writing
  --backup         copy overwritten/deleted files to .tsc2pack-backup/<timestamp>/
  --prune          delete files that are absent from the packed project (skips ignored dirs)
  -h, --help       this help`);
}
function listParts(dir) {
  if (!existsSync(dir)) die(`directory not found: ${dir}`);
  return readdirSync(dir)
    .filter((f) => /^part-\d+-of-\d+\.txt$/.test(f))
    .map((f) => join(dir, f))
    .sort((a, b) => {
      const n = (s) => Number(/part-(\d+)-of-/.exec(s)[1]);
      return n(a) - n(b);
    });
}
function parsePart(file) {
  const text = readFileSync(file, 'utf8');
  const lines = text.split(/\r?\n/);
  if (lines[0] !== 'TSC2PACK/1') die(`${file}: not a TSC2PACK/1 file`);
  const meta = {};
  let i = 1;
  for (; i < lines.length; i++) {
    if (lines[i] === '---PAYLOAD---') break;
    const m = /^([A-Z_]+)\s+(.*)$/.exec(lines[i]);
    if (m) meta[m[1]] = m[2].trim();
  }
  if (i >= lines.length) die(`${file}: missing ---PAYLOAD---`);
  const payload = [];
  for (i++; i < lines.length; i++) {
    if (lines[i] === '---END---') break;
    payload.push(lines[i].trim());
  }
  const data = payload.join('');
  if (meta.PART_SHA256 && sha(Buffer.from(data)) !== meta.PART_SHA256) die(`${file}: part checksum mismatch`);
  const m = /^(\d+)\/(\d+)$/.exec(meta.PART || '');
  if (!m) die(`${file}: bad PART header`);
  return { file, index: Number(m[1]), total: Number(m[2]), case: meta.CASE, fullSha: meta.FULL_SHA256, data };
}
function walk(root, skipNames) {
  const out = [];
  const rec = (dir) => {
    for (const name of readdirSync(dir)) {
      if (skipNames.has(name)) continue;
      const p = join(dir, name);
      const st = statSync(p);
      if (st.isDirectory()) rec(p);
      else if (st.isFile()) out.push(relative(root, p).split(sep).join('/'));
    }
  };
  rec(root);
  return out;
}

const args = parseArgs(process.argv.slice(2));
if (args.help) { usage(); process.exit(0); }
if (!args.target) { usage(); die('--target is required'); }
const target = resolve(args.target);
if (!existsSync(target) || !statSync(target).isDirectory()) die(`target directory not found: ${target}`);
if (!existsSync(join(target, 'package.json'))) die(`target does not look like the project (no package.json): ${target}`);

const files = args.parts.length ? args.parts.map((p) => resolve(p)) : listParts(resolve(args.dir));
if (!files.length) die(`no part-*-of-*.txt found in ${resolve(args.dir)}`);
const parts = files.map(parsePart).sort((a, b) => a.index - b.index);
const total = parts[0].total;
if (parts.length !== total) die(`expected ${total} parts, found ${parts.length}`);
const caseId = parts[0].case;
for (let k = 0; k < parts.length; k++) {
  const p = parts[k];
  if (p.total !== total) die(`part count mismatch in ${p.file}`);
  if (p.index !== k + 1) die(`missing/duplicate part: expected ${k + 1}, got ${p.index}`);
  if (p.case !== caseId) die(`case id mismatch: ${p.case} vs ${caseId}`);
}
const b64 = parts.map((p) => p.data).join('');
if (parts[0].fullSha && sha(Buffer.from(b64)) !== parts[0].fullSha) die('full payload checksum mismatch');
let archive;
try {
  archive = JSON.parse(gunzipSync(Buffer.from(b64, 'base64')).toString('utf8'));
} catch (e) {
  die(`cannot decode payload: ${e.message}`);
}
if (archive.format !== 'tsc2pack/1') die(`unsupported archive format: ${archive.format}`);
if (!Array.isArray(archive.files) || !Array.isArray(archive.deleted)) die('archive missing files/deleted');

/* Phase 1: verify all archived content before touching the target. */
for (const f of archive.files) {
  const buf = f.encoding === 'base64' ? Buffer.from(f.content, 'base64') : Buffer.from(f.content, 'utf8');
  if (buf.length !== f.size) die(`archive size mismatch: ${f.path}`);
  if (sha(buf) !== f.sha256) die(`archive content hash mismatch: ${f.path}`);
}

const stamp = new Date().toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
const backupDir = join(target, '.tsc2pack-backup', stamp);
function backup(rel) {
  const src = join(target, rel);
  if (!existsSync(src)) return;
  const dst = join(backupDir, rel);
  mkdirSync(dirname(dst), { recursive: true });
  copyFileSync(src, dst);
}

console.log(`TSC2PACK case=${caseId} parts=${total} files=${archive.files.length} deletions=${archive.deleted.length}`);
if (archive.base) console.log(`base hint: ${archive.base}`);

for (const f of archive.files) {
  const abs = join(target, f.path);
  const action = existsSync(abs) ? 'update' : 'create';
  console.log(`  ${action} ${f.path}`);
  if (args.dry) continue;
  if (args.backup && action === 'update') backup(f.path);
  mkdirSync(dirname(abs), { recursive: true });
  const buf = f.encoding === 'base64' ? Buffer.from(f.content, 'base64') : Buffer.from(f.content, 'utf8');
  writeFileSync(abs, buf);
  if (f.mode) { try { chmodSync(abs, f.mode); } catch {} }
}
for (const rel of archive.deleted) {
  const abs = join(target, rel);
  if (!existsSync(abs)) continue;
  console.log(`  delete ${rel}`);
  if (args.dry) continue;
  if (args.backup) backup(rel);
  rmSync(abs, { force: true });
  let dir = dirname(abs);
  while (dir.startsWith(target) && dir !== target) {
    try { if (readdirSync(dir).length) break; rmSync(dir, { recursive: true, force: true }); } catch { break; }
    dir = dirname(dir);
  }
}

if (args.dry) {
  console.log(`\nRESULT: DRY-RUN OK — ${archive.files.length} file(s) would be written, ${archive.deleted.length} deleted.`);
  process.exit(0);
}

/* Phase 2: verify the final state against the full manifest. */
let mismatches = 0;
const expected = archive.all || {};
for (const [rel, want] of Object.entries(expected)) {
  const abs = join(target, rel);
  if (!existsSync(abs)) { console.log(`  MISSING ${rel}`); mismatches++; continue; }
  if (sha(readFileSync(abs)) !== want) { console.log(`  DIFF ${rel}`); mismatches++; }
}
let extras = [];
if (args.prune) {
  /* If the pack explicitly included a normally-skipped root (e.g. artifacts),
     prune must descend into it as well, otherwise stale files survive. */
  const expectedRoots = new Set(Object.keys(expected).map((p) => p.split('/')[0]));
  const skip = new Set([...BUILTIN_SKIP, ...(archive.skipRoots || [])].filter((n) => !expectedRoots.has(n)));
  const skipFiles = new Set([...SKIP_FILES, ...(archive.skipFiles || [])]);
  extras = walk(target, skip).filter((rel) => !(rel in expected) && !skipFiles.has(rel.split('/').pop()) && !rel.startsWith('.tsc2pack-backup/'));
  for (const rel of extras) {
    console.log(`  prune ${rel}`);
    if (!args.dry) { if (args.backup) backup(rel); rmSync(join(target, rel), { force: true }); }
  }
}
if (mismatches) {
  console.log(`\nRESULT: ${mismatches} mismatch(es) after apply.`);
  process.exit(1);
}
console.log(`\nRESULT: OK — ${archive.files.length} file(s) written, ${archive.deleted.length} deleted${args.prune ? `, ${extras.length} pruned` : ''}.${args.dry ? ' (dry-run)' : ''}`);
if (archive.deleted.length) console.log('Note: deleted paths were absent from the packed project.');
if (!args.prune) console.log('Extra files, if any, were not removed (use --prune to enforce an exact mirror).');