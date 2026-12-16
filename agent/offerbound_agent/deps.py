"""The outside world the agent touches, in one place, so a run can be wired (or faked) from the outside.

Production uses the defaults. Tests pass fakes instead of patching modules:

    Deps(fetch_jobs=lambda watchlist: (my_jobs, []), today=lambda: "2030-01-01")

Everything else (store, model) is passed to run() directly: see main.run / llm.LLM(provider=...).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .sources import fetch_all
from .store import today as _today


def _playwright():
    from playwright.async_api import async_playwright
    return async_playwright()


@dataclass
class Deps:
    fetch_jobs: Callable[[list], tuple[list, list]] = fetch_all   # watchlist -> (jobs, errors)
    today: Callable[[], str] = _today                              # ISO date, so "today" can be faked
    playwright: Callable[[], Any] = _playwright                    # returns an async context manager
