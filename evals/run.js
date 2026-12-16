#!/usr/bin/env node
/* Run the golden set.
   node evals/run.js --replay evals/results/<file>.json   grade saved outputs (no model calls)
   ANTHROPIC_API_KEY=... node evals/run.js [--model claude-sonnet-5-5] [--only star]   call the model, then grade
   The app has the same runner built in: open the page in Claude and go to #evals. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const { grade, promptFor } = require('./graders');
const root = path.resolve(__dirname, '..');
const args = process.argv.slice(2), arg = k => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : null; };

function loadPrompts() {
  const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
  const block = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).find(s => s.includes('window.OB_PROMPTS'));
  const ctx = { window: {} }; vm.runInNewContext(block, ctx); return ctx.window.OB_PROMPTS;
}
const parseJSON = t => { const s = String(t).replace(/^```(?:json)?\s*|\s*```$/g, '').trim(); try { return JSON.parse(s); } catch { const m = s.match(/[\[{][\s\S]*[\]}]/); return m ? JSON.parse(m[0]) : null; } };

async function callModel(prompt, model) {
  const r = await fetch('https://api.anthropic.com/v1/messages', { method: 'POST',
    headers: { 'content-type': 'application/json', 'x-api-key': process.env.ANTHROPIC_API_KEY, 'anthropic-version': '2023-06-01' },
    body: JSON.stringify({ model, max_tokens: 2000, messages: [{ role: 'user', content: prompt }] }) });
  if (!r.ok) throw new Error('API ' + r.status + ': ' + (await r.text()).slice(0, 200));
  return parseJSON((await r.json()).content.map(c => c.text || '').join(''));
}

function report(results, label) {
  const by = {};
  for (const r of results) { (by[r.feature] ||= []).push(r); }
  console.log(`\nOfferbound evals: ${label}\n`);
  for (const [f, rs] of Object.entries(by)) {
    console.log(`${f.padEnd(7)} ${rs.filter(r => r.pass).length}/${rs.length} cases pass`);
    for (const r of rs) {
      console.log(`  ${r.pass ? 'PASS' : 'FAIL'} ${r.id}`);
      for (const c of r.checks) if (!c.pass) console.log(`       x ${c.name}${c.detail ? ': ' + c.detail : ''}`);
    }
  }
  const p = results.filter(r => r.pass).length, cks = results.flatMap(r => r.checks);
  console.log(`\nTotal: ${p}/${results.length} cases, ${cks.filter(c => c.pass).length}/${cks.length} checks\n`);
  return p === results.length;
}

(async () => {
  const golden = JSON.parse(fs.readFileSync(path.join(__dirname, 'golden.json'), 'utf8'));
  const only = arg('--only'), cases = golden.cases.filter(c => !only || c.feature === only);
  const replay = arg('--replay');
  let outputs = {}, label;
  if (replay) { const saved = JSON.parse(fs.readFileSync(replay, 'utf8')); outputs = saved.outputs; label = `${path.basename(replay)} (${saved.model || 'unknown model'}, ${saved.date || ''})`; }
  else {
    if (!process.env.ANTHROPIC_API_KEY) { console.error('Set ANTHROPIC_API_KEY, or use --replay <file>, or run the evals in the app (#evals).'); process.exit(2); }
    const model = arg('--model') || process.env.OB_EVAL_MODEL || 'claude-sonnet-5-5', prompts = loadPrompts();
    for (const c of cases) { process.stdout.write('.'); try { outputs[c.id] = await callModel(promptFor(prompts, c), model); } catch (e) { outputs[c.id] = { error: String(e) }; } }
    const file = path.join(__dirname, 'results', `${new Date().toISOString().slice(0, 10)}-${model}.json`);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, JSON.stringify({ model, date: new Date().toISOString(), outputs }, null, 2));
    label = `${model}, saved to ${path.relative(root, file)}`;
  }
  const ok = report(cases.filter(c => c.id in outputs).map(c => grade(c, outputs[c.id])), label);
  process.exit(ok ? 0 : 1);
})();
