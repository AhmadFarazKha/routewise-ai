"""Cost-quality routing policy for RouteWise AI.

Policy (auditable, in order):
1. High-risk prompts (medical/legal/financial/safety) always escalate to
   premium + human-review flag. Cost saving never outranks safety.
2. Otherwise pick the cheapest tier whose *predicted* quality meets the
   quality bar for this task/complexity/language, inside the latency SLO
   and context limit.
3. Budget pressure: when the remaining daily budget per remaining
   request falls below a stated threshold, the quality bar for
   normal-risk work is lowered by a stated step (never for high-risk),
   and the downgrade is recorded in the routing reasons.
4. Per-request cost cap: if even the chosen tier breaches the cap, step
   down where allowed and flag the breach instead of hiding it.
Every decision returns human-readable reasons.
"""
from __future__ import annotations

from .classify import classify_prompt
from .tiers import (TIER_ORDER, TIERS, estimate_tokens, expected_quality,
                    request_cost, request_latency_ms)

# Quality bar by task type at complexity 0; bar rises with complexity.
QUALITY_BAR = {
    "qa_chat": 0.80, "code": 0.82, "math_reasoning": 0.82,
    "translation": 0.82, "summarization": 0.80, "extraction": 0.84,
    "creative": 0.76, "support": 0.80,
}


def estimated_difficulty(task_type: str, complexity: float) -> float:
    """Map classifier complexity to expected task difficulty.

    Complexity is a surface signal (length/structure/markers); true
    difficulty runs higher, especially for code/math. This calibrated
    mapping is what stops the router sending genuinely hard work to a
    cheap tier because the prompt happened to be short."""
    base = 0.26 if task_type in ("code", "math_reasoning") else 0.18
    return min(0.95, base + 0.65 * complexity)
DEFAULT_LATENCY_SLO_MS = 6000
DEFAULT_REQUEST_CAP_USD = 0.01


def quality_bar(task_type: str, complexity: float, risk_level: str,
                language: str = "english") -> float:
    bar = QUALITY_BAR.get(task_type, 0.80) + 0.10 * complexity
    if language != "english":
        # Cheap/standard tiers lose quality on Urdu/Roman Urdu first;
        # demand a higher predicted bar before trusting them there.
        bar += 0.01
    if risk_level == "high":
        bar = max(bar, 0.90)
    return min(0.95, bar)


class Router:
    def __init__(self, daily_budget_usd: float = 1.50,
                 expected_requests: int = 600,
                 latency_slo_ms: float = DEFAULT_LATENCY_SLO_MS,
                 request_cap_usd: float = DEFAULT_REQUEST_CAP_USD):
        self.daily_budget_usd = daily_budget_usd
        self.expected_requests = expected_requests
        self.latency_slo_ms = latency_slo_ms
        self.request_cap_usd = request_cap_usd
        self.spent_usd = 0.0
        self.served = 0

    def budget_pressure(self) -> float:
        """0 = on pace, 1 = spending far ahead of request pace.

        Compares fraction of budget spent vs fraction of expected
        requests served; pressure only builds when spend runs ahead."""
        if self.daily_budget_usd <= 0:
            return 1.0
        spent_frac = self.spent_usd / self.daily_budget_usd
        served_frac = self.served / max(1, self.expected_requests)
        ahead = spent_frac - served_frac
        return round(max(0.0, min(1.0, ahead * 3.0)), 3)

    def route(self, text: str, out_tokens: int = 220,
              classification: dict | None = None) -> dict:
        cls = classification or classify_prompt(text)
        in_tokens = estimate_tokens(text, cls["language"])
        reasons = [
            f"classified {cls['task_type']} / {cls['language']} / "
            f"complexity {cls['complexity']:.2f} / risk {cls['risk_level']}"]
        if cls["complexity_reasons"]:
            reasons.append("complexity: " + "; ".join(cls["complexity_reasons"]))
        bar = quality_bar(cls["task_type"], cls["complexity"],
                          cls["risk_level"], cls["language"])
        difficulty = estimated_difficulty(cls["task_type"],
                                          cls["complexity"])
        pressure = self.budget_pressure()
        escalated = False
        human_review = False

        if cls["risk_level"] == "high":
            tier = "premium"
            escalated = True
            human_review = True
            reasons.append(
                f"HIGH RISK ({', '.join(cls['risk_domains'])}): escalated "
                f"to premium + human review; budget rules do not apply")
        else:
            effective_bar = bar
            if pressure > 0:
                effective_bar = max(0.62, bar - 0.10 * pressure)
                reasons.append(
                    f"budget pressure {pressure:.2f}: quality bar lowered "
                    f"{bar:.2f} -> {effective_bar:.2f} (normal-risk only)")
            tier = None
            for candidate in TIER_ORDER:
                q = expected_quality(candidate, cls["task_type"],
                                     difficulty, cls["language"])
                latency = request_latency_ms(candidate, out_tokens)
                fits_context = in_tokens <= TIERS[candidate]["context_tokens"]
                if q >= effective_bar and latency <= self.latency_slo_ms \
                        and fits_context:
                    tier = candidate
                    reasons.append(
                        f"{candidate} is cheapest tier meeting quality bar "
                        f"{effective_bar:.2f} (predicted {q:.2f}), latency "
                        f"{latency:.0f} ms within SLO")
                    break
                reasons.append(
                    f"{candidate} rejected: predicted quality {q:.2f} vs "
                    f"bar {effective_bar:.2f}"
                    + ("" if latency <= self.latency_slo_ms
                       else f", latency {latency:.0f} ms over SLO"))
            if tier is None:
                tier = "premium"
                escalated = True
                reasons.append("no tier meets the bar: premium chosen as "
                               "best available (escalation)")

        cost = request_cost(tier, in_tokens, out_tokens)
        cap_breach = cost > self.request_cap_usd
        if cap_breach and cls["risk_level"] != "high":
            idx = TIER_ORDER.index(tier)
            while idx > 0 and request_cost(
                    TIER_ORDER[idx], in_tokens, out_tokens) \
                    > self.request_cap_usd:
                idx -= 1
            if TIER_ORDER[idx] != tier:
                reasons.append(
                    f"per-request cap ${self.request_cap_usd:.3f} breached "
                    f"by {tier} (${cost:.4f}): stepped down to "
                    f"{TIER_ORDER[idx]}")
                tier = TIER_ORDER[idx]
                cost = request_cost(tier, in_tokens, out_tokens)
                cap_breach = cost > self.request_cap_usd
        if cap_breach:
            reasons.append(
                f"WARNING: cost ${cost:.4f} still breaches per-request cap "
                f"${self.request_cap_usd:.3f} (flagged, not hidden)")

        decision = {
            "tier": tier,
            "classification": cls,
            "in_tokens_est": in_tokens, "out_tokens_est": out_tokens,
            "predicted_quality": round(expected_quality(
                tier, cls["task_type"], difficulty, cls["language"]), 4),
            "estimated_difficulty": round(difficulty, 3),
            "quality_bar": round(bar, 4),
            "cost_usd": round(cost, 6),
            "latency_ms_est": round(request_latency_ms(tier, out_tokens), 1),
            "escalated": escalated, "human_review": human_review,
            "budget_pressure": pressure,
            "cap_breach": cap_breach,
            "reasons": reasons,
        }
        self.spent_usd += cost
        self.served += 1
        return decision
