// Unit tests for the pure logic in index.html, run inside the page through window.__OB.
const { test, expect } = require('@playwright/test');
const { open } = require('./helpers');

test.beforeEach(async ({ page }) => { await open(page); });
const ob = (page, fn, arg) => page.evaluate(fn, arg);

test('slug strips accents and Turkish letters for file names', async ({ page }) => {
  expect(await ob(page, () => __OB.slug('Türkçe Hazırlık: Şirket'))).toBe('Turkce-Hazirlik-Sirket');
});

test('fix() repairs empty or broken saved state', async ({ page }) => {
  const r = await ob(page, () => { const x = __OB.fix({ apps: 'bad', cv: null }); return { apps: Array.isArray(x.apps), stories: Array.isArray(x.stories), cv: typeof x.cv, exp: Array.isArray(x.cv.exp), daily: typeof x.daily }; });
  expect(r).toEqual({ apps: true, stories: true, cv: 'object', exp: true, daily: 'object' });
});

test('fix() gives old applications a "best stage" from their stage', async ({ page }) => {
  const best = await ob(page, () => __OB.fix({ apps: [{ id: 9, co: 'X', stage: 'Interview' }] }).apps[0].best);
  expect(best).toBe(2);
});

test('setStage() remembers the furthest stage reached', async ({ page }) => {
  const r = await ob(page, () => { const a = { stage: 'Applied', best: 0 }; __OB.setStage(a, 'Final'); __OB.setStage(a, 'Rejected'); return a; });
  expect(r.stage).toBe('Rejected');
  expect(r.best).toBe(3);
});

test('jdKeywords() finds skills in a job description', async ({ page }) => {
  const k = await ob(page, () => __OB.jdKeywords('We need Python, Terraform and Kubernetes. Python daily. On-call rotation.'));
  expect(k).toEqual(expect.arrayContaining(['python', 'terraform', 'kubernetes']));
  expect(k.indexOf('python')).toBe(0); // most mentioned first
});

test('hasKw() matches synonyms, not substrings', async ({ page }) => {
  expect(await ob(page, () => __OB.hasKw('Ran clusters on k8s', 'kubernetes'))).toBe(true);
  expect(await ob(page, () => __OB.hasKw('javascript developer', 'java'))).toBe(false);
});

test('atsScore() rises when the CV covers the job keywords', async ({ page }) => {
  const r = await ob(page, () => {
    const cv = JSON.parse(JSON.stringify(__OB.S.cv)), jd = 'Python Terraform Kubernetes Grafana';
    const before = __OB.atsScore(cv, jd).score;
    cv.skills = (Array.isArray(cv.skills) ? cv.skills.join('\n') : String(cv.skills || '')) + '\nPython, Terraform, Kubernetes, Grafana';
    return { before, after: __OB.atsScore(cv, jd).score };
  });
  expect(r.after).toBeGreaterThan(r.before);
  expect(r.after).toBeLessThanOrEqual(100);
});

test('cvChecks() flags weak bullets like "Responsible for"', async ({ page }) => {
  const ok = await ob(page, () => {
    const cv = JSON.parse(JSON.stringify(__OB.S.cv));
    const weak = { ...cv, exp: [{ ...cv.exp[0], bullets: 'Responsible for servers\nHelped with deploys\nWorked on tickets' }] };
    const strong = { ...cv, exp: [{ ...cv.exp[0], bullets: 'Cut deploy time by 40% with a canary pipeline' }] };
    const passed = c => __OB.cvChecks(c).filter(x => x[0]).length;
    return passed(strong) > passed(weak);
  });
  expect(ok).toBe(true);
});

test('CSV round trip keeps commas, quotes and new lines', async ({ page }) => {
  const r = await ob(page, () => {
    const rows = [{ co: 'Acme, Inc', role: 'SRE "II"', notes: 'line 1\nline 2' }];
    return __OB.parseCSV(__OB.toCSV(['co', 'role', 'notes'], rows));
  });
  expect(r[0]).toMatchObject({ co: 'Acme, Inc', role: 'SRE "II"', notes: 'line 1\nline 2' });
});

test('famOf() sorts roles into CV families', async ({ page }) => {
  const f = await ob(page, () => [__OB.famOf({ role: 'Site Reliability Engineer', why: '' }), __OB.famOf({ role: 'Florist', why: '' })]);
  expect(f[0]).not.toBe('General');
  expect(f[1]).toBe('General');
});

test('every practice question has a known category', async ({ page }) => {
  const bad = await ob(page, () => __OB.QS.filter(q => q[0] !== 'intro' && !(q[0] in __OB.CATS)).map(q => q[1]));
  expect(bad).toEqual([]);
});

test('localISO() formats a date without a time zone suffix', async ({ page }) => {
  expect(await ob(page, () => __OB.localISO(new Date()))).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$/);
});
