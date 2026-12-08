"""Fill (and, when allowed, submit) one application form in a headless browser.

Works on any plain HTML form, with extra handling for the widgets Greenhouse, Lever and
Ashby use. Anything it cannot do honestly (login, CAPTCHA, an unanswerable required
question, a failed upload) ends as "pending" with the reason and a screenshot.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SUCCESS = re.compile(r"thank(s| you)\b.{0,60}(appl|interest|submit)|application (has been |was )?(submitted|received|sent)"
                     r"|successfully (submitted|applied)|we('ve| have) received your|application complete", re.I | re.S)
ALREADY = re.compile(r"already (applied|submitted an application)", re.I)
CAPTCHA_HINT = re.compile(r"verify (that )?you('re| are) (a )?human|complete the captcha|i'?m not a robot", re.I)

EXTRACT_JS = r"""
() => {
  const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const clean = t => (t || '').replace(/\s+/g, ' ').trim().slice(0, 300);
  const labelOf = el => {
    if (el.labels && el.labels.length) return clean([...el.labels].map(l => l.innerText).join(' '));
    const by = el.getAttribute('aria-labelledby');
    if (by) { const t = by.split(' ').map(i => document.getElementById(i)).filter(Boolean).map(n => n.innerText).join(' ');
      if (clean(t)) return clean(t); }
    if (el.getAttribute('aria-label')) return clean(el.getAttribute('aria-label'));
    const box = el.closest('fieldset, .field, .application-question, [class*="question"], [class*="Field"], [class*="field"], li, .form-group');
    if (box) { const l = box.querySelector('legend, label, [class*="label"], [class*="Label"], h3, h4');
      if (l && clean(l.innerText)) return clean(l.innerText); return clean(box.innerText).slice(0, 200); }
    return clean(el.placeholder || el.name || el.id);
  };
  const out = []; let n = 0; const groups = {};
  const els = document.querySelectorAll('input, select, textarea, [role="combobox"]');
  for (const el of els) {
    const tag = el.tagName.toLowerCase(); let type = (el.getAttribute('type') || (tag === 'input' ? 'text' : tag)).toLowerCase();
    if (['hidden', 'submit', 'button', 'reset', 'image', 'search', 'password'].includes(type)) continue;
    if (el.closest('[aria-hidden="true"]') && type !== 'file') continue;
    if (type !== 'file' && !vis(el) && !(type === 'radio' || type === 'checkbox')) continue;
    if (el.getAttribute('role') === 'combobox' || el.closest('.select__control')) type = 'combobox';
    if (tag === 'select') type = 'select';
    const req = el.required || el.getAttribute('aria-required') === 'true' || /\*\s*$/.test(labelOf(el));
    if (type === 'radio' || type === 'checkbox') {
      const name = el.name || el.closest('fieldset')?.id || ('g' + n);
      const box = el.closest('fieldset, [role="group"], [role="radiogroup"], .application-question, [class*="question"], [class*="Field"], [class*="field"]');
      const groupLabel = box ? clean((box.querySelector('legend, label, [class*="label"]') || box).innerText).slice(0, 200) : '';
      const optLabel = clean(el.labels && el.labels[0] ? el.labels[0].innerText : (el.value || ''));
      const gk = type + ':' + name;
      if (!groups[gk]) { const id = 'f' + (n++); groups[gk] = { id, type, label: groupLabel || optLabel, required: req, options: [] }; out.push(groups[gk]); }
      el.setAttribute('data-ob-id', groups[gk].id); el.setAttribute('data-ob-opt', optLabel);
      groups[gk].options.push(optLabel); if (req) groups[gk].required = true;
      continue;
    }
    const id = 'f' + (n++); el.setAttribute('data-ob-id', id);
    const f = { id, type, label: labelOf(el), required: req, name: el.name || '' };
    if (type === 'select') f.options = [...el.options].map(o => clean(o.text)).filter(t => t && !/^(select|choose|--|please select)/i.test(t));
    if (type === 'file') f.accept = el.accept || '';
    out.push(f);
  }
  for (const g of Object.values(groups)) if (g.type === 'checkbox' && g.options.length === 1) { g.type = 'single_checkbox'; g.label = g.label || g.options[0]; }
  return out;
}
"""


@dataclass
class Result:
    status: str                 # submitted | unconfirmed | ready | pending | skipped | error
    reason: str = ""
    screenshots: list = field(default_factory=list)
    answers: dict = field(default_factory=dict)


def _is_cv(f) -> bool:
    return f["type"] == "file" and re.search(r"resume|cv|curriculum", f["label"] + " " + f.get("name", ""), re.I) is not None


def _is_cover(f) -> bool:
    return f["type"] == "file" and re.search(r"cover", f["label"] + " " + f.get("name", ""), re.I) is not None


def _pick(options: list[str], value: str) -> str | None:
    v = (value or "").strip().lower()
    for o in options:
        if o.strip().lower() == v:
            return o
    for o in options:
        if v and (v in o.lower() or o.lower() in v):
            return o
    return None


async def _combobox_options(page, el) -> list[str]:
    try:
        await el.click(timeout=3000)
        await page.wait_for_timeout(400)
        opts = await page.locator('[role="option"]').all_inner_texts()
        await page.keyboard.press("Escape")
        return [o.strip() for o in opts if o.strip()][:60]
    except Exception:
        return []


async def run_application(page, job, cv_path: str, answer_fn, auto_submit: bool, shots_dir: Path) -> Result:
    """answer_fn(fields) -> {field_id: value}. Returns a Result; never raises for form problems."""
    shots_dir.mkdir(parents=True, exist_ok=True)
    base = re.sub(r"[^A-Za-z0-9]+", "_", f"{job.company}_{job.title}")[:80]
    res = Result("error")

    async def shot(tag):
        p = shots_dir / f"{base}_{tag}.png"
        try:
            await page.screenshot(path=str(p), full_page=True)
            res.screenshots.append(str(p))
        except Exception:
            pass

    await page.goto(job.apply_url, wait_until="domcontentloaded", timeout=45000)
    await page.wait_for_timeout(2500)
    # Lever/Greenhouse pages sometimes need one click on "Apply" to show the form.
    if not await page.locator("input[type=file], input[type=email]").count():
        btn = page.get_by_role("link", name=re.compile(r"^apply", re.I)).or_(page.get_by_role("button", name=re.compile(r"^apply", re.I)))
        if await btn.count():
            await btn.first.click()
            await page.wait_for_timeout(2500)
    body = await page.inner_text("body")
    if ALREADY.search(body):
        return Result("skipped", "site says already applied")
    if await page.locator("input[type=password]").count():
        await shot("login")
        res.status, res.reason = "pending", "needs a login or an account"
        return res

    fields = await page.evaluate(EXTRACT_JS)
    if not fields:
        await shot("noform")
        res.status, res.reason = "pending", "could not find the application form"
        return res
    for f in fields:
        if f["type"] == "combobox":
            f["options"] = await _combobox_options(page, page.locator(f'[data-ob-id="{f["id"]}"]').first)

    # Files: CV goes in; a required cover-letter *file* stops the run (we don't fabricate files).
    for f in fields:
        if _is_cv(f):
            try:
                await page.locator(f'[data-ob-id="{f["id"]}"]').first.set_input_files(cv_path)
                await page.wait_for_timeout(2500)   # Ashby/Greenhouse parse the CV and may prefill fields
            except Exception as ex:
                res.status, res.reason = "pending", f"CV upload failed: {ex}"
                await shot("upload")
                return res
        elif f["type"] == "file" and f["required"] and not _is_cv(f):
            res.status, res.reason = "pending", f"needs a file I don't have: {f['label']}"
            await shot("file")
            return res

    askable = [{k: v for k, v in f.items() if k in ("id", "type", "label", "required", "options")}
               for f in fields if f["type"] != "file"]
    answers = answer_fn(askable) if askable else {}
    res.answers = answers

    missing = [f["label"] for f in fields if f["type"] != "file" and f["required"] and answers.get(f["id"]) in (None, "", [])]
    for f in fields:
        if f["type"] == "file":
            continue
        v = answers.get(f["id"])
        if v in (None, "", []):
            continue
        loc = page.locator(f'[data-ob-id="{f["id"]}"]')
        try:
            t = f["type"]
            if t in ("text", "email", "tel", "url", "number", "textarea", "date"):
                await loc.first.fill(str(v))
            elif t == "select":
                opt = _pick(f.get("options", []), str(v))
                if opt is None:
                    raise ValueError(f"no option {v!r}")
                await loc.first.select_option(label=opt)
            elif t == "radio":
                opt = _pick(f.get("options", []), str(v))
                if opt is None:
                    raise ValueError(f"no option {v!r}")
                await page.locator(f'[data-ob-id="{f["id"]}"][data-ob-opt="{opt}"]').first.check(force=True)
            elif t == "single_checkbox":
                if v is True or str(v).lower() in ("true", "yes"):
                    await loc.first.check(force=True)
            elif t == "checkbox":
                for item in (v if isinstance(v, list) else [v]):
                    opt = _pick(f.get("options", []), str(item))
                    if opt:
                        await page.locator(f'[data-ob-id="{f["id"]}"][data-ob-opt="{opt}"]').first.check(force=True)
            elif t == "combobox":
                await loc.first.click()
                await loc.first.fill(str(v)) if await loc.first.is_editable() else None
                await page.wait_for_timeout(500)
                o = page.locator('[role="option"]', has_text=str(v))
                if await o.count():
                    await o.first.click()
                else:
                    await page.keyboard.press("Enter")
        except Exception as ex:
            if f["required"]:
                missing.append(f"{f['label']} (could not fill: {type(ex).__name__})")

    await shot("filled")
    if missing:
        res.status = "pending"
        res.reason = "questions I could not answer from your profile: " + "; ".join(m[:80] for m in missing[:5])
        return res
    if not auto_submit:
        res.status, res.reason = "ready", "filled, not submitted (auto_submit is off)"
        return res

    submit = page.locator("button[type=submit], input[type=submit]").or_(
        page.get_by_role("button", name=re.compile(r"submit|send application|apply", re.I)))
    if not await submit.count():
        res.status, res.reason = "pending", "no submit button found"
        return res
    await submit.last.click()
    for _ in range(20):
        await page.wait_for_timeout(1000)
        text = await page.inner_text("body")
        if SUCCESS.search(text):
            await shot("submitted")
            res.status, res.reason = "submitted", ""
            return res
    text = await page.inner_text("body")
    await shot("after_submit")
    if CAPTCHA_HINT.search(text) or await page.locator('iframe[src*="hcaptcha"], iframe[title*="challenge"]').count():
        res.status, res.reason = "pending", "CAPTCHA appeared: needs you"
    else:
        # Counts as applied for the duplicate check, so it is never sent twice.
        res.status, res.reason = "unconfirmed", "clicked submit but saw no confirmation page; check the screenshot and your email"
    return res
