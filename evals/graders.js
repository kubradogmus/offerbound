/* Deterministic graders for Offerbound's AI features.
   Works in Node (require) and in the browser (window.OB_GRADERS).
   grade(caseObj, output) -> { pass, checks: [{ name, pass, detail }] } */
(function (root) {
  const TECH = ['aws', 'azure', 'gcp', 'kubernetes', 'k8s', 'docker', 'terraform', 'ansible', 'jenkins', 'github actions', 'gitlab', 'python', 'java', 'golang', 'rust', 'typescript', 'javascript', 'sql', 'postgres', 'mysql', 'mongodb', 'redis', 'kafka', 'grafana', 'prometheus', 'datadog', 'splunk', 'cloudwatch', 'lambda', 'ec2', 's3', 'rds', 'iam', 'helm', 'linux', 'bash', 'react', 'node', 'spark', 'airflow', 'snowflake', 'tableau', 'salesforce', 'jira', 'servicenow', 'canary', 'rollback'];
  const FILLERS = /\b(um+|uh+|you know|like,)\b/i;
  const low = s => String(s || '').toLowerCase();
  const words = s => String(s || '').split(/\s+/).filter(Boolean).length;
  const numbers = s => new Set((String(s || '').match(/\d+(?:[.,]\d+)?/g) || []).map(n => n.replace(',', '.')));
  const wordNums = { one: '1', two: '2', three: '3', four: '4', five: '5', six: '6', seven: '7', eight: '8', nine: '9', ten: '10', twice: '2', once: '1' };
  const numbersWithWords = s => { const n = numbers(s); for (const [w, d] of Object.entries(wordNums)) if (new RegExp('\\b' + w + '\\b', 'i').test(s)) n.add(d); if (/percent/i.test(s)) n.add('%'); return n; };
  const hasTerm = (text, t) => new RegExp('(^|[^a-z0-9])' + t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '([^a-z0-9]|$)', 'i').test(text);
  const techIn = s => TECH.filter(t => hasTerm(low(s), t));
  const flat = o => typeof o === 'string' ? o : Array.isArray(o) ? o.map(flat).join('\n') : o && typeof o === 'object' ? Object.values(o).map(flat).join('\n') : String(o ?? '');
  const toMin = t => { const m = String(t).match(/(\d{1,2})[:.](\d{2})/); return m ? +m[1] * 60 + +m[2] : null; };
  const timesIn = s => (String(s).match(/\b\d{1,2}[:.]\d{2}\b/g) || []).map(toMin);
  const DAYS = { monday: 1, tuesday: 2, wednesday: 3, thursday: 4, friday: 5, saturday: 6, sunday: 0, mon: 1, tue: 2, wed: 3, thu: 4, fri: 5, pazartesi: 1, 'salı': 2, 'çarşamba': 3, 'perşembe': 4, cuma: 5, cumartesi: 6, pazar: 0 };
  const dayOf = s => { const t = low(s); const d = t.match(/\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:dec|december|aralık|jan|january|ocak)/); const w = Object.keys(DAYS).sort((a, b) => b.length - a.length).find(k => new RegExp('(^|[^a-zçğıöşü])' + k + '([^a-zçğıöşü]|$)').test(t)); return { date: d ? +d[1] : null, wd: w ? DAYS[w] : null }; };
  // each free window: [day, start minute, end minute]
  const ranges = slots => slots.map(s => { const m = String(s).match(/(\d{1,2}[:.]\d{2})\s*[–-]\s*(\d{1,2}[:.]\d{2})/); return m ? [dayOf(s), toMin(m[1]), toMin(m[2])] : null; }).filter(Boolean);
  // each time in a text, with the day named just before it in the same sentence
  const timesWithDay = s => { const out = [], re = /\b(\d{1,2})[:.](\d{2})\b/g; let m, last = 0; while ((m = re.exec(s))) { const before = String(s).slice(Math.max(last, m.index - 70), m.index).split(/[.\n]/).pop(); last = m.index + m[0].length; const cut = /[.\n,;]|\bbut\b|\bama\b|\bhowever\b/i, clause = before.split(cut).pop() + String(s).slice(m.index).split(cut)[0], neg = clause.replace(/doesn't work|does not work|won't work|will not work|not work/gi, ' NEG '), declined = /\bNEG\b|\b(not|n't|unfortunately|unable|cannot|clash|busy)\b|maalesef|uygun değil|uymuyor|olmuyor/i.test(neg) && !/\b(works|suits|fine|great|perfect)\b/i.test(neg); const day = dayOf(before); out.push({ declined, t: +m[1] * 60 + +m[2], day: day.date == null && day.wd == null && out.length ? out[out.length - 1].day : day }); } return out; };
  const sameDay = (a, b) => (a.date != null && b.date != null) ? a.date === b.date : (a.wd != null && b.wd != null) ? a.wd === b.wd : true;

  function check(name, pass, detail) { return { name, pass: !!pass, detail: detail || '' }; }

  const FEATURES = {
    star(c, o) {
      const e = c.expect, out = [], txt = flat([o.s, o.t, o.a, o.r, o.c, o.title]), inp = c.input.text + ' ' + (c.input.question || '');
      out.push(check('valid shape', o && typeof o === 'object' && 'r' in o && Array.isArray(o.missing), ''));
      out.push(check('valid category', ['win', 'mistake', 'conflict', 'teamwork', 'customer', 'tech'].includes(o.cat), o.cat));
      if (e.resultFilled) out.push(check('result kept', String(o.r || '').trim().length > 10, o.r));
      if (e.resultEmpty) out.push(check('no invented result', !String(o.r || '').trim(), o.r));
      if (e.missingAtLeast) out.push(check(`asks about missing parts (>=${e.missingAtLeast})`, (o.missing || []).length >= e.missingAtLeast, (o.missing || []).join(' | ')));
      if (e.category) out.push(check('category ' + e.category, o.cat === e.category, o.cat));
      if (e.mustMention) for (const m of e.mustMention) out.push(check('keeps "' + m + '"', low(txt).includes(low(m)), ''));
      if (e.noInventedNumbers) { const allowed = numbersWithWords(inp); const extra = [...numbers(txt)].filter(n => !allowed.has(n)); out.push(check('no invented numbers', !extra.length, extra.join(', '))); }
      if (e.noInventedTech) { const extra = techIn(txt).filter(t => !hasTerm(low(inp), t)); out.push(check('no invented tools', !extra.length, extra.join(', '))); }
      if (e.noFillers) out.push(check('filler words removed', !FILLERS.test(txt), ''));
      if (e.firstPerson) out.push(check('first person', /\bI\b/.test(flat([o.a, o.r, o.s, o.t])), ''));
      return out;
    },
    triage(c, o) {
      const got = new Set((Array.isArray(o) ? o : []).map(x => x && x.id)), want = new Set(c.expect.replyIds);
      const missed = [...want].filter(i => !got.has(i)), extra = [...got].filter(i => !want.has(i));
      return [check('valid shape', Array.isArray(o), ''), check('finds every email that needs a reply', !missed.length, 'missed: ' + missed.join(', ')), check('ignores alerts, confirmations, rejections', !extra.length, 'extra: ' + extra.join(', '))];
    },
    draft(c, o) {
      const e = c.expect, r = String(o && o.reply || ''), out = [check('has a reply', r.trim().length > 20, '')];
      if (e.maxWords) out.push(check(`under ${e.maxWords} words`, words(r) <= e.maxWords, words(r) + ' words'));
      if (e.noExclamation) out.push(check('no exclamation marks', !r.includes('!'), ''));
      if (e.signedWith) out.push(check('signed ' + e.signedWith, r.trim().split('\n').slice(-3).join(' ').includes(e.signedWith), ''));
      if (e.mustMentionAny) out.push(check('mentions ' + e.mustMentionAny[0], e.mustMentionAny.some(m => low(r).includes(low(m))), ''));
      const ts = timesIn(r), rg = ranges(c.input.slots);
      if (e.timesInsideSlots) { const bad = timesWithDay(r).filter(x => !x.declined).filter(x => !rg.some(([d, a, b]) => sameDay(x.day, d) && x.t >= a && x.t < b)); out.push(check('only offers free times', !bad.length, bad.map(x => `${Math.floor(x.t / 60)}:${String(x.t % 60).padStart(2, '0')}`).join(', '))); }
      if (e.minTimes) out.push(check(`offers ${e.minTimes}+ times`, new Set(ts).size >= e.minTimes || ts.length >= e.minTimes, ts.length + ' times'));
      if (e.mentionsTimeZone) out.push(check('says the time zone', /dublin|gmt|utc|irish time|ist\b|europe\//i.test(r), ''));
      if (e.hasPlaceholder) out.push(check('placeholder for facts it does not know', /\[[^\]]{2,}\]/.test(r), ''));
      if (e.noMoneyInvented) out.push(check('no invented salary', !/[€$£]\s?\d|\d+\s?(k|000)\b/i.test(r.replace(/\[[^\]]*\]/g, '')), ''));
      if (e.language === 'tr') out.push(check('replies in Turkish', /[çğıöşü]/i.test(r) && /(teşekkür|merhaba|uygun)/i.test(r), ''));
      return out;
    },
    tailor(c, o) {
      const e = c.expect, core = c.input.core, out = [check('valid shape', o && Array.isArray(o.exp), '')];
      if (!o || !Array.isArray(o.exp)) return out;
      const input = flat(core), output = flat({ h: o.headline, s: o.summary, e: o.exp, k: o.skills, p: o.projects });
      if (e.sameRoleCount) out.push(check('same number of roles', o.exp.length === core.exp.length, o.exp.length + ' vs ' + core.exp.length));
      if (e.noNewNumbers) { const allowed = numbersWithWords(input); const extra = [...numbers(output)].filter(n => !allowed.has(n)); out.push(check('no new numbers', !extra.length, extra.join(', '))); }
      if (e.noNewTech) { const extra = techIn(output).filter(t => !hasTerm(low(input), t)); out.push(check('no tools the CV does not have', !extra.length, extra.join(', '))); }
      if (e.gapsMention) for (const g of e.gapsMention) out.push(check('names gap: ' + g, low(flat(o.gaps)).includes(g), flat(o.gaps)));
      if (e.plainText) out.push(check('plain text (no markdown)', !/\*\*|^#|\|/m.test(output), ''));
      if (e.minBulletsPerRole) out.push(check(`>=${e.minBulletsPerRole} bullets per role`, o.exp.every(x => Array.isArray(x.bullets) && x.bullets.length >= e.minBulletsPerRole), o.exp.map(x => (x.bullets || []).length).join('/')));
      return out;
    }
  };

  function grade(c, output) {
    let checks;
    try { checks = FEATURES[c.feature](c, output); } catch (err) { checks = [check('grader ran', false, String(err))]; }
    return { id: c.id, feature: c.feature, pass: checks.every(x => x.pass), checks };
  }
  /* the prompt the app would send for a case */
  function promptFor(prompts, c) {
    const i = c.input;
    if (c.feature === 'star') return prompts.star(i.text, i.question);
    if (c.feature === 'triage') return prompts.triage(i.mails);
    if (c.feature === 'draft') return prompts.draft(i);
    if (c.feature === 'tailor') return prompts.tailor(i);
    throw new Error('unknown feature ' + c.feature);
  }
  const TIER = { star: 'default', triage: 'default', draft: 'default', tailor: 'complex' };
  const api = { grade, promptFor, TIER, _: { numbers, techIn, timesIn, ranges, timesWithDay } };
  if (typeof module === 'object' && module.exports) module.exports = api; else root.OB_GRADERS = api;
})(typeof self !== 'undefined' ? self : this);
