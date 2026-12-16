"""List new, matching Greenhouse / Ashby / Lever jobs as JSON, without any model call or form filling.

For people who let their own AI CLI (Claude Code, Codex...) judge the jobs and fill the forms.

    python -m offerbound_agent.find_jobs --local ./my-private-folder [--max 25] [--source ashby,greenhouse]

Prints {"submit_allowed", "why", "total_jobs_read", "candidates": [...], "more_candidates", "skipped", "board_errors"}.
"""
from __future__ import annotations

import argparse
import json
import datetime as dt
from collections import Counter

from . import filters
from .main import load_config, submit_allowed
from .deps import Deps
from .store import LocalStore

SOURCES = {"greenhouse", "ashby", "lever"}


def posted_iso(p: str) -> str:
    """Greenhouse and Ashby give ISO dates, Lever gives epoch milliseconds: sort them all as ISO strings."""
    p = str(p or "")
    if p.isdigit():
        try:
            return dt.datetime.fromtimestamp(int(p) / 1000, dt.timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            return ""
    return p


def find(store, max_n: int = 15, only: set[str] | None = None, deps: Deps | None = None) -> dict:
    deps = deps or Deps()
    profile, watchlist, seed = load_config(store)
    only = only or set()
    max_n = max(0, max_n)
    rules = {**filters.DEFAULT_RULES, **profile.get("rules", {})}
    allowed, why = submit_allowed(profile, deps.today)
    applied = list(seed) + [{"company": a.get("company"), "role": a.get("title"), "ref": a.get("pk"), "date": a.get("date")}
                            for a in store.applied()]
    jobs, errors = deps.fetch_jobs([b for b in watchlist if not only or b.get("ats") in only])
    jobs = [j for j in jobs if not only or j.source in only]
    skipped, cands = Counter(), []
    for j in jobs:
        if store.get_job(j.key):
            continue                                       # the agent has already looked at this one
        ok, r = filters.rule_filter(j, rules)
        if not ok:
            skipped[r.split(":")[0]] += 1
            continue
        dup, r = filters.is_duplicate(j, applied)
        if not dup:
            dup, r = filters.company_limit_hit(j, applied, profile.get("company_limits", {}))
        if dup:
            skipped["duplicate or company limit"] += 1
            continue
        cands.append({"key": j.key, "source": j.source, "company": j.company, "title": j.title,
                      "location": j.location, "url": j.url, "apply_url": j.apply_url,
                      "posted": posted_iso(j.posted), "description": j.description[:3500]})
    cands.sort(key=lambda c: c["posted"], reverse=True)
    return {"submit_allowed": allowed, "why": why, "total_jobs_read": len(jobs), "candidates": cands[:max_n],
            "more_candidates": max(0, len(cands) - max_n), "skipped": dict(skipped), "board_errors": errors}


def main(argv=None, deps: Deps | None = None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", required=True, help="folder with config/ (profile.json, applied_seed.json, watchlist.yaml)")
    ap.add_argument("--max", type=int, default=15)
    ap.add_argument("--source", default="", help="only these job boards, comma separated: greenhouse,ashby,lever")
    a = ap.parse_args(argv)
    only = {x.strip().lower() for x in a.source.split(",") if x.strip()}
    if only - SOURCES:
        ap.error(f"unknown source: {', '.join(sorted(only - SOURCES))}")
    print(json.dumps(find(LocalStore(a.local), a.max, only, deps or Deps()), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
