# RouteWise AI — LLM cost-quality router (Urdu-aware)

RouteWise AI sits in front of your LLM calls and sends each prompt to
the cheapest model tier that can actually handle it: easy English chat
to the cheap tier, hard code/math and Urdu/Roman-Urdu work to stronger
tiers, and medical/legal/financial/safety prompts **always** to premium
with a human-review flag. Every decision carries human-readable reasons,
and the whole policy is evaluated against always-premium and
always-cheap baselines on a seeded synthetic workload — cost saved,
quality retained, latency, budget violations, and escalation coverage
measured, not asserted.

> **Honest data statement.** The workload is **synthetic and seeded**
> (600 generated requests; no real user prompt). Tier cost, latency, and
> capability parameters in `routewise/tiers.py` are **published
> assumptions** in the shape of real 2026 API pricing — no vendor model
> is named or benchmarked. Numbers below are simulation results under
> those assumptions; replace the tier table with your providers' real
> prices and your own eval scores and the same harness re-measures
> everything.

## Problem

Teams typically pick one model for everything. Always-premium burns
budget on "what is the capital of France?" and still breaches a daily
budget; always-cheap collapses exactly where it hurts — hard reasoning
and non-English users. In this simulation always-cheap mean quality on
Roman Urdu is 0.497 vs 0.683 on English: the users least able to absorb
bad answers get the worst ones, silently. A router has to classify
type/complexity/risk/language, price in each tier's real strengths,
respect budget and latency limits, and prove the trade-off with
baselines — not vibes.

## Method

1. **Classify** (transparent rules, `routewise/classify.py`): task type
   (qa/code/math/translation/summarization/extraction/creative/support),
   complexity (length, structure, multi-step markers, numerics),
   risk domain (medical/legal/financial/safety), and language —
   English, Urdu script, Roman Urdu, or mixed. Roman Urdu gets its own
   lexicon; bare "password reset" support is *not* high-risk, sharing
   an OTP is.
2. **Estimate difficulty** from type + complexity (calibrated mapping —
   short prompts can still be hard, especially code/math).
3. **Route** (`routewise/router.py`): high-risk → premium + human
   review, budget rules never apply. Otherwise the cheapest tier whose
   predicted quality meets the per-type quality bar (raised for
   non-English, where cheap tiers lose quality first), inside the
   latency SLO and context limit. Budget-pressure tracking lowers the
   bar by a stated step for normal-risk work only when spend runs ahead
   of pace; per-request cost-cap breaches step down where allowed and
   are flagged, never hidden.
4. **Explain**: every decision lists classification, rejected tiers with
   predicted quality vs bar, escalation/cap/budget notes.

## Architecture

```mermaid
flowchart LR
    A[Prompt] --> B[Classify: type, complexity, risk, language]
    B --> C{High risk?}
    C -->|yes| D[Premium + human review]
    C -->|no| E[Cheapest tier meeting quality bar, SLO, budget]
    E --> F[Decision + reasons]
    G[Synthetic workload 600 requests] --> B
    F --> H[vs always-premium / cheap / standard: cost, quality, latency]
```

## Screenshots (real run output)

![Cost vs quality by strategy](outputs/strategy_chart.png)

![Routing distribution](outputs/distribution_chart.png)

![Quality by language](outputs/language_chart.png)

![CLI demo output](outputs/cli_output.png)

## Measured results (synthetic workload, seed 20261224)

600 requests (373 English, 131 Roman Urdu, 96 Urdu script; 36
high-risk), daily budget $1.50, per-request cap $0.01, success =
realised quality ≥ 0.75. Same paired noise across strategies.

| Strategy | Cost USD | Mean quality | Success | p50 ms | p95 ms | Budget violations |
|---|---|---|---|---|---|---|
| **RouteWise** | **1.18** | **0.825** | **86.7%** | 2655 | 7326 | **0** |
| always premium | 2.77 | 0.877 | 95.7% | 4476 | 9036 | 1 (over by $1.27) |
| always standard | 0.55 | 0.823 | 79.5% | 2594 | 5234 | 0 |
| always cheap | 0.08 | 0.615 | 29.5% | 1404 | 2844 | 0 |

Headline trade-off, stated plainly:

- **57.3% cost saved vs always-premium** ($1.18 vs $2.77), **94.0% of
  premium mean quality retained**, success 86.7% vs 95.7%. Routing is
  a frontier trade, not magic: the remaining quality gap is published,
  and the quality bars are knobs to move along it.
- vs always-standard: similar mean quality (0.825 vs 0.823) but
  **+7.2 points success rate** (86.7% vs 79.5%) — RouteWise spends
  premium exactly where standard would fail (hard + high-risk + Urdu)
  and cheap where standard is overkill.
- vs always-cheap: quality 0.825 vs 0.615, success 86.7% vs 29.5%.
- Routing distribution: cheap 97, standard 348, premium 155.
  Escalations 116, human-review 36, per-request cap breaches flagged 4.
- **High-risk premium coverage 36/36 (100%)**, budget respected (0
  violations) where always-premium breaches it.
- Per-language quality (RouteWise vs always-cheap): English 0.839 vs
  0.683, **Roman Urdu 0.809 vs 0.497**, Urdu script 0.793 vs 0.510.
  The router sends zero Roman-Urdu/Urdu-script requests to the cheap
  tier — that is the language-equity point, measured.
- Classifier accuracy vs hidden ground truth: language 1.000, risk
  1.000, task type 0.955 on this synthetic workload.

## Run it

Windows (PowerShell):

```powershell
git clone https://github.com/AhmadFarazKha/routewise-ai
cd routewise-ai
py -m pip install -r requirements.txt
py scripts\run_demo.py
py -m routewise route "Mujhe batao ke barish kyun hoti hai, asaan alfaaz mein samjhao."
py tests\run_tests.py
```

Linux / macOS:

```bash
git clone https://github.com/AhmadFarazKha/routewise-ai
cd routewise-ai
python3 -m pip install -r requirements.txt
python3 scripts/run_demo.py
python3 -m routewise route "Mujhe batao ke barish kyun hoti hai, asaan alfaaz mein samjhao."
python3 tests/run_tests.py
```

`run_demo.py` regenerates everything in `outputs/` (`measured.json`,
`report.json`, `report.md`, `report.html`, three charts,
`cli_output.png`). Pure Python stdlib + Pillow for charts; no API keys.
41 tests, also runnable under pytest.

## Limitations (stated, not hidden)

- Tier capability/cost/latency are assumptions, and realised quality is
  simulated from the same capability model the router predicts with
  (plus noise and hidden true difficulty). Real deployment must
  calibrate predicted quality against logged outcomes / human evals —
  the harness is built for exactly that replacement.
- Keyword classification will miss paraphrased risk and novel task
  types; risk recall matters more than precision here, so the lexicon
  errs toward escalation and should be paired with a learned
  classifier in production.
- No cascade/retry-on-low-confidence, caching, or prompt compression
  yet — all three move the frontier further (roadmap).
- Latency/cost are estimates from stated parameters, not measured API
  timings.

## Roadmap

- Cascade mode: cheap first, verifier scores the answer, escalate only
  on low confidence — measured against this router as baseline.
- Online calibration: predicted vs realised quality per tier/type/
  language from production logs, bars auto-adjusted.
- Semantic cache + prompt compression as pre-routing stages.
- Provider adapters (real prices/latencies) behind the same tier table.

## Author

**Ahmad Faraz Khan** — Senior Full-Stack AI Engineer, Islamabad,
Pakistan. Open to AI Engineer / LLM Engineer / ML Engineer roles —
remote worldwide, and in Islamabad, Rawalpindi and across Pakistan.

## License

MIT. Synthetic workload only; no real user prompt is included.
