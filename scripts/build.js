// Build the static site into dist/: index.html plus the fonts it loads.
// `--check` only verifies that the page's script parses (used in CI and deploy).
const fs = require('fs');
const path = require('path');
const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');

const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
if (!scripts.length) throw new Error('No inline <script> found in index.html');
scripts.forEach((s, i) => { try { new Function(s); } catch (e) { console.error(`Script ${i + 1} does not parse: ${e.message}`); process.exit(1); } });
if (/@gmail\.com|@outlook\.com|@yahoo\.com/.test(html)) { console.error('index.html contains a personal email address'); process.exit(1); }
console.log(`ok: ${scripts.length} scripts parse`);
if (process.argv.includes('--check')) process.exit(0);

const dist = path.join(root, 'dist');
fs.rmSync(dist, { recursive: true, force: true });
fs.mkdirSync(path.join(dist, 'fonts'), { recursive: true });
fs.writeFileSync(path.join(dist, 'index.html'), html);
// everything the page fetches at run time: fonts, interface languages, eval set
for (const dir of ['fonts', 'i18n', 'evals']) {
  fs.mkdirSync(path.join(dist, dir), { recursive: true });
  for (const f of fs.readdirSync(path.join(root, dir)))
    if (/\.(ttf|woff2|json|js|txt)$/.test(f) && f !== 'run.js') fs.copyFileSync(path.join(root, dir, f), path.join(dist, dir, f));
}
console.log('built dist/');
