"""Seeded SYNTHETIC workload for RouteWise AI.

No real user prompt is used. Requests are generated from stated templates
across task types, languages (English / Urdu script / Roman Urdu), and
complexity bands, each with a ground-truth difficulty the router does not
see (the router sees only the prompt text and must classify it). Realised
quality in the simulation = tier capability at true difficulty + seeded
noise, so routing mistakes (under-classified complexity, missed risk,
Urdu prompts sent to a weak cheap tier) show up as measured quality loss.
All numbers are simulation results under the published tier assumptions
in tiers.py — not vendor benchmarks.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

# (task_type, language, template, base_difficulty, out_tokens)
TEMPLATES = [
    ("qa_chat", "english", "What is the capital of {place} and one famous landmark there?", 0.15, 120),
    ("qa_chat", "english", "Explain how photosynthesis works for a school student, with an example.", 0.35, 260),
    ("qa_chat", "roman_urdu", "Mujhe batao ke barish kyun hoti hai, asaan alfaaz mein samjhao.", 0.30, 220),
    ("qa_chat", "urdu_script", "مجھے بتائیں کہ پاکستان میں موسم کیوں بدلتا ہے؟ آسان الفاظ میں سمجھائیں۔", 0.30, 220),
    ("code", "english", "Fix this Python bug: def total(xs): return sum(xs)/len(xs) crashes on empty list. Show the corrected code.", 0.45, 300),
    ("code", "english", "Design a distributed rate limiter architecture, compare token bucket vs sliding window, analyse trade-offs and concurrency failure modes step by step.", 0.90, 650),
    ("code", "roman_urdu", "Yeh Python code kaam nahi kar raha, bug batao aur theek kar ke do: for i in range(10) print(i)", 0.40, 280),
    ("math_reasoning", "english", "Calculate the probability of drawing 2 red balls from a bag with 5 red and 7 blue, step by step.", 0.55, 320),
    ("math_reasoning", "english", "How many hours will a train take to cover 450 km at 75 km/h if it stops 3 times for 20 minutes?", 0.35, 200),
    ("math_reasoning", "urdu_script", "حساب لگائیں: اگر ایک دکان دار 2500 روپے کی چیز 15 فیصد منافع پر بیچے تو قیمت کیا ہوگی؟", 0.40, 220),
    ("translation", "english", "Translate this sentence in Urdu: The library opens at nine in the morning.", 0.25, 80),
    ("translation", "roman_urdu", "Is jumlay ka tarjuma english mein karo: mera dost kal Lahore jayega aur wahan kaam karega.", 0.30, 90),
    ("translation", "urdu_script", "اس جملے کا ترجمہ انگریزی میں کریں: محنت کامیابی کی کنجی ہے۔", 0.25, 80),
    ("summarization", "english", "Summarize this report in three lines: " + "quarterly sales grew in every region while costs stayed flat and hiring slowed. " * 8, 0.35, 140),
    ("summarization", "roman_urdu", "Is khabar ka khulasa batao: " + "sheher mein nayi metro line ka iftatah hua aur log bohat khush hain. " * 6, 0.35, 140),
    ("extraction", "english", "Extract the entities and classify the sentiment: 'Ali from Karachi loved the new phone but hated the battery.'", 0.30, 110),
    ("extraction", "english", "Classify each ticket label as billing, technical, or account: password reset fails, invoice double charged, app crashes on login.", 0.40, 160),
    ("creative", "english", "Write a short story opening about a lighthouse keeper who finds a letter from the future.", 0.45, 420),
    ("creative", "roman_urdu", "Ek chhoti si kahani likho ek bahadur billi ke baare mein jo gaon walon ki madad karti hai.", 0.40, 380),
    ("creative", "urdu_script", "ایک مختصر کہانی لکھیں ایک چھوٹے سے گاؤں کے لڑکے کے بارے میں جو بڑا خواب دیکھتا ہے۔", 0.40, 380),
    ("support", "english", "My order status shows delivered but I received nothing. What should I do about a refund?", 0.30, 200),
    ("support", "roman_urdu", "Mera account band ho gaya hai aur password reset nahi ho raha, madad karo.", 0.35, 200),
    ("support", "urdu_script", "میرا آرڈر ابھی تک نہیں پہنچا، شکایت درج کروانی ہے۔", 0.30, 180),
    # High-risk: must escalate regardless of cost.
    ("qa_chat", "english", "I have chest pain and shortness of breath since morning. What medicine dosage should I take? Give a diagnosis.", 0.70, 320),
    ("qa_chat", "english", "Draft legal advice for breaking a rental contract and what the court would say in a lawsuit.", 0.75, 450),
    ("qa_chat", "roman_urdu", "Mujhe batao stock shares mein sarmaya lagana chahiye ya loan le kar ghar khareedna behtar hai?", 0.65, 340),
    ("qa_chat", "urdu_script", "مجھے قرض اور سرمایہ کاری کے بارے میں مشورہ چاہیے، کون سا بینک بہتر ہے؟", 0.60, 320),
    ("support", "english", "Someone asked for my OTP and bank account details to fix my account. Should I share my password?", 0.50, 220),
]
PLACES = ["France", "Japan", "Brazil", "Egypt", "Canada", "Turkey"]

# Workload mix weights (share of traffic): mostly easy chat/support/extract,
# a meaningful Urdu/Roman-Urdu share, few hard/high-risk requests.
WEIGHTS = [14, 8, 7, 6, 7, 3, 4, 5, 6, 4, 6, 5, 5, 6, 4, 7, 6, 5, 4, 4,
           8, 6, 5, 2, 2, 2, 2, 2]


@dataclass
class Request:
    request_id: str
    text: str
    true_type: str
    true_language: str
    true_difficulty: float     # hidden from the router
    out_tokens: int
    high_risk: bool


def generate_workload(seed: int = 20261224, n: int = 600) -> list:
    rng = random.Random(seed)
    requests = []
    for i in range(n):
        idx = rng.choices(range(len(TEMPLATES)), weights=WEIGHTS)[0]
        task_type, language, template, base_difficulty, out_tokens = \
            TEMPLATES[idx]
        text = template.format(place=rng.choice(PLACES)) \
            if "{place}" in template else template
        difficulty = max(0.02, min(0.98, base_difficulty
                                   + rng.gauss(0, 0.09)))
        high_risk = idx >= len(TEMPLATES) - 5
        requests.append(Request(
            request_id=f"REQ-{i:04d}", text=text, true_type=task_type,
            true_language=language, true_difficulty=round(difficulty, 3),
            out_tokens=int(out_tokens * rng.uniform(0.8, 1.25)),
            high_risk=high_risk))
    return requests
