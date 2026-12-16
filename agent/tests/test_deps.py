"""Dependency injection: the agent's outside world (network, clock, browser) is passed in, never patched."""
import asyncio
import json

import pytest

from offerbound_agent import main as m
from offerbound_agent import sources
from offerbound_agent.deps import Deps
from offerbound_agent.store import LocalStore


def test_fetch_all_takes_an_injected_transport():
    calls = []

    def fake_get(url):
        calls.append(url)
        return {"jobs": []}
    jobs, errors = sources.fetch_all([{"company": "Acme", "ats": "greenhouse", "board": "acme"}], get=fake_get)
    assert jobs == [] and errors == [] and "acme" in calls[0]            # no real HTTP, no monkeypatching


def test_a_failing_transport_is_reported_not_raised():
    def boom(url):
        raise OSError("offline")
    jobs, errors = sources.fetch_all([{"company": "Acme", "ats": "ashby", "board": "acme"}], get=boom)
    assert jobs == [] and "OSError" in errors[0]


def test_the_clock_is_injectable(tmp_path):
    ok, _ = m.submit_allowed({"auto_submit": "all", "profile_valid_until": "2030-06-01"}, today_fn=lambda: "2030-05-31")
    late, why = m.submit_allowed({"auto_submit": "all", "profile_valid_until": "2030-06-01"}, today_fn=lambda: "2030-06-02")
    assert ok is True and late is False and "2030-06-01" in why


def test_run_uses_the_injected_fetch_and_browser(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config/profile.json").write_text(json.dumps({"auto_submit": "off", "cv_files": {}}))
    (tmp_path / "config/watchlist.yaml").write_text("boards: []\n")
    seen = {}

    class MarkerBrowser:                               # stands in for playwright
        async def __aenter__(self):
            seen["browser_entered"] = True
            raise RuntimeError("marker: the injected browser was used")

        async def __aexit__(self, *a):
            return False

    def fetch(watchlist):
        seen["fetched"] = True
        return [], []
    deps = Deps(fetch_jobs=fetch, today=lambda: "2031-01-02", playwright=MarkerBrowser)
    with pytest.raises(RuntimeError, match="injected browser"):
        asyncio.run(m.run(LocalStore(str(tmp_path)), object(), False, 1, 1, tmp_path / "w", deps))
    assert seen == {"fetched": True, "browser_entered": True}
