// End-to-end tests: click through the app like a user would.
const { test, expect } = require('@playwright/test');
const { open } = require('./helpers');

const TABS = ['practice', 'prep', 'cv', 'stories', 'queue', 'tracker', 'inbox', 'activity', 'playbook'];

test('every tab opens with no errors, outside Claude', async ({ page }) => {
  const errors = await open(page);
  for (const t of TABS) {
    await page.goto(page.url().split('#')[0] + '#' + t);
    await expect(page.locator('#v-' + t)).toBeVisible();
  }
  expect(errors).toEqual([]);
});

test('data survives a reload (local storage)', async ({ page }) => {
  await open(page, { hash: 'tracker' });
  await page.locator('summary', { hasText: 'Add an application' }).click();
  await page.fill('#tCo', 'Reload Test Ltd');
  await page.fill('#tRole', 'Platform Engineer');
  await page.fill('#tDate', '2026-12-01');
  await page.click('#tForm button[type=submit]');
  await page.reload();
  await expect(page.locator('#v-tracker')).toContainText('Reload Test Ltd');
});

test('duplicate application warning', async ({ page }) => {
  await open(page, { hash: 'tracker' });
  const first = await page.evaluate(() => __OB.S.apps[0]);
  await page.locator('summary', { hasText: 'Add an application' }).click();
  await page.fill('#tCo', first.co);
  await page.fill('#tRole', first.role);
  await page.dispatchEvent('#tRole', 'input');
  await expect(page.locator('#tDup')).toContainText('Possible duplicate');
});

test('prep for a job builds questions from a job description', async ({ page }) => {
  await open(page, { hash: 'prep' });
  await page.fill('#jCo', 'Acme');
  await page.fill('#jRole', 'SRE');
  await page.fill('#jJD', 'You will run Kubernetes on AWS, own on-call and automate with Python and Terraform.');
  await page.click('#jGo');
  await expect(page.locator('#v-prep')).toContainText(/Kubernetes|Terraform|Python/);
});

test('Interviews tab drafts a reply and never sends email', async ({ page }) => {
  const errors = await open(page, { claude: true, hash: 'inbox' });
  await page.click('#ibScan');
  await expect(page.locator('#ibList')).toContainText('Acme');
  await expect(page.locator('#ibCal')).toContainText('Interview for SRE with Acme');
  await page.click('[data-dr="0"]');
  await expect(page.locator('#dt0')).toHaveValue(/Thursday 10 December/);
  await page.click('[data-gd="0"]');
  const tools = await page.evaluate(() => window.__calls.filter(c => c[0] !== 'AI').map(c => c[1]));
  expect(tools).toContain('create_draft');
  expect(tools.filter(t => /send|reply|forward/.test(t))).toEqual([]);
  const draft = await page.evaluate(() => window.__calls.find(c => c[1] === 'create_draft')[2]);
  expect(draft).toMatchObject({ replyToMessageId: 'm1', to: ['sam@acme.com'], subject: 'Re: Interview invitation' });
  expect(errors).toEqual([]);
});

test('Interviews tab explains what to do outside Claude', async ({ page }) => {
  await open(page, { hash: 'inbox' });
  await expect(page.locator('#ibScan')).toBeDisabled();
});

test('activity log records what you did', async ({ page }) => {
  await open(page, { claude: true, hash: 'inbox' });
  await page.click('#ibScan');
  await page.click('[data-dr="0"]');
  await expect(page.locator('#dt0')).toBeVisible();
  const types = await page.evaluate(() => __OB.S.log.map(l => l.type || l.t));
  expect(types).toEqual(expect.arrayContaining(['inbox_check', 'draft']));
});

test('evals screen runs the golden set and grades it', async ({ page }) => {
  const errors = await open(page, { claude: true, hash: 'evals' });
  await page.click('#evRun');
  await expect(page.locator('#evSt')).toContainText('Done', { timeout: 15000 });
  // the fake Claude returns canned answers, so some cases fail: what matters is that all 13 ran and were graded
  await expect(page.locator('.ev3')).toHaveCount(13);
  await expect(page.locator('#evOut .kpi').first()).toContainText('/13');
  expect(errors).toEqual([]);
});

test('interface switches to Türkçe and back to English', async ({ page }) => {
  const errors = await open(page, { hash: 'tracker' });
  await page.selectOption('#uiLang', 'tr');
  await expect(page.locator('#nav')).toContainText('Başvurular');
  await expect(page.locator('#v-tracker')).toContainText('Toplam başvuru');
  await expect(page.locator('#tQ')).toHaveAttribute('placeholder', 'Şirket, rol, not ara…');
  // stored values stay in English even though the options are shown in Turkish
  expect(await page.locator('#tSrc option').first().getAttribute('value')).toBe('Job board');
  await page.reload();
  await expect(page.locator('#nav')).toContainText('Başvurular');
  await page.selectOption('#uiLang', 'en');
  await expect(page.locator('#nav')).toContainText('Applications');
  await expect(page.locator('#tQ')).toHaveAttribute('placeholder', 'Search company, role, notes…');
  expect(errors).toEqual([]);
});

test('another language is translated by Claude once and cached', async ({ page }) => {
  await page.addInitScript(() => { window.__fakeTranslate = true; });
  const errors = await open(page, { claude: true, hash: 'practice' });
  await page.waitForTimeout(300);
  await page.selectOption('#uiLang', 'de');
  await expect(page.locator('#nav')).toContainText('[de] Practice', { timeout: 10000 });
  expect(await page.evaluate(() => !!localStorage.getItem('ob-i18n-de'))).toBe(true);
  expect(errors).toEqual([]);
});

test('mock interview: typed answers get a review with STAR, most-used words and tips', async ({ page }) => {
  const errors = await open(page, { hash: 'practice' });
  await page.selectOption('#mSrc', 'r:sre');
  await page.selectOption('#mN', '3');
  await page.click('#mGo');
  await expect(page.locator('#mPos')).toContainText('Question 1 of 3');
  const answers = [
    'At my last job we had too many alerts. My goal was to cut the noise. I built a Python script that grouped alarms and tuned thresholds with Terraform. As a result we reduced pages by 60 percent.',
    'Good monitoring is good dashboards, good alerts and good runbooks.',
  ];
  for (const a of answers) {
    await page.click('#mAns');
    await page.fill('#mText', a);
    await page.click('#mAns');
    await expect(page.locator('#mPos')).not.toContainText(`Question ${answers.indexOf(a) + 1} of`);
  }
  await page.click('#mSkip');
  const rev = page.locator('#mRev');
  await expect(rev).toBeVisible();
  await expect(rev).toContainText('2/3');
  await expect(rev.locator('.mq').first().locator('.st.on')).toHaveCount(4);
  await expect(rev).toContainText('good ×4');
  await expect(rev).toContainText('No clear result');
  await expect(rev).toContainText('Skipped.');
  expect(errors).toEqual([]);
});
