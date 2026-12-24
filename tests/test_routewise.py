"""RouteWise tests: classification (incl. Urdu/Roman Urdu), tiers,
routing policy (escalation, budget, cap), evaluation vs baselines, CLI."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routewise.classify import (assess_risk, classify_prompt, classify_type,
                                complexity_score, detect_language)
from routewise.cli import route_one, run_demo
from routewise.dataset import generate_workload
from routewise.evaluate import evaluate
from routewise.router import Router, estimated_difficulty, quality_bar
from routewise.tiers import (TIERS, estimate_tokens, expected_quality,
                             request_cost, request_latency_ms)


# --- language --------------------------------------------------------------------
def test_language_english():
    assert detect_language("What is the capital of France?")["language"] \
        == "english"


def test_language_urdu_script():
    text = "مجھے بتائیں کہ پاکستان میں موسم کیوں بدلتا ہے؟"
    assert detect_language(text)["language"] == "urdu_script"


def test_language_roman_urdu():
    text = "Mujhe batao ke barish kyun hoti hai, asaan alfaaz mein samjhao."
    assert detect_language(text)["language"] == "roman_urdu"


def test_language_mixed():
    text = "Please translate this sentence for me today: مجھے اردو میں جواب چاہیے شکریہ"
    assert detect_language(text)["language"] == "mixed"


def test_language_english_with_urdu_word_not_misread():
    assert detect_language("The word urdu appears in this English "
                           "sentence about languages and scripts today.")[
        "language"] == "english"


# --- type / complexity / risk ------------------------------------------------------
def test_type_code():
    assert classify_type("Fix this Python bug in my function") == "code"


def test_type_translation_roman_urdu():
    assert classify_type("Is jumlay ka tarjuma english mein karo") \
        == "translation"


def test_type_summarization():
    assert classify_type("Summarize this report in three lines") \
        == "summarization"


def test_type_default_qa():
    assert classify_type("Who wrote the national anthem?") == "qa_chat"


def test_complexity_long_multistep_higher():
    simple = complexity_score("What is 2 + 2?")["complexity"]
    hard = complexity_score(
        "First design the architecture, then compare trade-offs, "
        "additionally analyse concurrency failure modes step by step "
        "with 10 nodes, 3 regions, 99.9 percent uptime and 50000 "
        "requests per second across the distributed system design.")[
        "complexity"]
    assert hard > simple and hard > 0.4


def test_risk_medical_high():
    assert assess_risk("What medicine dosage for this diagnosis?")[
        "risk_level"] == "high"


def test_risk_password_reset_not_high():
    # Routine support must not escalate: bare "password reset" is normal.
    assert assess_risk("My password reset link expired, help")[
        "risk_level"] == "normal"


def test_risk_sharing_otp_high():
    assert assess_risk("Should I share my password and my OTP?")[
        "risk_level"] == "high"


def test_classify_prompt_shape():
    cls = classify_prompt("Mujhe batao ke barish kyun hoti hai, "
                          "asaan alfaaz mein samjhao.")
    assert cls["language"] == "roman_urdu"
    assert cls["risk_level"] == "normal"


# --- tiers ---------------------------------------------------------------------------
def test_tier_cost_ordering():
    costs = [request_cost(t, 500, 300) for t in ("cheap", "standard",
                                                 "premium")]
    assert costs[0] < costs[1] < costs[2]


def test_tier_latency_ordering():
    lat = [request_latency_ms(t, 300) for t in ("cheap", "standard",
                                                "premium")]
    assert lat[0] < lat[1] < lat[2]


def test_quality_premium_beats_cheap_hard_code():
    assert expected_quality("premium", "code", 0.9) > \
        expected_quality("cheap", "code", 0.9) + 0.2


def test_quality_urdu_penalty_cheap_worse():
    en = expected_quality("cheap", "qa_chat", 0.3, "english")
    ur = expected_quality("cheap", "qa_chat", 0.3, "roman_urdu")
    assert en - ur >= 0.15


def test_tokens_urdu_script_costs_more():
    en = estimate_tokens(" ".join(["word"] * 20), "english")
    ur = estimate_tokens(" ".join(["لفظ"] * 20), "urdu_script")
    assert ur > en


def test_all_tiers_cover_all_types():
    for spec in TIERS.values():
        assert len(spec["capability"]) == 8


# --- router policy ---------------------------------------------------------------------
def test_route_easy_english_cheap_or_standard():
    d = Router().route("What is the capital of France?")
    assert d["tier"] in ("cheap", "standard")
    assert d["reasons"] and not d["human_review"]


def test_route_high_risk_always_premium_review():
    d = Router().route("I have chest pain. What medicine dosage should "
                       "I take? Give a diagnosis.")
    assert d["tier"] == "premium" and d["human_review"] and d["escalated"]


def test_route_high_risk_ignores_budget_pressure():
    router = Router(daily_budget_usd=0.01, expected_requests=10)
    router.spent_usd, router.served = 0.009, 9
    d = router.route("Draft legal advice for a court lawsuit contract.")
    assert d["tier"] == "premium" and d["human_review"]


def test_route_hard_code_not_cheap():
    d = Router().route(
        "Design a distributed rate limiter architecture, compare token "
        "bucket vs sliding window, analyse trade-offs and concurrency "
        "failure modes step by step.", out_tokens=650)
    assert d["tier"] in ("standard", "premium")


def test_route_roman_urdu_not_cheap():
    # Cheap tier quality collapses on Roman Urdu; router must price that in.
    d = Router().route("Mujhe batao ke barish kyun hoti hai, asaan "
                       "alfaaz mein samjhao.")
    assert d["tier"] in ("standard", "premium")


def test_route_reasons_present_and_specific():
    d = Router().route("Summarize this report in three lines: sales grew.")
    assert len(d["reasons"]) >= 2
    assert any("classified" in r for r in d["reasons"])


def test_budget_pressure_builds_when_overspending():
    router = Router(daily_budget_usd=1.0, expected_requests=100)
    assert router.budget_pressure() == 0.0
    router.spent_usd, router.served = 0.80, 20
    assert router.budget_pressure() > 0.5


def test_request_cap_step_down_flagged():
    router = Router(request_cap_usd=0.0005)
    d = router.route("Explain how photosynthesis works for a school "
                     "student, with an example.", out_tokens=900)
    assert d["cap_breach"] or d["tier"] == "cheap"
    assert any("cap" in r for r in d["reasons"])


def test_quality_bar_rises_with_complexity_and_risk():
    assert quality_bar("code", 0.9, "normal") > \
        quality_bar("code", 0.0, "normal")
    assert quality_bar("qa_chat", 0.0, "high") >= 0.90


def test_estimated_difficulty_code_higher():
    assert estimated_difficulty("code", 0.2) > \
        estimated_difficulty("qa_chat", 0.2)


def test_router_tracks_spend():
    router = Router()
    d = router.route("What is the capital of Japan?")
    assert router.served == 1
    assert abs(router.spent_usd - d["cost_usd"]) < 1e-9


# --- workload / evaluation --------------------------------------------------------------
def test_workload_deterministic_and_mixed():
    a, b = generate_workload(), generate_workload()
    assert [r.request_id for r in a] == [r.request_id for r in b]
    assert {r.true_language for r in a} == {"english", "urdu_script",
                                            "roman_urdu"}
    assert any(r.high_risk for r in a)


def test_evaluate_beats_premium_on_cost():
    result = evaluate(generate_workload())
    assert result["comparison"]["cost_saved_vs_premium_pct"] > 40


def test_evaluate_quality_retained():
    result = evaluate(generate_workload())
    assert result["comparison"]["quality_retained_vs_premium_pct"] > 90


def test_evaluate_beats_cheap_on_quality():
    result = evaluate(generate_workload())
    s = result["strategies"]
    assert s["routewise"]["mean_quality"] > \
        s["always_cheap"]["mean_quality"] + 0.15
    assert s["routewise"]["success_rate"] > \
        s["always_cheap"]["success_rate"] + 0.3


def test_evaluate_high_risk_coverage_full():
    result = evaluate(generate_workload())
    assert result["high_risk"]["coverage_pct"] == 100.0


def test_evaluate_within_budget_premium_not():
    result = evaluate(generate_workload())
    s = result["strategies"]
    assert s["routewise"]["budget_violations"] == 0
    assert s["always_premium"]["budget_violations"] == 1


def test_evaluate_urdu_quality_rescued():
    result = evaluate(generate_workload())
    for lang in ("roman_urdu", "urdu_script"):
        row = result["per_language"][lang]
        assert row["routewise_quality"] > \
            row["always_cheap_quality"] + 0.2, lang


def test_evaluate_classifier_language_accuracy():
    result = evaluate(generate_workload())
    assert result["classifier_accuracy"]["language"] >= 0.95
    assert result["classifier_accuracy"]["risk"] >= 0.95


# --- CLI -----------------------------------------------------------------------------------
def test_demo_writes_outputs(tmp_path):
    report = run_demo(out_dir=tmp_path)
    for name in ("measured.json", "report.json", "report.md",
                 "report.html", "strategy_chart.png",
                 "distribution_chart.png", "language_chart.png",
                 "cli_output.png"):
        assert (tmp_path / name).exists(), name
    saved = json.loads((tmp_path / "measured.json").read_text())
    assert saved["comparison"] == report["comparison"]
    assert "SYNTHETIC" in saved["data"]


def test_route_one_cli():
    d = route_one("Mujhe batao ke barish kyun hoti hai, asaan alfaaz "
                  "mein samjhao.")
    assert d["tier"] in ("standard", "premium")
    assert d["classification"]["language"] == "roman_urdu"
