"""One daily run: read boards, filter, check duplicates, ask the model, apply, report.

    python -m offerbound_agent.main                 # in AWS (env vars below)
    python -m offerbound_agent.main --local ./my    # everything from a folder, no AWS
    python -m offerbound_agent.main --local ./my --no-submit --limit 3

Env in AWS: AGENT_BUCKET, AGENT_TABLE, ANTHROPIC_SECRET_ID, AWS_REGION, MAX_APPLY, MAX_ASSESS.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile
import traceback
from pathlib import Path

import yaml

from . import filters, report
from .apply import run_application
from .deps import Deps
from .store import AwsStore, LocalStore, today


def load_config(store) -> tuple[dict, list[dict], list[dict]]:
    profile = json.loads(store.read_text("config/profile.json") or "{}")
    if not profile:
        raise SystemExit("config/profile.json is missing: see agent/README.md")
    wl_text = store.read_text("config/watchlist.yaml") or (Path(__file__).parent / "watchlist.default.yaml").read_text()
    watchlist = yaml.safe_load(wl_text)["boards"]
    seed = json.loads(store.read_text("config/applied_seed.json") or "[]")
    return profile, watchlist, seed


def cv_text(path: str) -> str:
    try:
        from pypdf import PdfReader
        return "\n".join(p.extract_text() or "" for p in PdfReader(path).pages)
    except Exception:
        return ""


def anthropic_key() -> str | None:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return os.environ["ANTHROPIC_API_KEY"]
    sid = os.environ.get("ANTHROPIC_SECRET_ID")
    if not sid:
        return None
    import boto3
    return boto3.client("secretsmanager").get_secret_value(SecretId=sid)["SecretString"].strip()


from .providers import BudgetExceeded, QuotaExceeded  # noqa: E402


def submit_allowed(profile: dict, today_fn=today) -> tuple[bool, str]:
    if str(profile.get("auto_submit", "off")).lower() not in ("all", "true", "yes"):
        return False, "auto_submit is off"
    until = profile.get("profile_valid_until")
    if until and today_fn() > until:
        # e.g. the profile says "currently employed" only until a known date; past it, stop and ask.
        return False, f"profile facts were confirmed only until {until}: update config/profile.json"
    return True, ""


async def run(store, llm, submit: bool, max_apply: int, max_assess: int, workdir: Path, deps: Deps | None = None) -> dict:
    deps = deps or Deps()
    today = deps.today
    profile, watchlist, seed = load_config(store)
    rules = {**filters.DEFAULT_RULES, **profile.get("rules", {})}
    allowed, why_not = submit_allowed(profile, today)
    submit = submit and allowed
    applied = list(seed) + [{"company": a.get("company"), "role": a.get("title"), "ref": a.get("pk"), "date": a.get("date")}
                            for a in store.applied()]
    jobs, errors = deps.fetch_jobs(watchlist)
    results, checked, fit = [], 0, 0

    cv_files = profile.get("cv_files", {})                 # {"devops": "cv/DevOps.pdf", ...}
    cv_local = {k: store.local_file(v, workdir) for k, v in cv_files.items()}
    cv_texts = {k: cv_text(p) for k, p in cv_local.items()}
    default_cv = next(iter(cv_files), None)

    def record(job, status, reason="", cv="", shots=()):
        item = {"company": job.company, "title": job.title, "url": job.url, "status": status,
                "reason": reason, "cv": cv, "date": today(), "source": job.source}
        store.put_job(job.key, item)
        for s in shots:
            store.put_file(f"runs/{today()}/shots/{Path(s).name}", s)
        results.append(item)
        if status in ("submitted", "unconfirmed"):
            applied.append({"company": job.company, "role": job.title, "ref": job.key, "date": today()})

    candidates = []
    for job in jobs:
        if store.get_job(job.key):
            continue                                       # looked at before
        ok, why = filters.rule_filter(job, rules)
        if not ok:
            store.put_job(job.key, {"company": job.company, "title": job.title, "status": "filtered", "reason": why, "date": today()})
            continue
        candidates.append(job)

    async with deps.playwright() as pw:
        browser = await pw.chromium.launch(args=["--no-sandbox"])
        ctx = await browser.new_context(viewport={"width": 1280, "height": 1600}, locale="en-IE", timezone_id="Europe/Dublin")
        done = 0
        for job in candidates:
            if checked >= max_assess or done >= max_apply:
                break
            dup, why = filters.is_duplicate(job, applied)
            if not dup:
                dup, why = filters.company_limit_hit(job, applied, profile.get("company_limits", {}))
            if dup:
                record(job, "skipped", why)
                continue
            checked += 1
            try:
                a = llm.assess(job, profile, cv_texts.get(default_cv, ""))
            except (QuotaExceeded, BudgetExceeded) as ex:
                record(job, "error", f"model stopped: {ex}")
                break                                      # limit reached: stop, never move to a paid path
            except Exception as ex:
                record(job, "error", f"model: {ex}")
                continue
            if not a.get("apply"):
                record(job, "skipped", "not a fit: " + str(a.get("reason", ""))[:200])
                continue
            fit += 1
            cv = a.get("cv") if a.get("cv") in cv_local else default_cv
            page = await ctx.new_page()
            try:
                res = await run_application(
                    page, job, cv_local[cv],
                    lambda fields: llm.answer(job, fields, profile, cv_texts.get(cv, "")),
                    submit, workdir / "shots")
                reason = res.reason if res.status != "ready" or submit else (why_not or res.reason)
                record(job, res.status, reason, cv, res.screenshots)
                done += res.status in ("submitted", "unconfirmed", "ready")
            except Exception as ex:
                record(job, "pending", f"browser error: {type(ex).__name__}: {str(ex)[:150]}", cv)
                traceback.print_exc()
            finally:
                await page.close()
        await browser.close()

    stamp = dt.datetime.now().strftime("%Y-%m-%d/%H%M")
    out = {"date": today(), "checked": checked, "fit": fit, "results": results, "errors": errors,
           "boards": len(watchlist), "postings": len(jobs), "model_calls": llm.calls, "submit": submit}
    store.put_text(f"runs/{stamp}/run.json", json.dumps(out, indent=1, ensure_ascii=False))
    subject, text, html_body = report.build(out, profile.get("language", "en"))
    store.put_text(f"runs/{stamp}/report.txt", subject + "\n\n" + text)
    to = profile.get("report_email")
    if to and isinstance(store, AwsStore):
        try:
            report.send_email(to, subject, text, html_body, os.environ.get("AWS_REGION", "eu-west-1"))
        except Exception as ex:
            print("report email failed:", ex, file=sys.stderr)
    print(subject)
    print(text)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", help="folder with config/, cv/ (no AWS)")
    ap.add_argument("--no-submit", action="store_true", help="fill forms but never click submit")
    ap.add_argument("--limit", type=int, default=int(os.environ.get("MAX_APPLY", "15")))
    ap.add_argument("--assess", type=int, default=int(os.environ.get("MAX_ASSESS", "40")))
    args = ap.parse_args(argv)
    store = LocalStore(args.local) if args.local else AwsStore(os.environ["AGENT_BUCKET"], os.environ["AGENT_TABLE"],
                                                               os.environ.get("AWS_REGION", "eu-west-1"))
    from .llm import LLM
    llm = LLM(anthropic_key())   # provider comes from OFFERBOUND_PROVIDER / GEMINI_API_KEY
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(store, llm, not args.no_submit, args.limit, args.assess, Path(tmp), Deps()))   # the one wiring point


if __name__ == "__main__":
    main()
