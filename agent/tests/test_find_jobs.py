"""Offline tests for the fixes and the JSON job lister. No network, no browser."""
from __future__ import annotations

import json
import subprocess

import pytest

from offerbound_agent import filters, find_jobs, sources
from offerbound_agent.deps import Deps
from offerbound_agent.sources import Job
from offerbound_agent.store import LocalStore


def job(title="Platform Engineer", loc="Dublin, Ireland", desc="AWS, Terraform.", company="Acme", jid="1", source="greenhouse"):
    return Job(source, company, "acme", jid, title, loc, f"https://x/{jid}", f"https://x/{jid}/apply", desc, None, "2026-12-01")


# ---------- regression: duplicate check treated "X (agency)" and "X" as different companies ----------
def test_bracket_only_names_do_not_collide():
    keys = {filters.norm_company(n) for n in ("(Confidential)", "(agency)", "(Remote)")}
    assert "" not in keys and len(keys) == 3
    assert filters.norm_company("Mercury (Fintech)") == filters.norm_company("Mercury")


def test_company_name_ignores_bracketed_tails():
    assert filters.norm_company("Northwind Recruitment (agency)") == filters.norm_company("Northwind")
    assert filters.norm_company("Acme (via Jobgether)") == "acme"


def test_duplicate_found_across_agency_tail():
    applied = [{"company": "Northwind Recruitment (agency)", "role": "Platform Engineer (Dublin)", "date": "2026-12-01"}]
    assert filters.is_duplicate(job("Platform Engineer", company="Northwind"), applied)[0]


# ---------- regression: Greenhouse links that point at the company's own careers site ----------
def test_greenhouse_apply_url_is_the_greenhouse_form():
    data = {"jobs": [{"id": 42, "title": "SRE", "location": {"name": "Dublin"},
                      "absolute_url": "https://careers.example.com/jobs/42", "content": ""}]}
    j = sources.parse_greenhouse("Acme", "acme", data)[0]
    assert j.url == "https://careers.example.com/jobs/42"
    assert j.apply_url == "https://job-boards.greenhouse.io/embed/job_app?for=acme&token=42"


# ---------- urllib blocked by a proxy: fall back to curl ----------
def test_get_falls_back_to_curl_on_403(monkeypatch):
    import urllib.error
    import urllib.request

    def blocked(*a, **k):
        raise urllib.error.HTTPError("u", 403, "Forbidden", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", blocked)
    monkeypatch.setattr(subprocess, "run", lambda cmd, **k: subprocess.CompletedProcess(cmd, 0, stdout='{"jobs": []}', stderr=""))
    assert sources._get("https://example.test/x") == {"jobs": []}


def test_get_falls_back_to_curl_on_connection_errors(monkeypatch):
    import urllib.error
    import urllib.request

    def no_certs(*a, **k):
        raise urllib.error.URLError("certificate verify failed")
    monkeypatch.setattr(urllib.request, "urlopen", no_certs)
    monkeypatch.setattr(subprocess, "run", lambda cmd, **k: subprocess.CompletedProcess(cmd, 0, stdout='{"jobs": []}', stderr=""))
    assert sources._get("https://example.test/x") == {"jobs": []}


def test_get_does_not_hide_other_http_errors(monkeypatch):
    import urllib.error
    import urllib.request

    def gone(*a, **k):
        raise urllib.error.HTTPError("u", 404, "Not Found", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", gone)
    with pytest.raises(urllib.error.HTTPError):
        sources._get("https://example.test/x")


# ---------- find_jobs ----------
@pytest.fixture
def folder(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config/profile.json").write_text(json.dumps({"auto_submit": "all", "profile_valid_until": "2999-01-01"}))
    (tmp_path / "config/applied_seed.json").write_text(json.dumps([{"company": "Acme", "role": "Platform Engineer", "date": "2026-12-01"}]))
    (tmp_path / "config/watchlist.yaml").write_text(
        "boards:\n  - {company: Acme, ats: greenhouse, board: acme}\n  - {company: Beta, ats: ashby, board: beta}\n")
    seen = []

    def fake_fetch(wl):
        seen.extend(wl)
        return [job("Platform Engineer", jid="1"),                                       # duplicate
                job("Site Reliability Engineer", jid="2"),                                # keep
                job("Staff Engineer", company="Beta", jid="3", source="ashby"),           # filtered by level
                job("Technical Support Engineer", "Remote - EMEA", company="Beta", jid="4", source="ashby")], ["Gamma: HTTP 404"]
    return tmp_path, seen, Deps(fetch_jobs=fake_fetch)


def test_find_lists_new_matching_jobs(folder):
    path, _, deps = folder
    out = find_jobs.find(LocalStore(str(path)), deps=deps)
    assert sorted(c["title"] for c in out["candidates"]) == ["Site Reliability Engineer", "Technical Support Engineer"]
    assert out["skipped"]["duplicate or company limit"] == 1 and out["board_errors"] == ["Gamma: HTTP 404"]
    assert out["submit_allowed"] is True and {"key", "apply_url", "description"} <= set(out["candidates"][0])


def test_find_respects_max_and_source(folder):
    path, seen, deps = folder
    out = find_jobs.find(LocalStore(str(path)), max_n=1, deps=deps)
    assert len(out["candidates"]) == 1 and out["more_candidates"] == 1
    seen.clear()
    out = find_jobs.find(LocalStore(str(path)), only={"ashby"}, deps=deps)
    assert [e["ats"] for e in seen] == ["ashby"] and {c["source"] for c in out["candidates"]} == {"ashby"}


def test_find_blocks_submit_after_profile_date(folder):
    path, _, deps = folder
    (path / "config/profile.json").write_text(json.dumps({"auto_submit": "all", "profile_valid_until": "2000-01-01"}))
    out = find_jobs.find(LocalStore(str(path)), deps=deps)
    assert out["submit_allowed"] is False and "2000-01-01" in out["why"]


def test_cli_prints_json_and_rejects_unknown_source(folder, capsys):
    path, _, deps = folder
    find_jobs.main(["--local", str(path), "--source", "ashby"], deps)
    assert json.loads(capsys.readouterr().out)["total_jobs_read"] == 2
    with pytest.raises(SystemExit):
        find_jobs.main(["--local", str(path), "--source", "workday"])


# ---------- review follow-ups ----------
def test_posted_dates_sort_across_boards():
    lever_ms = "1790000000000"                       # September 2026
    assert find_jobs.posted_iso(lever_ms).startswith("2026-09")
    assert find_jobs.posted_iso("2026-12-01T00:00:00Z") == "2026-12-01T00:00:00Z"
    assert find_jobs.posted_iso(None) == "" and find_jobs.posted_iso("99999999999999999999") == ""
    assert sorted([find_jobs.posted_iso(lever_ms), "2026-12-01", "2026-01-01"], reverse=True)[0] == "2026-12-01"


def test_find_skips_jobs_the_agent_already_saw(folder):
    path, _, deps = folder
    store = LocalStore(str(path))
    store.put_job("greenhouse#acme#2", {"status": "filtered"})
    out = find_jobs.find(store, deps=deps)
    assert [c["title"] for c in out["candidates"]] == ["Technical Support Engineer"]


def test_find_handles_negative_max_and_boards_without_ats(folder):
    path, seen, deps = folder
    (path / "config/watchlist.yaml").write_text("boards:\n  - {company: X, board: x}\n  - {company: Beta, ats: ashby, board: beta}\n")
    out = find_jobs.find(LocalStore(str(path)), max_n=-3, only={"ashby"}, deps=deps)
    assert out["candidates"] == [] and [b["company"] for b in seen] == ["Beta"]


def test_curl_is_hardened(monkeypatch):
    calls = []

    def fake(cmd, **k):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="{}", stderr="")
    monkeypatch.setattr(subprocess, "run", fake)
    sources._curl("https://example.test/[x]", 5)
    assert calls[0][:2] == ["curl", "-q"] and "-g" in calls[0] and calls[0][-1] == "https://example.test/[x]"


def test_missing_curl_gives_a_clear_error(monkeypatch):
    def boom(*a, **k):
        raise FileNotFoundError("curl")
    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(RuntimeError, match="curl is not installed"):
        sources._curl("https://example.test/x", 5)
