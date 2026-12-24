"""Simulation evaluation: RouteWise vs always-premium / always-cheap /
always-standard baselines on the same seeded synthetic workload.

Realised quality per request = tier capability at the request's hidden
true difficulty + seeded noise (same noise draw per request across
strategies, so comparisons are paired, not luck). A request 'succeeds'
when realised quality >= 0.75. Costs/latencies come from tiers.py.
"""
from __future__ import annotations

import random
import statistics

from .classify import classify_prompt
from .router import Router
from .tiers import (estimate_tokens, expected_quality, request_cost,
                    request_latency_ms)

SUCCESS_BAR = 0.75


def _realised_quality(tier, request, noise):
    q = expected_quality(tier, request.true_type, request.true_difficulty,
                         request.true_language)
    return max(0.0, min(1.0, q + noise))


def _summarise(rows, daily_budget_usd):
    costs = [r["cost_usd"] for r in rows]
    qualities = [r["quality"] for r in rows]
    latencies = sorted(r["latency_ms"] for r in rows)
    n = len(rows)
    return {
        "requests": n,
        "total_cost_usd": round(sum(costs), 4),
        "mean_cost_usd": round(sum(costs) / n, 6),
        "mean_quality": round(sum(qualities) / n, 4),
        "success_rate": round(
            sum(1 for q in qualities if q >= SUCCESS_BAR) / n, 4),
        "p50_latency_ms": round(statistics.median(latencies), 1),
        "p95_latency_ms": round(latencies[int(0.95 * (n - 1))], 1),
        "budget_violations": 1 if sum(costs) > daily_budget_usd else 0,
        "over_budget_usd": round(max(0.0, sum(costs) - daily_budget_usd), 4),
    }


def evaluate(workload, seed: int = 20261224, daily_budget_usd: float = 1.50,
             request_cap_usd: float = 0.01) -> dict:
    rng = random.Random(seed + 777)
    noises = [rng.gauss(0, 0.035) for _ in workload]

    router = Router(daily_budget_usd=daily_budget_usd,
                    expected_requests=len(workload),
                    request_cap_usd=request_cap_usd)
    routed_rows, decisions = [], []
    for req, noise in zip(workload, noises):
        decision = router.route(req.text, out_tokens=req.out_tokens)
        decisions.append(decision)
        routed_rows.append({
            "request_id": req.request_id, "tier": decision["tier"],
            "cost_usd": decision["cost_usd"],
            "latency_ms": decision["latency_ms_est"],
            "quality": _realised_quality(decision["tier"], req, noise),
            "true_type": req.true_type, "true_language": req.true_language,
            "high_risk": req.high_risk,
            "escalated": decision["escalated"],
            "cap_breach": decision["cap_breach"],
        })

    strategies = {"routewise": _summarise(routed_rows, daily_budget_usd)}
    baseline_rows = {}
    for tier in ("premium", "cheap", "standard"):
        rows = []
        for req, noise in zip(workload, noises):
            in_tokens = estimate_tokens(req.text, req.true_language)
            rows.append({
                "request_id": req.request_id, "tier": tier,
                "cost_usd": request_cost(tier, in_tokens, req.out_tokens),
                "latency_ms": request_latency_ms(tier, req.out_tokens),
                "quality": _realised_quality(tier, req, noise),
                "true_type": req.true_type,
                "true_language": req.true_language,
                "high_risk": req.high_risk,
                "escalated": False, "cap_breach": False})
        baseline_rows[tier] = rows
        strategies[f"always_{tier}"] = _summarise(rows, daily_budget_usd)

    premium = strategies["always_premium"]
    routed = strategies["routewise"]
    comparison = {
        "cost_saved_vs_premium_pct": round(
            100 * (1 - routed["total_cost_usd"]
                   / premium["total_cost_usd"]), 2),
        "quality_retained_vs_premium_pct": round(
            100 * routed["mean_quality"] / premium["mean_quality"], 2),
        "success_rate_delta_vs_premium_pp": round(
            100 * (routed["success_rate"] - premium["success_rate"]), 2),
        "cost_multiple_vs_cheap": round(
            routed["total_cost_usd"]
            / strategies["always_cheap"]["total_cost_usd"], 2),
    }

    from collections import Counter
    distribution = dict(Counter(r["tier"] for r in routed_rows))
    high_risk_rows = [r for r in routed_rows if r["high_risk"]]
    per_language = {}
    for lang in sorted({r["true_language"] for r in routed_rows}):
        rows = [r for r in routed_rows if r["true_language"] == lang]
        cheap_rows = [r for r in baseline_rows["cheap"]
                      if r["true_language"] == lang]
        per_language[lang] = {
            "requests": len(rows),
            "routewise_quality": round(
                sum(r["quality"] for r in rows) / len(rows), 4),
            "always_cheap_quality": round(
                sum(r["quality"] for r in cheap_rows) / len(cheap_rows), 4),
            "tiers": dict(Counter(r["tier"] for r in rows)),
        }

    # Classifier accuracy vs hidden ground truth (router honesty check).
    type_ok = lang_ok = risk_ok = 0
    for req, decision in zip(workload, decisions):
        cls = decision["classification"]
        type_ok += cls["task_type"] == req.true_type
        lang_ok += cls["language"] == req.true_language
        risk_ok += (cls["risk_level"] == "high") == req.high_risk

    return {
        "strategies": strategies,
        "comparison": comparison,
        "routing_distribution": distribution,
        "escalations": sum(1 for r in routed_rows if r["escalated"]),
        "human_review": sum(1 for d in decisions if d["human_review"]),
        "cap_breaches": sum(1 for r in routed_rows if r["cap_breach"]),
        "high_risk": {
            "requests": len(high_risk_rows),
            "routed_premium": sum(1 for r in high_risk_rows
                                  if r["tier"] == "premium"),
            "coverage_pct": round(
                100 * sum(1 for r in high_risk_rows
                          if r["tier"] == "premium")
                / max(1, len(high_risk_rows)), 2),
        },
        "per_language": per_language,
        "classifier_accuracy": {
            "task_type": round(type_ok / len(workload), 4),
            "language": round(lang_ok / len(workload), 4),
            "risk": round(risk_ok / len(workload), 4),
        },
        "sample_decisions": [
            {"request_id": req.request_id, "text": req.text[:110],
             "tier": d["tier"], "cost_usd": d["cost_usd"],
             "predicted_quality": d["predicted_quality"],
             "reasons": d["reasons"]}
            for req, d in list(zip(workload, decisions))[:2]
            + [(r, d) for r, d in zip(workload, decisions)
               if d["escalated"]][:2]
            + [(r, d) for r, d in zip(workload, decisions)
               if d["classification"]["language"] == "roman_urdu"][:2]],
        "routed_rows": routed_rows,
    }
