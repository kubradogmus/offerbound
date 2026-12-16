"""Live tests against the real job boards. They never submit anything: application POSTs are blocked and
the CV is a dummy PDF made on the fly. The tests never click submit; the POST guard is only a second safety net.

    RUN_INTEGRATION=1 CHROMIUM_PATH=/path/to/chromium python -m pytest tests/test_integration.py -v
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from offerbound_agent import sources

pytestmark = pytest.mark.skipif(os.environ.get("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1")

HOSTS = {"greenhouse": "job-boards.greenhouse.io", "ashby": "jobs.ashbyhq.com", "lever": "jobs.lever.co"}


@pytest.mark.parametrize("entry", [
    {"company": "Cloudflare", "ats": "greenhouse", "board": "cloudflare"},
    {"company": "Ashby", "ats": "ashby", "board": "ashby"},
    {"company": "Palantir", "ats": "lever", "board": "palantir"},
])
def test_fetch_real_board(entry):
    jobs = sources.fetch_board(entry)
    assert jobs and jobs[0].id and jobs[0].title
    assert all(j.apply_url.startswith("https://" + HOSTS[entry["ats"]]) for j in jobs)


def _dummy_cv(tmp: Path) -> Path:
    from pypdf import PdfWriter
    w = PdfWriter()
    w.add_blank_page(width=300, height=300)
    p = tmp / "Dummy_CV.pdf"
    with open(p, "wb") as f:
        w.write(f)
    return p


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        kw = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROMIUM_PATH"):
            kw["executable_path"] = os.environ["CHROMIUM_PATH"]
        b = p.chromium.launch(**kw)
        yield b
        b.close()


@pytest.mark.parametrize("entry", [
    {"company": "Cloudflare", "ats": "greenhouse", "board": "cloudflare"},
    {"company": "Ashby", "ats": "ashby", "board": "ashby"},
])
def test_form_accepts_a_cv_upload_without_submitting(browser, tmp_path, entry):
    j = sources.fetch_board(entry)[0]
    ctx = browser.new_context()
    page = ctx.new_page()
    blocked = []

    def guard(route):
        r = route.request
        if r.method == "POST" and any(s in r.url for s in ("/applications", "submitApplication", "/apply")):
            blocked.append(r.url)
            return route.abort()
        return route.continue_()
    page.route("**/*", guard)
    page.goto(j.apply_url, wait_until="networkidle")
    page.wait_for_selector("input[type=file]", state="attached", timeout=20000)
    page.locator("input[type=file]").first.set_input_files(str(_dummy_cv(tmp_path)))
    page.wait_for_timeout(6000)
    assert "Dummy_CV" in page.inner_text("body")
    assert blocked == []
    ctx.close()
