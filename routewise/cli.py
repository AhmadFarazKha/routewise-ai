"""CLI: `python -m routewise demo` (full simulation vs baselines) and
`python -m routewise route "prompt text"` (one auditable decision)."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from .dataset import generate_workload
from .evaluate import evaluate
from .router import Router
from .visualize import (cli_capture, distribution_chart, language_chart,
                        strategy_chart)

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
SEED = 20261224
DAILY_BUDGET_USD = 1.50


def run_demo(out_dir: Path = OUTPUTS, seed: int = SEED) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    workload = generate_workload(seed=seed, n=600)
    t0 = time.perf_counter()
    result = evaluate(workload, seed=seed,
                      daily_budget_usd=DAILY_BUDGET_USD)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    rows = result.pop("routed_rows")
    s, comp = result["strategies"], result["comparison"]
    dist = result["routing_distribution"]

    report = {
        "project": "RouteWise AI",
        "data": "SYNTHETIC seeded workload (no real user prompts); tier "
                "cost/capability parameters are published assumptions in "
                "routewise/tiers.py, not vendor benchmarks",
        "seed": seed,
        "workload_requests": len(workload),
        "daily_budget_usd": DAILY_BUDGET_USD,
        **result,
        "routing_latency_ms_per_request": round(elapsed_ms / len(workload), 3),
    }
    (out_dir / "measured.json").write_text(json.dumps(report, indent=2))
    (out_dir / "report.json").write_text(json.dumps(report, indent=2))

    lines = [
        "$ python scripts/run_demo.py",
        f"RouteWise AI - {len(workload)} synthetic requests "
        f"(EN / Urdu script / Roman Urdu)",
        f"  routed: cheap {dist.get('cheap', 0)}  standard "
        f"{dist.get('standard', 0)}  premium {dist.get('premium', 0)}",
        f"  cost ${s['routewise']['total_cost_usd']:.2f} vs always-premium "
        f"${s['always_premium']['total_cost_usd']:.2f}  "
        f"(saved {comp['cost_saved_vs_premium_pct']:.1f}%)",
        f"  quality retained {comp['quality_retained_vs_premium_pct']:.1f}%"
        f"  success {s['routewise']['success_rate']:.1%} vs premium "
        f"{s['always_premium']['success_rate']:.1%}",
        f"  always-cheap quality {s['always_cheap']['mean_quality']:.3f} "
        f"(success {s['always_cheap']['success_rate']:.1%}) - cheap alone "
        f"is not enough",
        f"  high-risk premium coverage "
        f"{result['high_risk']['coverage_pct']:.0f}%  "
        f"({result['high_risk']['routed_premium']}/"
        f"{result['high_risk']['requests']})  budget violations "
        f"{s['routewise']['budget_violations']}",
        "  Completed successfully - outputs/measured.json + charts",
    ]
    strategy_chart(s).save(out_dir / "strategy_chart.png")
    distribution_chart(dist, len(workload)).save(
        out_dir / "distribution_chart.png")
    language_chart(result["per_language"]).save(
        out_dir / "language_chart.png")
    cli_capture(lines).save(out_dir / "cli_output.png")

    md = [
        "# RouteWise AI — measured report (SYNTHETIC workload)",
        "",
        f"Seed {seed}, {len(workload)} synthetic requests, daily budget "
        f"${DAILY_BUDGET_USD:.2f}. Tier parameters are published "
        "assumptions (routewise/tiers.py), not vendor benchmarks.",
        "",
        "| Strategy | Cost USD | Mean quality | Success | p50 ms | "
        "p95 ms | Budget violations |",
        "|---|---|---|---|---|---|---|",
    ]
    for name in ("routewise", "always_premium", "always_standard",
                 "always_cheap"):
        r = s[name]
        md.append(f"| {name} | {r['total_cost_usd']:.2f} | "
                  f"{r['mean_quality']:.3f} | {r['success_rate']:.1%} | "
                  f"{r['p50_latency_ms']:.0f} | {r['p95_latency_ms']:.0f} | "
                  f"{r['budget_violations']} |")
    md += [
        "",
        f"- Cost saved vs always-premium: "
        f"**{comp['cost_saved_vs_premium_pct']:.1f}%**",
        f"- Quality retained vs always-premium: "
        f"**{comp['quality_retained_vs_premium_pct']:.1f}%**",
        f"- Routing distribution: {dist}",
        f"- Escalations: {result['escalations']} "
        f"(human review {result['human_review']})",
        f"- High-risk premium coverage: "
        f"{result['high_risk']['coverage_pct']:.0f}% "
        f"({result['high_risk']['routed_premium']}/"
        f"{result['high_risk']['requests']})",
        f"- Per-request cap breaches: {result['cap_breaches']}",
        f"- Classifier accuracy vs ground truth: "
        f"{result['classifier_accuracy']}",
        "",
        "## Per-language quality",
        "",
        "| Language | n | RouteWise | Always-cheap | Tiers |",
        "|---|---|---|---|---|",
    ]
    for lang, row in sorted(result["per_language"].items()):
        md.append(f"| {lang} | {row['requests']} | "
                  f"{row['routewise_quality']:.3f} | "
                  f"{row['always_cheap_quality']:.3f} | {row['tiers']} |")
    (out_dir / "report.md").write_text("\n".join(md) + "\n")

    html_rows = "".join(
        f"<tr><td>{d['request_id']}</td><td>{d['text'][:70]}</td>"
        f"<td>{d['tier']}</td><td>${d['cost_usd']:.4f}</td></tr>"
        for d in result["sample_decisions"])
    (out_dir / "report.html").write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>RouteWise AI report</title></head>"
        "<body style='font-family:sans-serif;background:#111827;color:#e5e7eb'>"
        "<h1>RouteWise AI — Input / Output Test</h1>"
        f"<p>Input: {len(workload)} synthetic prompts &rarr; Output: tier "
        f"per request. Saved {comp['cost_saved_vs_premium_pct']:.1f}% vs "
        f"always-premium, quality retained "
        f"{comp['quality_retained_vs_premium_pct']:.1f}% (synthetic).</p>"
        f"<table border='1' cellspacing='0' cellpadding='6'>{html_rows}"
        "</table></body></html>\n")

    for line in lines:
        print(line)
    return report


def route_one(text: str) -> dict:
    decision = Router().route(text)
    print(json.dumps(decision, indent=2, ensure_ascii=False))
    return decision


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="routewise")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run the full synthetic simulation")
    p = sub.add_parser("route", help="route one prompt with reasons")
    p.add_argument("text")
    args = parser.parse_args(argv)
    if args.cmd == "demo":
        run_demo()
    else:
        route_one(args.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
