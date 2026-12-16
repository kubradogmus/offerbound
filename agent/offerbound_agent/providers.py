"""Model providers. Each user brings their own key; nothing here ever switches to a paid plan on its own.

    GEMINI_API_KEY   -> Gemini through the Google AI Studio API. Use a key from a project WITHOUT billing
                        and Google simply refuses requests once the free limit is used up (we stop, no charge).
    ANTHROPIC_API_KEY -> Claude API. This bills per token, so it is only used when you say so:
                        OFFERBOUND_PROVIDER=anthropic.

Choose with OFFERBOUND_PROVIDER=gemini|anthropic. If it is not set, Gemini is used when GEMINI_API_KEY exists.
OFFERBOUND_MAX_CALLS (default 30) caps the model calls of one run.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


class QuotaExceeded(RuntimeError):
    """The provider refused because the (free) limit is used up. The run stops; it never retries on a paid path."""


class NoProvider(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


class GeminiProvider:
    name = "gemini"
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, key: str, model: str | None = None, opener=None):
        self.key = key
        self.model = model or os.environ.get("OFFERBOUND_GEMINI_MODEL", "gemini-2.5-flash")
        self._open = opener or urllib.request.urlopen

    def complete(self, system: str, user: str, max_tokens: int = 2000) -> str:
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2}}
        req = urllib.request.Request(self.URL.format(model=self.model), data=json.dumps(body).encode(),
                                     headers={"content-type": "application/json", "x-goog-api-key": self.key})
        try:
            with self._open(req, timeout=90) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 403):
                raise QuotaExceeded(f"Gemini refused (HTTP {e.code}): free limit reached or key not allowed") from None
            raise RuntimeError(f"Gemini HTTP {e.code}") from None
        parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts")) or []
        return "".join(p.get("text", "") for p in parts)


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, key: str | None = None, model: str | None = None, client=None):
        self.model = model or os.environ.get("OFFERBOUND_MODEL", "claude-sonnet-5-5")
        if client is None:
            import anthropic
            client = anthropic.Anthropic(api_key=key)
        self.client = client

    def complete(self, system: str, user: str, max_tokens: int = 2000) -> str:
        msg = self.client.messages.create(model=self.model, max_tokens=max_tokens, system=system,
                                          messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def make_provider(env=None, anthropic_key=None):
    env = os.environ if env is None else env
    want = (env.get("OFFERBOUND_PROVIDER") or "").lower()
    if want not in ("", "gemini", "anthropic"):
        raise NoProvider(f"OFFERBOUND_PROVIDER must be gemini or anthropic, not {want!r}")
    gem = env.get("GEMINI_API_KEY")
    if want == "gemini" or (not want and gem):
        if not gem:
            raise NoProvider("OFFERBOUND_PROVIDER=gemini but GEMINI_API_KEY is not set")
        return GeminiProvider(gem)
    key = anthropic_key or env.get("ANTHROPIC_API_KEY")
    if want == "anthropic":
        if not key:
            raise NoProvider("OFFERBOUND_PROVIDER=anthropic but no Anthropic key was found")
        return AnthropicProvider(key)
    raise NoProvider("No model key. Set GEMINI_API_KEY (free tier works) or OFFERBOUND_PROVIDER=anthropic with a key.")
