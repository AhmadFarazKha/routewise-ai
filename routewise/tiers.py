"""Model tiers for RouteWise AI.

Three generic tiers (cheap / standard / premium) with stated cost,
latency, context, and per-task capability. These are *illustrative
synthetic parameters* in the shape of real 2026 API pricing — no vendor
model is named or benchmarked, and capability numbers are assumptions of
the simulation, published here so anyone can challenge or replace them.
Capability = expected answer quality (0..1) on a task of difficulty d:
quality = capability_ceiling - slope * d, floored; language penalties
apply on top (cheap tiers lose most on Urdu / Roman Urdu).
"""
from __future__ import annotations

TASK_TYPES = ["qa_chat", "code", "math_reasoning", "translation",
              "summarization", "extraction", "creative", "support"]

# ceiling/slope per task type; cost USD per 1k tokens (in/out blended
# separately); latency ms = base + per_output_token * output_tokens.
TIERS = {
    "cheap": {
        "cost_in_per_1k": 0.00015, "cost_out_per_1k": 0.00060,
        "latency_base_ms": 180, "latency_per_out_token_ms": 6,
        "context_tokens": 32000,
        "capability": {  # (ceiling, difficulty slope)
            "qa_chat": (0.86, 0.35), "code": (0.72, 0.55),
            "math_reasoning": (0.68, 0.60), "translation": (0.80, 0.40),
            "summarization": (0.88, 0.30), "extraction": (0.90, 0.28),
            "creative": (0.78, 0.40), "support": (0.87, 0.32)},
        "language_penalty": {"english": 0.0, "urdu_script": 0.14,
                             "roman_urdu": 0.18, "mixed": 0.15},
    },
    "standard": {
        "cost_in_per_1k": 0.00100, "cost_out_per_1k": 0.00400,
        "latency_base_ms": 350, "latency_per_out_token_ms": 11,
        "context_tokens": 128000,
        "capability": {
            "qa_chat": (0.94, 0.18), "code": (0.90, 0.32),
            "math_reasoning": (0.88, 0.34), "translation": (0.92, 0.22),
            "summarization": (0.95, 0.15), "extraction": (0.96, 0.13),
            "creative": (0.91, 0.22), "support": (0.94, 0.17)},
        "language_penalty": {"english": 0.0, "urdu_script": 0.05,
                             "roman_urdu": 0.08, "mixed": 0.06},
    },
    "premium": {
        "cost_in_per_1k": 0.00500, "cost_out_per_1k": 0.02000,
        "latency_base_ms": 600, "latency_per_out_token_ms": 19,
        "context_tokens": 200000,
        "capability": {
            "qa_chat": (0.96, 0.14), "code": (0.94, 0.26),
            "math_reasoning": (0.93, 0.28), "translation": (0.95, 0.18),
            "summarization": (0.96, 0.11), "extraction": (0.97, 0.10),
            "creative": (0.94, 0.19), "support": (0.95, 0.14)},
        "language_penalty": {"english": 0.0, "urdu_script": 0.02,
                             "roman_urdu": 0.03, "mixed": 0.02},
    },
}
TIER_ORDER = ["cheap", "standard", "premium"]


def expected_quality(tier: str, task_type: str, difficulty: float,
                     language: str = "english") -> float:
    """Predicted quality (router's model of the world)."""
    spec = TIERS[tier]
    ceiling, slope = spec["capability"].get(
        task_type, spec["capability"]["qa_chat"])
    q = ceiling - slope * max(0.0, min(1.0, difficulty))
    q -= spec["language_penalty"].get(language, 0.0)
    return max(0.02, min(0.99, q))


def estimate_tokens(text: str, language: str = "english") -> int:
    """Rough input-token estimate. Urdu script tokenises less efficiently
    in most BPE vocabularies, so it costs more tokens per word — priced
    in here instead of discovered on the invoice."""
    words = max(1, len(text.split()))
    factor = {"english": 1.33, "urdu_script": 2.6,
              "roman_urdu": 1.7, "mixed": 2.0}.get(language, 1.33)
    return max(8, int(words * factor))


def request_cost(tier: str, in_tokens: int, out_tokens: int) -> float:
    spec = TIERS[tier]
    return (in_tokens / 1000 * spec["cost_in_per_1k"]
            + out_tokens / 1000 * spec["cost_out_per_1k"])


def request_latency_ms(tier: str, out_tokens: int) -> float:
    spec = TIERS[tier]
    return spec["latency_base_ms"] + spec["latency_per_out_token_ms"] * out_tokens
