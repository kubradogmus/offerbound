// Shared helpers: open the app with or without a fake Claude runtime.
const URL = 'http://localhost:8123/index.html';

// A fake window.claude so the "inside Claude" features can be tested offline.
// Every MCP call is recorded in window.__calls so tests can check what was (and was not) called.
const FAKE_CLAUDE = `
window.__OB_TEST__ = true; window.__calls = []; window.__saved = []; window.__db = {};
const db = { doc: p => ({ get: async () => ({ exists: !!window.__db[p], data: () => window.__db[p] }), set: async d => { window.__db[p] = d } }), collection: () => ({}) };
const ai = async () => ({ text: '' });
ai.json = async prompt => {
  window.__calls.push(['AI', prompt.slice(0, 60)]);
  if (prompt.includes('Translate these interface strings')) { const arr = JSON.parse(prompt.slice(prompt.lastIndexOf('["'))); return arr.map(s => '[de] ' + s); }
  if (prompt.includes('STAR story')) return { title: 'Fixing flaky deploys', cat: 'win', s: 'Deploys failed twice a week.', t: 'Make them reliable.', a: 'Added retries and a canary step.', r: '', c: '', missing: ['What was the result?'], tip: 'Add a number.' };
  if (prompt.includes('need a reply from them')) return [{ id: 't1', company: 'Acme', kind: 'schedule', summary: 'Asks for availability.', proposed: 'Thu 10 Dec 10:00' }];
  if (prompt.includes('Draft a short')) return { reply: 'Hi Sam,\\n\\nThursday 10 December at 10:00 works for me.\\n\\nBest,\\nAlex', notes: '' };
  if (prompt.includes('email summaries')) return [{ id: 't1', company: 'Acme', role: 'SRE', status: 'interview', date: '2026-12-01', channel: 'Company site' }];
  return null;
};
const mcp = { callTool: async (server, tool, input) => {
  window.__calls.push([server, tool, input]);
  if (tool === 'search_threads') return { payload: { threads: [{ id: 't1', messages: [{ id: 'm1', subject: 'Interview invitation', sender: 'sam@acme.com', snippet: 'Are you free?' }] }] } };
  if (tool === 'get_thread') return { payload: { messages: [{ id: 'm1', sender: 'Sam <sam@acme.com>', plaintextBody: 'Could you do Thu 10 Dec 10:00?' }] } };
  if (tool === 'suggest_time') return { payload: { timeSlots: [{ startTime: '2099-12-10T10:00:00Z', endTime: '2099-12-10T10:45:00Z' }] } };
  if (tool === 'list_events') return { payload: { events: [{ summary: 'Interview for SRE with Acme', start: { dateTime: '2099-12-09T12:00:00Z' } }] } };
  if (tool === 'create_draft') return { payload: { id: 'd1' } };
  throw Object.assign(new Error('unexpected tool ' + tool), { code: 'test' });
} };
const downloads = { save: async ({ filename, data }) => { const b = await new Response(data).arrayBuffer(); window.__saved.push({ filename, size: b.byteLength }); return { status: 'saved' } } };
window.claude = { use: async n => ({ db, user: { id: async () => 'u1' }, sample: ai, mcp, downloads })[n] || null };
`;

async function open(page, { claude = false, hash = '' } = {}) {
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  // No network in tests: CDN libraries and web fonts are blocked.
  await page.route(u => !u.href.startsWith('http://localhost:8123/'), r => r.abort());
  await page.addInitScript(claude ? FAKE_CLAUDE : 'window.__OB_TEST__ = true;');
  await page.goto(URL + (hash ? '#' + hash : ''));
  await page.waitForFunction(() => window.__OB);
  return errors;
}
module.exports = { open, URL };
