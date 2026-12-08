"""The two model calls: does this job fit, and what goes in each form field.

The model only ever sees the user's own profile and CV text. Anything it cannot answer
from those comes back as null, and a required null stops the application.
"""
from __future__ import annotations

import json
import os
import re

MODEL = os.environ.get("OFFERBOUND_MODEL", "claude-sonnet-5-5")

RULES = """Hard rules:
- Use ONLY facts from PROFILE and CV below. Never invent experience, skills, employers, dates, numbers or certificates.
- If a question cannot be answered truthfully from PROFILE/CV, return null for it. Do not guess.
- Questions about why the candidate left or is leaving a job: always null.
- Optional demographic/diversity questions (race, ethnicity, veteran, disability, sexual orientation): use PROFILE.demographics if it has an answer, otherwise the "decline / prefer not to say" option.
- Salary: follow PROFILE.salary_rule exactly.
- Consent / privacy / terms / data-processing checkboxes that the application requires: true.
- Marketing / newsletter / "keep me informed about other roles" checkboxes: false unless PROFILE says otherwise.
- Write in plain, specific English. No buzzwords, no em dashes. Short answers unless the field clearly wants more (then 3-6 sentences)."""


class LLM:
    def __init__(self, api_key: str | None = None, client=None):
        if client is not None:
            self.client = client
        else:
            import anthropic
            self.client = anthropic.Anthropic(api_key=api_key)
        self.calls = 0

    def _ask(self, system: str, user: str, max_tokens: int = 2000) -> dict | list:
        self.calls += 1
        msg = self.client.messages.create(model=MODEL, max_tokens=max_tokens, system=system,
                                          messages=[{"role": "user", "content": user}])
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        return parse_json(text)

    def assess(self, job, profile: dict, cv_text: str) -> dict:
        system = ("You screen job postings for one candidate. Be strict: recommend applying only when the "
                  "candidate meets the core requirements of the role at its stated level. " + RULES)
        user = f"""PROFILE (JSON):
{json.dumps(_public_profile(profile), ensure_ascii=False)}

CV:
{cv_text[:12000]}

JOB: {job.company} | {job.title} | {job.location}
{job.description[:9000]}

Return JSON only:
{{"apply": true|false,
  "reason": "one short sentence",
  "cv": one of {list(profile.get("cv_by_role", {}).keys())},
  "gaps": ["requirements the candidate clearly lacks"]}}"""
        return self._ask(system, user, 600)

    def answer(self, job, fields: list[dict], profile: dict, cv_text: str) -> dict:
        system = "You fill in one job application form for the candidate. " + RULES
        user = f"""PROFILE (JSON):
{json.dumps(_public_profile(profile), ensure_ascii=False)}

CV:
{cv_text[:12000]}

JOB: {job.company} | {job.title} | {job.location}
{job.description[:5000]}

FORM FIELDS (JSON list; "options" lists the allowed choices when there are any):
{json.dumps(fields, ensure_ascii=False)}

Return JSON only: an object mapping each field "id" to its value:
- text/textarea/email/tel/url/number: a string
- select/radio/combobox: exactly one of its options (copy the option text)
- checkbox group: a list of option texts; single checkbox: true or false
- null when you cannot answer truthfully from PROFILE/CV.
Skip file fields."""
        out = self._ask(system, user, 4000)
        return out if isinstance(out, dict) else {}


def _public_profile(p: dict) -> dict:
    """Everything except internal settings the model does not need."""
    drop = {"auto_submit", "watchlist", "rules", "report_email", "company_limits", "cv_files"}
    return {k: v for k, v in p.items() if k not in drop}


def parse_json(text: str):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("model reply had no JSON")
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(text[start:])
    return obj
