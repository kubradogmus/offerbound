import io
import json
import urllib.error

import pytest

from offerbound_agent import providers as P
from offerbound_agent.llm import LLM


class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


def gem_ok(text):
    body = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
    return lambda req, timeout=0: Resp(json.dumps(body).encode())


def test_gemini_key_goes_in_header_not_url():
    seen = {}
    def opener(req, timeout=0):
        seen["url"], seen["hdr"] = req.full_url, dict(req.header_items())
        return gem_ok("{}")(req)
    P.GeminiProvider("SECRET", opener=opener).complete("s", "u")
    assert "SECRET" not in seen["url"]
    assert seen["hdr"]["X-goog-api-key"] == "SECRET"


def test_gemini_quota_stops_not_retries():
    def opener(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 429, "quota", {}, None)
    with pytest.raises(P.QuotaExceeded):
        P.GeminiProvider("k", opener=opener).complete("s", "u")


def test_no_key_means_no_provider():
    with pytest.raises(P.NoProvider):
        P.make_provider(env={})


def test_gemini_chosen_when_key_exists_and_anthropic_never_by_default(monkeypatch):
    import types
    monkeypatch.setattr(P, "AnthropicProvider", lambda key: types.SimpleNamespace(name="anthropic"))
    assert P.make_provider(env={"GEMINI_API_KEY": "k", "ANTHROPIC_API_KEY": "a"}).name == "gemini"
    with pytest.raises(P.NoProvider):                      # an Anthropic key alone is not enough: it bills per token
        P.make_provider(env={"ANTHROPIC_API_KEY": "a"})
    assert P.make_provider(env={"OFFERBOUND_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "a"},
                           ).name == "anthropic"


def test_call_budget_is_enforced():
    llm = LLM(provider=P.GeminiProvider("k", opener=gem_ok('{"apply": false}')), max_calls=2)
    class J:  # minimal job
        company = "Acme"; title = "SRE"; location = "Dublin"; description = "x"
    llm.assess(J, {}, ""); llm.assess(J, {}, "")
    with pytest.raises(P.BudgetExceeded):
        llm.assess(J, {}, "")
    assert llm.calls == 2
