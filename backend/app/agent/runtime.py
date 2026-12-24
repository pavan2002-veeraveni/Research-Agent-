import json
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import settings

# gpt-4o-mini reference pricing per 1M tokens (USD)
INPUT_COST_PER_M = 0.15
OUTPUT_COST_PER_M = 0.60


@dataclass
class RunTelemetry:
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    events: list[dict[str, Any]] = field(default_factory=list)

    def record(self, stage: str, in_tok: int, out_tok: int, latency_ms: int) -> float:
        cost = (in_tok / 1_000_000) * INPUT_COST_PER_M + (out_tok / 1_000_000) * OUTPUT_COST_PER_M
        self.input_tokens += in_tok
        self.output_tokens += out_tok
        self.cost_usd += cost
        self.events.append({
            "stage": stage,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cost_usd": round(cost, 6),
            "latency_ms": latency_ms,
        })
        return cost


class LLMRuntime:
    """OpenAI-compatible LLM runtime with automatic token/cost telemetry and offline fallback."""

    def __init__(self) -> None:
        self.telemetry = RunTelemetry()

    def reset_telemetry(self) -> RunTelemetry:
        self.telemetry = RunTelemetry()
        return self.telemetry

    @property
    def has_live_llm(self) -> bool:
        return bool(settings.openai_api_key.strip())

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        stage: str = "llm_call",
    ) -> dict[str, Any] | None:
        """Calls the configured LLM for JSON output. Returns None in offline mode."""
        if not self.has_live_llm:
            # Estimate simulated token accounting for offline deterministic mode
            est_in = max(20, (len(system_prompt) + len(user_prompt)) // 4)
            est_out = 120
            self.telemetry.record(stage, est_in, est_out, latency_ms=12)
            return None

        t0 = time.perf_counter()
        url = f"{settings.openai_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.model_name,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        for attempt in range(2):
            resp = httpx.post(url, headers=headers, json=payload, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            usage = data.get("usage", {})
            latency_ms = int((time.perf_counter() - t0) * 1000)
            self.telemetry.record(
                stage,
                int(usage.get("prompt_tokens", 0)),
                int(usage.get("completion_tokens", 0)),
                latency_ms,
            )
            content = data["choices"][0]["message"]["content"]
            try:
                return json.loads(content)
            except json.JSONDecodeError:
                if attempt == 1:
                    raise
        return None


runtime = LLMRuntime()
