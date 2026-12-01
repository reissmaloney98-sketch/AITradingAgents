"""Claude client with three guards: answers must be valid JSON matching a schema, a hard monthly spend cap,
and failures return None (callers treat None as "no"). Spend is tracked in data/ai_spend.json.

Prices: platform.claude.com/docs/en/about-claude/pricing (checked 2026-11-26), USD per million tokens.
"""
import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

log = logging.getLogger("tsys.ai")

MODELS = {
    "haiku": ("claude-haiku-5-5", 0.10, 0.50),     # prompts under 100k tokens
    "sonnet": ("claude-sonnet-5-5", 2.00, 10.00),
    "opus": ("claude-opus-5-5", 4.00, 20.00),
}

T = TypeVar("T", bound=BaseModel)


class Spend:
    def __init__(self, path: Path, cap_usd: float):
        self.path, self.cap = path, cap_usd

    def _month(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m")

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except Exception:
            return {}

    def used(self) -> float:
        return float(self._load().get(self._month(), 0.0))

    def add(self, usd: float) -> None:
        d = self._load()
        m = self._month()
        d[m] = round(float(d.get(m, 0.0)) + usd, 6)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(d))

    def allowed(self) -> bool:
        return self.used() < self.cap


class LLM(Protocol):
    async def ask_json(self, model: str, system: str, user: str, schema: type[T], max_tokens: int = 600) -> T | None: ...


def extract_json(text: str) -> Any:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in reply")
    return json.loads(m.group())


class ClaudeLLM:
    def __init__(self, api_key: str, spend: Spend, timeout: float = 30.0):
        import anthropic
        if not api_key:
            raise ValueError("no API key: set TSYS_ANTHROPIC_API_KEY in .env")
        self.client = anthropic.AsyncAnthropic(api_key=api_key, timeout=timeout)
        self.spend = spend

    async def ask_json(self, model, system, user, schema, max_tokens=600):
        if not self.spend.allowed():
            log.warning("monthly AI cap reached ($%.2f) - AI answer skipped", self.spend.cap)
            return None
        model_id, pin, pout = MODELS[model]
        prompt = (user + "\n\nReply with ONE JSON object only - no other text, no markdown. Keep every list to at most "
                  "3 short items (under 25 words each). Schema:\n" + json.dumps(schema.model_json_schema()))
        max_tokens = max(max_tokens, 1500)
        for attempt in (1, 2):
            try:
                msg = await self.client.messages.create(
                    model=model_id, max_tokens=max_tokens, system=system,
                    messages=[{"role": "user", "content": prompt}])
            except Exception as e:
                log.warning("Claude call failed (%s): %r", model, e)
                return None
            u = msg.usage
            cost = ((u.input_tokens + (u.cache_creation_input_tokens or 0) * 1.25) * pin
                    + (u.cache_read_input_tokens or 0) * pin * 0.1 + u.output_tokens * pout) / 1e6
            self.spend.add(cost)
            text = "".join(getattr(b, "text", "") for b in msg.content)
            try:
                return schema.model_validate(extract_json(text))
            except (ValueError, ValidationError) as e:
                log.warning("Claude reply didn't match schema (attempt %d, stop=%s, out=%d tokens): %s | reply starts: %r",
                            attempt, msg.stop_reason, u.output_tokens, e, text[:300])
        return None


class FakeLLM:
    """For tests: returns canned answers by schema name, or None. Records every call."""

    def __init__(self, answers: dict[str, dict | None]):
        self.answers, self.calls = answers, []

    async def ask_json(self, model, system, user, schema, max_tokens=600):
        self.calls.append((model, schema.__name__, user))
        await asyncio.sleep(0)
        a = self.answers.get(schema.__name__)
        return None if a is None else schema.model_validate(a)
