"""A/B test for applications: does a short tailored cover letter get more replies?

Variant A: no cover letter unless the form requires one (the default).
Variant B: when the form has an OPTIONAL cover letter field, add 4-6 plain sentences
           specific to the posting, written only from profile.json facts.

Assignment is a stable 50/50 split on the job key, so re-running never flips a job.
Outcomes come from the tracker's CSV download ("Download for Excel (.csv)").

  python -m offerbound_agent.ab assign greenhouse#acme#123                 -> A or B
  python -m offerbound_agent.ab report tracker.csv --applied applied.json  -> reply rates per variant

applied.json is a list like [{"company": "...", "role": "...", "date": "YYYY-MM-DD",
"experiment": "cover-letter-v1", "variant": "A"}]; entries without an experiment are ignored.
The CSV is the tracker's "Save CSV" (company, role, stage, reached) or its Excel sheet saved as CSV (Group, Company, Role).
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys

from .filters import norm_company, norm_title

EXPERIMENT = "cover-letter-v1"   # change the name to start a fresh experiment with a new split
VARIANTS = ("A", "B")


def assign(job_key: str, experiment: str = EXPERIMENT) -> str:
    h = hashlib.sha256(f"{experiment}:{job_key}".encode()).digest()
    return VARIANTS[h[0] % 2]


# ---------- outcomes ----------
_INTERVIEWED = ("screen", "interview", "final", "offer")


def _lower(row: dict) -> dict:
    return {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}


def outcome_of(row: dict) -> str:
    """Map one tracker row to interview / rejected / withdrawn / none.

    Works with both exports of the tracker: "Save CSV" (columns stage, reached) and the Excel sheet saved
    as CSV (columns Group, Stage, Furthest stage). Offers count as interviews.
    """
    r = _lower(row)
    group = r.get("group", "").lower()
    stage = r.get("stage", "").lower()
    reached = (r.get("reached") or r.get("furthest stage") or "").lower()
    if group:
        return {"in progress": "interview", "offer": "interview", "rejected after interview": "interview",
                "rejected without interview": "rejected", "closed or withdrawn": "withdrawn"}.get(group, "none")
    if stage == "offer":
        return "interview"
    if stage == "withdrawn":
        return "withdrawn"
    if stage == "rejected":
        return "interview" if reached in _INTERVIEWED else "rejected"
    if stage in ("screen", "interview", "final"):
        return "interview"
    return "none"


def join(applied: list[dict], rows: list[dict], experiment: str = EXPERIMENT) -> list[dict]:
    """Applications in the experiment with their outcome (company + near-same role). Each tracker row is used once."""
    from difflib import SequenceMatcher
    low = [_lower(r) for r in rows]
    used: set[int] = set()
    out = []
    for a in applied:
        if a.get("experiment") != experiment or a.get("variant") not in VARIANTS:
            continue
        c, t = norm_company(a.get("company", "")), norm_title(a.get("role", ""))
        best, score = None, 0.0
        for n, r in enumerate(low):
            if n in used or norm_company(r.get("company", "")) != c:
                continue
            s = SequenceMatcher(None, norm_title(r.get("role", "")), t).ratio()
            if s > score:
                best, score = n, s
        if best is not None and score >= 0.6:
            used.add(best)
            res = outcome_of(rows[best])
        else:
            res = "none"
        out.append({**a, "outcome": res})
    return out


# ---------- statistics ----------
def fisher_two_sided(a: int, b: int, c: int, d: int) -> float:
    """Exact p-value for the 2x2 table [[a, b], [c, d]] (no scipy needed)."""
    n1, n2, k, n = a + b, c + d, a + c, a + b + c + d

    def p(x: int) -> float:
        return math.comb(n1, x) * math.comb(n2, k - x) / math.comb(n, k)
    lo, hi = max(0, k - n2), min(k, n1)
    obs = p(a)
    return min(1.0, sum(p(x) for x in range(lo, hi + 1) if p(x) <= obs * (1 + 1e-9)))


def summarize(joined: list[dict], metric: str = "replied") -> dict:
    """metric 'replied' = any answer (interview or rejection); 'interview' = reached an interview."""
    hit = (lambda o: o in ("interview", "rejected")) if metric == "replied" else (lambda o: o == "interview")
    res = {}
    for v in VARIANTS:
        rows = [j for j in joined if j["variant"] == v and j["outcome"] != "withdrawn"]   # withdrawn = no signal
        k = sum(hit(j["outcome"]) for j in rows)
        res[v] = {"n": len(rows), "hits": k, "rate": round(k / len(rows), 3) if rows else None}
    a, b = res["A"], res["B"]
    res["p_value"] = round(fisher_two_sided(a["hits"], a["n"] - a["hits"], b["hits"], b["n"] - b["hits"]), 4) \
        if a["n"] and b["n"] else None
    res["enough_data"] = a["n"] >= 30 and b["n"] >= 30
    res["verdict"] = ("not enough data yet (need 30+ per variant)" if not res["enough_data"] else
                      "difference is significant" if res["p_value"] is not None and res["p_value"] < 0.05 else
                      "no clear difference")
    return res


def main(argv: list[str]) -> None:
    if len(argv) >= 2 and argv[0] == "assign":
        print(assign(argv[1]))
        return
    if len(argv) >= 4 and argv[0] == "report" and argv[2] == "--applied":
        with open(argv[3], encoding="utf-8") as f:
            applied = json.load(f)
        with open(argv[1], encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        joined = join(applied, rows)
        print(json.dumps({"experiment": EXPERIMENT, "replied": summarize(joined, "replied"),
                          "interview": summarize(joined, "interview")}, indent=1))
        return
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
