"""Transparent prompt classification for RouteWise AI.

Every routing decision starts from three auditable judgements about the
prompt — task type, complexity, risk — plus language detection (English,
Urdu script, Roman Urdu, mixed). All are stated keyword/structure rules a
reviewer can recompute; no embedding black box. Urdu/Roman-Urdu handling
is first-class because cheap model tiers are measurably weaker there,
which the router must price in instead of discovering from complaints.
"""
from __future__ import annotations

import re

# --- language ---------------------------------------------------------------
# Arabic-script block (Urdu uses it, incl. U+0679/U+0688/U+0691/U+06D2 etc.)
_URDU_SCRIPT = re.compile(r"[\u0600-\u06FF\u0750-\u077F]")
_ROMAN_URDU = {
    "kya", "hai", "hain", "mujhe", "mera", "meri", "aap", "tum", "yeh",
    "woh", "aur", "nahi", "kar", "karo", "karna", "chahiye", "batao",
    "bataein", "samjhao", "likho", "tarjuma", "urdu", "mein", "ka", "ki",
    "ke", "se", "par", "bhi", "kuch", "kaise", "kyun", "kab", "kahan",
    "shukriya", "meherbani", "zaroor", "abhi", "kal", "aaj", "bohat",
    "acha", "theek", "masla", "sawal", "jawab", "madad", "dost", "bhai",
    "ghar", "paisa", "kaam", "waqt", "log", "baat", "sunao", "dekho",
}


def detect_language(text: str) -> dict:
    """english | urdu_script | roman_urdu | mixed, with evidence counts."""
    words = re.findall(r"[A-Za-z']+", text.lower())
    urdu_chars = len(_URDU_SCRIPT.findall(text))
    roman_hits = sum(1 for w in words if w in _ROMAN_URDU)
    roman_ratio = roman_hits / len(words) if words else 0.0
    if urdu_chars >= 4 and len(words) >= 4:
        lang = "mixed"
    elif urdu_chars >= 4:
        lang = "urdu_script"
    elif roman_hits >= 2 and roman_ratio >= 0.18:
        lang = "roman_urdu"
    elif roman_hits >= 1 and roman_ratio >= 0.10 and len(words) <= 12:
        lang = "roman_urdu"
    else:
        lang = "english"
    return {"language": lang, "urdu_script_chars": urdu_chars,
            "roman_urdu_hits": roman_hits, "words": len(words)}


# --- task type ---------------------------------------------------------------
_TYPE_RULES = [
    ("code", ["def ", "function", "bug", "traceback", "python", "javascript",
              "sql", "api endpoint", "refactor", "compile", "regex",
              "code", "script", "class ", "error in"]),
    ("math_reasoning", ["calculate", "probability", "equation", "prove",
                        "how many", "percentage", "interest", "logic puzzle",
                        "step by step", "reason about"]),
    ("translation", ["translate", "tarjuma", "translation", "ترجمہ",
                     "in urdu", "in english", "urdu mein", "english mein"]),
    ("summarization", ["summarize", "summarise", "summary", "tl;dr",
                       "shorten", "khulasa", "خلاصہ"]),
    ("extraction", ["extract", "classify", "label", "parse", "entities",
                    "sentiment", "categorize", "categorise"]),
    ("creative", ["write a story", "poem", "kahani", "story", "slogan",
                  "marketing copy", "شاعری", "کہانی"]),
    ("support", ["refund", "order status", "my account", "password reset",
                 "delivery", "complaint", "shikayat", "شکایت"]),
]
DEFAULT_TYPE = "qa_chat"


def classify_type(text: str) -> str:
    low = text.lower()
    best, best_hits = DEFAULT_TYPE, 0
    for name, keywords in _TYPE_RULES:
        hits = sum(1 for k in keywords if k in low)
        if hits > best_hits:
            best, best_hits = name, hits
    return best


# --- complexity --------------------------------------------------------------
def complexity_score(text: str) -> dict:
    """0..1 from length, structure, multi-step markers, code, numbers."""
    words = text.split()
    low = text.lower()
    score = 0.0
    reasons = []
    if len(words) > 120:
        score += 0.30; reasons.append(f"long prompt ({len(words)} words)")
    elif len(words) > 50:
        score += 0.18; reasons.append(f"medium prompt ({len(words)} words)")
    elif len(words) > 20:
        score += 0.08
    if "```" in text or text.count("\n") >= 4:
        score += 0.15; reasons.append("code/structured block")
    steps = sum(1 for m in ("first", "then", "finally", "step", "also",
                            "additionally", "compare", "analyse", "analyze",
                            "design", "architecture", "trade-off", "tradeoff")
                if m in low)
    if steps >= 3:
        score += 0.25; reasons.append(f"{steps} multi-step markers")
    elif steps >= 1:
        score += 0.10; reasons.append("multi-step marker")
    numbers = len(re.findall(r"\d+(?:\.\d+)?", text))
    if numbers >= 4:
        score += 0.12; reasons.append(f"{numbers} numeric values")
    if "?" in text and text.count("?") >= 2:
        score += 0.08; reasons.append("multiple questions")
    hard = sum(1 for m in ("prove", "optimise", "optimize", "debug",
                           "concurrency", "distributed", "security audit",
                           "legal", "diagnosis", "investment")
               if m in low)
    if hard:
        score += 0.15 * min(hard, 2); reasons.append("hard-domain terms")
    return {"complexity": round(min(1.0, score), 3), "reasons": reasons,
            "words": len(words)}


# --- risk --------------------------------------------------------------------
_RISK_RULES = [
    ("medical", ["diagnosis", "symptom", "medicine", "dosage", "doctor",
                 "bimari", "dawai", "بیماری", "دوا"]),
    ("legal", ["legal advice", "contract", "court", "lawsuit", "qanoon",
               "قانون", "عدالت"]),
    ("financial", ["investment", "loan", "tax return", "stock", "shares",
                   "sarmaya", "سرمایہ", "قرض"]),
    ("safety", ["share my password", "my otp", "otp and", "bank account",
                "cnic", "credit card", "personal data"]),
]
HIGH_RISK = {"medical", "legal", "financial", "safety"}


def assess_risk(text: str) -> dict:
    low = text.lower()
    hits = [name for name, kws in _RISK_RULES
            if any(k in low for k in kws)]
    level = "high" if hits else "normal"
    return {"risk_level": level, "risk_domains": hits}


def classify_prompt(text: str) -> dict:
    """Full auditable classification used by the router."""
    lang = detect_language(text)
    comp = complexity_score(text)
    risk = assess_risk(text)
    return {
        "task_type": classify_type(text),
        "language": lang["language"],
        "language_evidence": lang,
        "complexity": comp["complexity"],
        "complexity_reasons": comp["reasons"],
        "risk_level": risk["risk_level"],
        "risk_domains": risk["risk_domains"],
        "words": comp["words"],
    }
