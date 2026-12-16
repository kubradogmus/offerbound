"""Read open jobs from the public job-board APIs that Greenhouse, Lever and Ashby offer.

These endpoints are public and documented for exactly this use (listing a company's
open roles), so no scraping and no login is involved.
"""
from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

UA = "Offerbound/1.0 (+https://github.com/kubradogmus/offerbound)"


@dataclass
class Job:
    source: str          # greenhouse | lever | ashby
    company: str         # display name from the watchlist
    board: str           # board token
    id: str
    title: str
    location: str
    url: str             # page a person would open
    apply_url: str       # page with the application form
    description: str = ""
    remote: bool | None = None
    posted: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.source}#{self.board}#{self.id}"


def _curl(url: str, timeout: int) -> dict:
    import subprocess
    try:
        r = subprocess.run(["curl", "-q", "-sS", "-f", "-g", "-m", str(timeout), "-H", "Accept: application/json", url],
                           capture_output=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise RuntimeError("curl is not installed") from None
    if r.returncode != 0:
        raise RuntimeError(f"curl failed ({r.returncode}): {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def _get(url: str, timeout: int = 30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code != 403:
            raise
        # Some networks and proxies reject Python's urllib but let curl through (seen with Ashby).
        return _curl(url, timeout)
    except urllib.error.URLError:
        # Connection or certificate problems of this Python install (e.g. missing CA bundle): curl uses the system's.
        return _curl(url, timeout)


def strip_html(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def parse_greenhouse(company: str, board: str, data: dict) -> list[Job]:
    out = []
    for j in data.get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        url = j.get("absolute_url", "")
        # absolute_url often points at the company's own careers site; the embed form is always Greenhouse's.
        apply = f"https://job-boards.greenhouse.io/embed/job_app?for={board}&token={j['id']}"
        out.append(Job("greenhouse", company, board, str(j["id"]), j.get("title", ""), loc, url, apply,
                       strip_html(j.get("content", "")), None, j.get("updated_at", "")))
    return out


def parse_lever(company: str, board: str, data: list) -> list[Job]:
    out = []
    for j in data:
        cats = j.get("categories") or {}
        locs = [cats.get("location", "")] + list(cats.get("allLocations") or [])
        loc = " / ".join(dict.fromkeys(x for x in locs if x))
        wp = (j.get("workplaceType") or "").lower()
        desc = j.get("descriptionPlain") or strip_html(j.get("description", ""))
        for lst in j.get("lists") or []:
            desc += "\n" + lst.get("text", "") + "\n" + strip_html(lst.get("content", ""))
        out.append(Job("lever", company, board, j["id"], j.get("text", ""), loc, j.get("hostedUrl", ""),
                       j.get("applyUrl") or (j.get("hostedUrl", "") + "/apply"), desc,
                       True if wp == "remote" else (False if wp in ("onsite", "on-site") else None),
                       str(j.get("createdAt", ""))))
    return out


def parse_ashby(company: str, board: str, data: dict) -> list[Job]:
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location", "")] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
        loc = " / ".join(dict.fromkeys(x for x in locs if x))
        url = j.get("jobUrl", "")
        out.append(Job("ashby", company, board, j["id"], j.get("title", ""), loc, url,
                       j.get("applyUrl") or (url.rstrip("/") + "/application"),
                       j.get("descriptionPlain") or strip_html(j.get("descriptionHtml", "")),
                       j.get("isRemote"), j.get("publishedAt", ""),
                       {"workplace": j.get("workplaceType", "")}))
    return out


ENDPOINTS = {
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{b}/jobs?content=true", parse_greenhouse),
    "lever": ("https://api.lever.co/v0/postings/{b}?mode=json", parse_lever),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{b}?includeCompensation=true", parse_ashby),
}


def fetch_board(entry: dict, get=None) -> list[Job]:
    """entry = {"company": "Acme", "ats": "ashby", "board": "acme"}; get(url) -> parsed JSON (injectable)"""
    url, parse = ENDPOINTS[entry["ats"]]
    data = (get or _get)(url.format(b=entry["board"]))
    return parse(entry.get("company") or entry["board"], entry["board"], data)


def fetch_all(watchlist: list[dict], get=None) -> tuple[list[Job], list[str]]:
    jobs, errors = [], []
    for e in watchlist:
        try:
            jobs += fetch_board(e, get)
        except urllib.error.HTTPError as ex:
            errors.append(f"{e.get('company')} ({e['ats']}/{e['board']}): HTTP {ex.code}")
        except Exception as ex:  # network hiccup on one board must not stop the run
            errors.append(f"{e.get('company')} ({e['ats']}/{e['board']}): {type(ex).__name__}: {ex}")
    return jobs, errors
