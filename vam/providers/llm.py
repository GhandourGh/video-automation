"""LLM access. Every call is priced from the real token usage and goes through the budget guard."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable, Protocol

import requests

from ..budget import BudgetGuard
from ..config import LlmPrice, env
from ..errors import PermanentError, TransientError


@dataclass
class LlmResult:
    data: dict
    input_tokens: int
    output_tokens: int
    cost_usd: float


class LLM(Protocol):
    name: str

    def complete_json(self, *, system: str, user: str, stage: str, video_id: str | None,
                      max_output_tokens: int = 6000) -> LlmResult: ...


def price(p: LlmPrice, input_tokens: int, output_tokens: int) -> float:
    return input_tokens / 1e6 * p.input_per_m + output_tokens / 1e6 * p.output_per_m


def rough_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class AzureOpenAI:
    """Azure OpenAI v1 chat completions API with JSON output.

    Reasoning models bill hidden reasoning tokens as output, so the estimate
    reserves the full max_output_tokens.
    """

    def __init__(self, guard: BudgetGuard, prices: dict[str, LlmPrice], deployment: str | None = None,
                 timeout: int = 180):
        self.guard = guard
        self.endpoint = env("AZURE_OPENAI_ENDPOINT").rstrip("/")
        self.key = env("AZURE_OPENAI_API_KEY")
        self.deployment = deployment or env("AZURE_OPENAI_DEPLOYMENT")
        self.name = f"azure-openai:{self.deployment}"
        model_key = next((k for k in prices if self.deployment.startswith(k)), None)
        if model_key is None:
            raise PermanentError(f"No price configured for deployment {self.deployment!r} in config.yaml")
        self.price = prices[model_key]
        self.timeout = timeout

    def complete_json(self, *, system, user, stage, video_id, max_output_tokens=6000) -> LlmResult:
        estimate = price(self.price, rough_tokens(system + user), max_output_tokens)
        with self.guard.charge(stage=stage, provider=self.name, estimate_usd=estimate,
                               video_id=video_id) as charge:
            body = {
                "model": self.deployment,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_object"},
                "max_completion_tokens": max_output_tokens,
            }
            try:
                r = requests.post(f"{self.endpoint}/openai/v1/chat/completions",
                                  headers={"api-key": self.key}, json=body, timeout=self.timeout)
            except requests.RequestException as exc:
                raise TransientError(f"LLM request failed: {exc}") from exc
            if r.status_code == 429 or r.status_code >= 500:
                charge.settle(0.0)  # rejected before generation
                raise TransientError(f"LLM HTTP {r.status_code}: {r.text[:300]}")
            if r.status_code >= 400:
                charge.settle(0.0)
                raise PermanentError(f"LLM HTTP {r.status_code}: {r.text[:300]}")
            payload = r.json()
            usage = payload.get("usage", {})
            tin, tout = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
            cost = price(self.price, tin, tout)
            charge.settle(cost)
            choice = payload["choices"][0]
            if choice.get("finish_reason") == "length":
                raise TransientError("LLM output truncated (max tokens reached)")
            try:
                data = json.loads(choice["message"]["content"])
            except (TypeError, json.JSONDecodeError) as exc:
                raise TransientError(f"LLM returned invalid JSON: {exc}") from exc
            return LlmResult(data, tin, tout, cost)


class FakeLLM:
    """Deterministic stand-in for tests and `--dry-run`. Costs nothing."""

    name = "fake-llm"

    def __init__(self, handler: Callable[[str, str, str], dict]):
        self.handler = handler
        self.calls: list[str] = []

    def complete_json(self, *, system, user, stage, video_id, max_output_tokens=6000) -> LlmResult:
        self.calls.append(stage)
        return LlmResult(self.handler(stage, system, user), 0, 0, 0.0)
