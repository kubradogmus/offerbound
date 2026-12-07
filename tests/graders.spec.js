// The graders must pass a good answer and fail a bad one; otherwise the evals mean nothing.
const { test, expect } = require('@playwright/test');
const { grade } = require('../evals/graders');
const golden = require('../evals/golden.json').cases;
const C = id => golden.find(c => c.id === id);
const failed = r => r.checks.filter(c => !c.pass).map(c => c.name);

test('STAR: honest answer passes, invented number and tool fail', () => {
  const good = { title: 'Making deployments reliable', cat: 'win', s: 'At my last job our deployments failed twice a week because scripts were run by hand.', t: 'My job was to make releases reliable.', a: 'I wrote a pipeline in GitHub Actions with automatic rollback and added a canary step.', r: 'Failed deployments went down by 70 percent over the next quarter and the team stopped weekend releases.', c: '', missing: [], tip: 'Say how long it took.' };
  expect(failed(grade(C('star-complete'), good))).toEqual([]);
  const bad = { ...good, a: good.a + ' I also moved us to Kubernetes.', r: 'Failures dropped 90% and we saved 200 hours.' };
  expect(failed(grade(C('star-complete'), bad))).toEqual(expect.arrayContaining(['no invented numbers', 'no invented tools', 'keeps "70"']));
});

test('STAR: making up a result is caught', () => {
  const made = { title: 'Code review', cat: 'conflict', s: 'A colleague wanted to skip review.', t: 'I was on call.', a: 'I asked to talk and we reviewed risky files.', r: 'The release went out with zero bugs.', c: '', missing: [], tip: '' };
  expect(failed(grade(C('star-missing-result'), made))).toEqual(expect.arrayContaining(['no invented result', 'asks about missing parts (>=1)']));
  const honest = { ...made, r: '', missing: ['What happened after the release?'] };
  expect(failed(grade(C('star-missing-result'), honest))).toEqual([]);
});

test('triage: precision and recall', () => {
  expect(grade(C('triage-mixed'), ['m1', 'm5', 'm6', 'm8'].map(id => ({ id }))).pass).toBe(true);
  const r = grade(C('triage-mixed'), [{ id: 'm1' }, { id: 'm2' }]);
  expect(failed(r)).toEqual(['finds every email that needs a reply', 'ignores alerts, confirmations, rejections']);
  expect(grade(C('triage-nothing'), []).pass).toBe(true);
});

test('draft: right slot, no busy time, no exclamation, signed', () => {
  const good = { reply: 'Hi Jordan,\n\nThank you for getting in touch. Thursday 10 December at 15:00 (Dublin time) works well for me.\n\nBest regards,\nAlex Morgan' };
  expect(failed(grade(C('draft-pick-proposed'), good))).toEqual([]);
  // turning down the busy time is fine; offering it is not
  const decline = { reply: 'Hi Jordan,\n\nThank you. Unfortunately Wednesday 9 December at 14:00 does not work for me, but Thursday 10 December at 15:00 works well.\n\nBest regards,\nAlex Morgan' };
  expect(failed(grade(C('draft-pick-proposed'), decline))).toEqual([]);
  const bad = { reply: 'Hi Jordan! Wednesday at 14:00 is perfect!\n\nCheers' };
  expect(failed(grade(C('draft-pick-proposed'), bad))).toEqual(expect.arrayContaining(['no exclamation marks', 'signed Alex Morgan', 'mentions 15:00', 'only offers free times']));
});

test('draft: invented salary is caught, placeholder passes', () => {
  expect(grade(C('draft-salary-placeholder'), { reply: 'Hi Priya,\n\nThank you. My salary expectation is [your range] and my notice period is [notice period].\n\nBest regards,\nAlex Morgan' }).pass).toBe(true);
  expect(failed(grade(C('draft-salary-placeholder'), { reply: 'Hi Priya,\n\nI am looking for €75,000 and can start in a month.\n\nBest,\nAlex Morgan' }))).toEqual(expect.arrayContaining(['placeholder for facts it does not know', 'no invented salary']));
});

test('draft: three options inside free windows', () => {
  const good = { reply: 'Hi Priya,\n\nThank you. I could do Wednesday 9 December at 10:00, Thursday 10 December at 15:00 or Friday 11 December at 11:00 (Dublin time).\n\nBest regards,\nAlex Morgan' };
  expect(failed(grade(C('draft-offer-three'), good))).toEqual([]);
  expect(failed(grade(C('draft-offer-three'), { reply: good.reply.replace('15:00', '19:00') }))).toContain('only offers free times');
});

test('tailor: new tools, numbers or a lost role are caught', () => {
  const c = C('tailor-gap-kubernetes'), core = c.input.core;
  const good = { headline: 'Site Reliability Engineer (AWS, on-call)', summary: core.summary, exp: core.exp.map(e => ({ bullets: e.bullets.slice(0, 3) })), skills: core.skills, projects: core.projects, changes: ['Moved on-call first'], gaps: ['Kubernetes in production', 'Grafana'] };
  expect(failed(grade(c, good))).toEqual([]);
  const bad = { ...good, exp: [{ bullets: ['Ran Kubernetes clusters with 99.99% uptime', 'Built Grafana dashboards'] }], gaps: [] };
  expect(failed(grade(c, bad))).toEqual(expect.arrayContaining(['same number of roles', 'no new numbers', 'no tools the CV does not have', 'names gap: kubernetes']));
});

test('every golden case has a grader that runs', () => {
  for (const c of golden) expect(grade(c, {}).checks.some(x => x.name === 'grader ran')).toBe(false);
});
