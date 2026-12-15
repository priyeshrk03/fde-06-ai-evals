"""Minimal LLM adapters (Anthropic, Gemini, OpenAI) over HTTP. 'mock' means no LLM.

For the system under test, a missing key is an error: silently swapping the model would make the
evaluation meaningless. For the optional judge, callers fall back to deterministic grading.
"""

from __future__ import annotations

import os

import httpx


class ProviderError(RuntimeError):
    pass


class _Provider:
    name = ""
    env_key = ""
    env_model = ""
    default_model = ""

    def __init__(self, api_key: str, model: str | None = None, client: httpx.Client | None = None) -> None:
        self.api_key = api_key
        self.model = model or os.getenv(self.env_model, self.default_model)
        self.client = client or httpx.Client(timeout=60)

    def complete(self, system: str, user: str) -> str:
        raise NotImplementedError


class AnthropicProvider(_Provider):
    name, env_key, env_model, default_model = "anthropic", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "claude-3-5-haiku-latest"

    def complete(self, system: str, user: str) -> str:
        r = self.client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
            json={
                "model": self.model,
                "max_tokens": 400,
                "temperature": 0,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
        )
        r.raise_for_status()
        return r.json()["content"][0]["text"]


class OpenAIProvider(_Provider):
    name, env_key, env_model, default_model = "openai", "OPENAI_API_KEY", "OPENAI_MODEL", "gpt-4o-mini"

    def complete(self, system: str, user: str) -> str:
        r = self.client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "temperature": 0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            },
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


class GeminiProvider(_Provider):
    name, env_key, env_model, default_model = "gemini", "GEMINI_API_KEY", "GEMINI_MODEL", "gemini-1.5-flash"

    def complete(self, system: str, user: str) -> str:
        r = self.client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self.api_key},
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"temperature": 0},
            },
        )
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]


PROVIDERS = {p.name: p for p in (AnthropicProvider, OpenAIProvider, GeminiProvider)}


def get_provider(name: str, env: dict | None = None) -> _Provider | None:
    env = os.environ if env is None else env
    name = (name or "mock").lower()
    if name in ("mock", "none"):
        return None
    if name not in PROVIDERS:
        raise ProviderError(f"unknown provider {name!r}; use mock, anthropic, gemini or openai")
    cls = PROVIDERS[name]
    if not env.get(cls.env_key):
        raise ProviderError(f"provider {name!r} selected but {cls.env_key} is not set")
    return cls(api_key=env[cls.env_key])
