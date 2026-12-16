"""Cheap rule-based filters that run before any model call, plus the duplicate check."""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from .sources import Job

DEFAULT_RULES = {
    # A title must match one of these (case-insensitive regex).
    "include_titles": [
        r"\bdevops\b", r"\bsre\b", r"site reliability", r"\bplatform\b", r"\bcloud\b",
        r"infrastructure", r"production engineer", r"systems engineer", r"support engineer",
        r"technical support", r"technical account manager", r"\btam\b", r"customer reliability",
        r"solutions? engineer", r"operations engineer", r"database (reliability|engineer|administrator)",
    ],
    "exclude_titles": [
        r"\bstaff\b", r"principal", r"\blead\b", r"\bhead\b", r"director", r"(?<!account )manager",
        r"\bvp\b", r"intern\b", r"graduate", r"\bjunior\b", r"architect", r"\bsales\b",
        r"azure", r"\bgcp\b", r"windows", r"help ?desk", r"desktop support", r"\bsoc\b", r"security analyst",
        r"\bl1\b", r"tier 1", r"frontend", r"front-end", r"\bios\b", r"android", r"data scientist",
    ],
    # Location text that is fine. "remote" alone is checked against the region rules below.
    "ok_locations": [r"dublin", r"ireland", r"\bemea\b", r"europe", r"\beu\b", r"\buk ?& ?i\b", r"\buki\b",
                     r"anywhere", r"worldwide", r"global"],
    "bad_remote_regions": [r"\bus\b", r"usa", r"united states", r"canada", r"americas", r"latam", r"apac",
                           r"india", r"australia", r"singapore", r"japan", r"brazil", r"mexico"],
    "max_years": 5,              # skip when the posting asks for 6+ years
    "languages_needed": ["german", "french", "dutch", "spanish", "italian", "polish", "portuguese",
                         "swedish", "danish", "norwegian", "finnish", "japanese", "mandarin", "hebrew"],
    "never_companies": ["tines"],
}


def _any(patterns, text) -> bool:
    return any(re.search(p, text, re.I) for p in patterns)


def location_ok(job: Job, rules: dict) -> tuple[bool, str]:
    loc = (job.location or "").lower()
    if _any(rules["ok_locations"], loc):
        return True, ""
    remote = job.remote or "remote" in loc
    if remote:
        if _any(rules["bad_remote_regions"], loc):
            return False, f"remote but limited to: {job.location}"
        # "Remote" with no region: look at the description for a region limit
        desc = job.description.lower()[:4000]
        if re.search(r"(must|need to) (be )?(based|located|reside) in (the )?(us|united states|canada)", desc):
            return False, "remote, but the posting says US/Canada only"
        return True, ""
    return False, f"location: {job.location or 'not stated'}"


YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|to|–)?\s*(?:\d{1,2}\s*)?\+?\s*(?:years|yrs)", re.I)


def years_asked(desc: str) -> int | None:
    """Smallest 'N years' figure that is talking about experience; None if none found."""
    found = []
    for m in YEARS.finditer(desc):
        window = desc[max(0, m.start() - 80): m.end() + 80].lower()
        if "experience" in window or "background" in window or "track record" in window:
            n = int(m.group(1))
            if 1 <= n <= 20:
                found.append(n)
    return min(found) if found else None


def rule_filter(job: Job, rules: dict) -> tuple[bool, str]:
    t = job.title.lower()
    if norm_company(job.company) in {norm_company(c) for c in rules["never_companies"]}:
        return False, "company on the never-apply list"
    if not _any(rules["include_titles"], t):
        return False, "title not a target role"
    if _any(rules["exclude_titles"], t):
        return False, "title level/stack excluded"
    ok, why = location_ok(job, rules)
    if not ok:
        return False, why
    d = job.description.lower()
    y = years_asked(d)
    if y is not None and y > rules["max_years"]:
        return False, f"asks for {y}+ years"
    for lang in rules["languages_needed"]:
        if re.search(rf"(fluent|native|business[- ]level|proficien\w*|professional)\W+(\w+\W+){{0,4}}{lang}", d) \
                or re.search(rf"{lang}\W+(\w+\W+){{0,3}}(is )?(required|essential|mandatory)", d):
            return False, f"needs {lang.title()}"
    if d.count("azure") >= 3 and "aws" not in d:
        return False, "Azure-only stack"
    if d.count("gcp") + d.count("google cloud") >= 3 and "aws" not in d:
        return False, "GCP-only stack"
    return True, ""


# ---------- duplicate check ----------
COMPANY_NOISE = re.compile(r"\b(ltd|limited|inc|llc|plc|gmbh|sa|bv|corp|corporation|co|group|holdings|"
                           r"human capital|recruitment|technologies|technology|labs|hq)\b", re.I)


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def norm_company(c: str) -> str:
    raw = _ascii(c).lower()
    stripped = re.sub(r"\s*\([^)]*\)\s*$", " ", raw)      # trailing "(agency)", "(via X)"
    c = COMPANY_NOISE.sub(" ", stripped if re.search(r"[a-z0-9]", stripped) else raw)
    return re.sub(r"[^a-z0-9]+", "", c)


def norm_title(t: str) -> str:
    t = _ascii(t).lower()
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", t)            # drop "(AWS, EKS)" style tails
    t = re.sub(r"\b(remote|hybrid|dublin|ireland|emea|europe|uk|eu|4 day week|m/f/d|f/m/d)\b", " ", t)
    t = t.replace("sre", "site reliability engineer").replace("snr", "senior").replace("sr ", "senior ")
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", t).split())


def is_duplicate(job: Job, applied: list[dict], threshold: float = 0.85) -> tuple[bool, str]:
    """applied: [{"company": .., "role": .., "ref": optional}]"""
    c, t = norm_company(job.company), norm_title(job.title)
    for a in applied:
        if a.get("ref") and a["ref"] in (job.key, job.url, job.id):
            return True, f"same job already applied ({a.get('date', '')})"
        if norm_company(a.get("company", "")) != c:
            continue
        at = norm_title(a.get("role", ""))
        if at == t or SequenceMatcher(None, at, t).ratio() >= threshold:
            return True, f"already applied: {a.get('company')} – {a.get('role')} ({a.get('date', '')})"
    return False, ""


def company_limit_hit(job: Job, applied: list[dict], limits: dict) -> tuple[bool, str]:
    """limits: {"acme": {"max": 3, "days": 60}} counted from the applied list's ISO dates."""
    import datetime as dt
    lim = limits.get(norm_company(job.company))
    if not lim:
        return False, ""
    since = dt.date.today() - dt.timedelta(days=lim["days"])
    n = sum(1 for a in applied if norm_company(a.get("company", "")) == norm_company(job.company)
            and (a.get("date") or "9999") >= since.isoformat())
    if n >= lim["max"]:
        return True, f"company limit: {n}/{lim['max']} in {lim['days']} days"
    return False, ""
