import asyncio
import json
import os
from pathlib import Path

import pytest

from offerbound_agent import filters, sources
from offerbound_agent.apply import run_application
from offerbound_agent.sources import Job

FX = Path(__file__).parent / "fixtures"
CHROMIUM = os.environ.get("CHROMIUM_PATH")


def job(title="Platform Engineer", loc="Dublin, Ireland", desc="AWS, Terraform. 3+ years of experience.",
        company="Acme", remote=None, url=None):
    u = url or (FX / "form.html").as_uri()
    return Job("greenhouse", company, "acme", f"{company}-{title}", title, loc, u, u, desc, remote)


# ---------- sources ----------
def test_parse_boards():
    gh = sources.parse_greenhouse("Acme", "acme", json.loads((FX / "greenhouse.json").read_text()))
    assert gh[0].title == "Platform Engineer" and gh[0].location == "Dublin, Ireland"
    assert "3+ years" in gh[0].description and "<p>" not in gh[0].description
    lv = sources.parse_lever("Acme", "acme", json.loads((FX / "lever.json").read_text()))
    assert lv[0].remote is True and lv[0].apply_url.endswith("/apply") and "2+ years support" in lv[0].description
    ab = sources.parse_ashby("Acme", "acme", json.loads((FX / "ashby.json").read_text()))
    assert len(ab) == 1 and "Dublin" in ab[0].location and ab[0].apply_url.endswith("/application")


# ---------- rule filter ----------
R = filters.DEFAULT_RULES


@pytest.mark.parametrize("title,ok", [
    ("Platform Engineer", True), ("Site Reliability Engineer", True), ("Technical Account Manager", True),
    ("Senior DevOps Engineer", True), ("Staff Platform Engineer", False), ("Engineering Manager, SRE", False),
    ("Azure Cloud Engineer", False), ("Account Executive", False), ("IT Helpdesk Support Engineer", False),
])
def test_titles(title, ok):
    assert filters.rule_filter(job(title=title), R)[0] is ok


@pytest.mark.parametrize("loc,remote,ok", [
    ("Dublin, Ireland", None, True), ("Remote - EMEA", True, True), ("Remote - US", True, False),
    ("London", None, False), ("Remote", True, True), ("San Francisco, CA", None, False),
])
def test_locations(loc, remote, ok):
    assert filters.rule_filter(job(loc=loc, remote=remote), R)[0] is ok


def test_years_and_language():
    assert not filters.rule_filter(job(desc="You have 7+ years of experience in infrastructure."), R)[0]
    assert filters.rule_filter(job(desc="3-5 years of experience with AWS."), R)[0]
    assert not filters.rule_filter(job(desc="Fluent German is required. AWS."), R)[0]
    assert not filters.rule_filter(job(desc="Azure Azure Azure everywhere"), R)[0]
    assert not filters.rule_filter(job(company="Initech Security"), {**R, "never_companies": ["initech security"]})[0]


def test_duplicates():
    applied = [{"company": "Northwind GmbH", "role": "Platform Engineer (AWS, EKS)", "date": "2026-01-03"}]
    assert filters.is_duplicate(job(company="Northwind", title="Platform Engineer"), applied)[0]
    assert not filters.is_duplicate(job(company="Northwind", title="Technical Support Engineer"), applied)[0]
    assert not filters.is_duplicate(job(company="Acme", title="Platform Engineer"), applied)[0]
    assert filters.is_duplicate(job(company="Acme", title="SRE"), [{"company": "Acme Ltd", "role": "Site Reliability Engineer"}])[0]


def test_company_limit():
    import datetime as dt
    d = dt.date.today().isoformat()
    applied = [{"company": "Acme", "role": f"r{i}", "date": d} for i in range(3)]
    assert filters.company_limit_hit(job(company="Acme"), applied, {"acme": {"max": 3, "days": 60}})[0]


# ---------- browser ----------
GOOD = {"First Name": "Alex", "Last Name": "Example", "Email": "k@example.com", "Phone": "+353 1",
        "authorised": "Yes", "sponsorship": "No", "Why": "Because.", "privacy": True}


def fake_answers(fields, drop=()):
    out = {}
    for f in fields:
        for k, v in GOOD.items():
            if k.lower() in f["label"].lower() and k not in drop:
                out[f["id"]] = v
    return out


async def _run(j, auto_submit, drop=(), tmp=None):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=CHROMIUM) if CHROMIUM else await pw.chromium.launch()
        page = await b.new_page()
        cv = tmp / "cv.pdf"
        cv.write_bytes(b"%PDF-1.4\n%%EOF\n")
        r = await run_application(page, j, str(cv), lambda f: fake_answers(f, drop), auto_submit, tmp / "shots")
        await b.close()
        return r


def test_form_dry_run(tmp_path):
    r = asyncio.run(_run(job(), False, tmp=tmp_path))
    assert r.status == "ready", r.reason
    assert r.screenshots


def test_form_submit(tmp_path):
    r = asyncio.run(_run(job(), True, tmp=tmp_path))
    assert r.status == "submitted", r.reason


def test_form_stops_on_unknown_required(tmp_path):
    r = asyncio.run(_run(job(), True, drop=("sponsorship",), tmp=tmp_path))
    assert r.status == "pending" and "sponsorship" in r.reason.lower()


def test_login_wall(tmp_path):
    r = asyncio.run(_run(job(url=(FX / "login.html").as_uri()), True, tmp=tmp_path))
    assert r.status == "pending" and "login" in r.reason


# ---------- whole run, no AWS ----------
class FakeLLM:
    calls = 0

    def assess(self, job, profile, cv):
        self.calls += 1
        return {"apply": "Platform" in job.title, "reason": "fits", "cv": "devops"}

    def answer(self, job, fields, profile, cv):
        self.calls += 1
        return fake_answers(fields)


def test_full_run_local(tmp_path):
    from offerbound_agent import main as m
    from offerbound_agent.store import LocalStore
    (tmp_path / "config").mkdir()
    (tmp_path / "cv").mkdir()
    (tmp_path / "cv" / "DevOps.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    (tmp_path / "config" / "profile.json").write_text(json.dumps({
        "language": "tr", "auto_submit": "all", "cv_files": {"devops": "cv/DevOps.pdf"},
        "rules": {"never_companies": ["Initech"]}}))
    (tmp_path / "config" / "watchlist.yaml").write_text("boards: []\n")
    (tmp_path / "config" / "applied_seed.json").write_text(json.dumps([{"company": "Old Co", "role": "Platform Engineer"}]))
    jobs = [job(company="New Co"), job(company="Old Co"), job(title="Support Engineer", company="Other"),
            job(title="Staff Platform Engineer", company="Big")]
    from offerbound_agent.deps import Deps
    deps = Deps(fetch_jobs=lambda wl: (jobs, ["Gone Co (greenhouse/gone): HTTP 404"]))   # injected, nothing patched
    if CHROMIUM:
        import playwright.async_api as pa

        class Wrap:
            def __init__(self):
                self.cm = pa.async_playwright()

            async def __aenter__(self):
                pw = await self.cm.__aenter__()
                launch = pw.chromium.launch
                pw.chromium.launch = lambda **kw: launch(executable_path=CHROMIUM, **kw)
                return pw

            async def __aexit__(self, *a):
                return await self.cm.__aexit__(*a)
        deps.playwright = Wrap
    store = LocalStore(str(tmp_path))
    out = asyncio.run(m.run(store, FakeLLM(), True, 10, 10, tmp_path / "work", deps))
    st = {r["company"]: r["status"] for r in out["results"]}
    assert st == {"New Co": "submitted", "Old Co": "skipped", "Other": "skipped"}, out["results"]
    report = next((tmp_path / "runs").rglob("report.txt")).read_text()
    assert "New Co" in report and "HTTP 404" in report
    # second run: nothing new, and New Co is never sent twice
    out2 = asyncio.run(m.run(LocalStore(str(tmp_path)), FakeLLM(), True, 10, 10, tmp_path / "work", deps))
    assert out2["results"] == []


def test_profile_expiry_blocks_submit():
    from offerbound_agent.main import submit_allowed
    assert submit_allowed({"auto_submit": "all"})[0]
    assert not submit_allowed({"auto_submit": "off"})[0]
    assert not submit_allowed({"auto_submit": "all", "profile_valid_until": "2000-01-01"})[0]
