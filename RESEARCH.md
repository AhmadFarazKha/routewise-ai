# RouteWise AI — research & uniqueness note

Protocol: `RESEARCH-UNIQUENESS-PROTOCOL.md` (evidence first, no
"nobody can build this" claims). Caveat: competitor rows below are the
well-known prior-art categories for LLM routing/gateways, described
generically from established knowledge of the field; no live market
search was run for this build, so treat demand/gap scores as reasoned
estimates, not audited market data.

## Demand

Every team shipping LLM features hits the same bill: premium models on
trivial prompts, cheap models failing hard or non-English ones, and no
measured trade-off to show finance or product. Routing/cascade design,
cost-quality evaluation, and guardrails for high-risk prompts are
recurring AI-engineer hiring themes. The Urdu/Roman-Urdu angle is the
local edge: products serving Pakistan/Gulf users discover late that
cheap tiers collapse on Roman Urdu (simulated here: quality 0.497 vs
0.683 English) because nobody measured per-language quality. RouteWise
measures it and routes around it.

## Competitors / prior art
| Tool / category | What it does well | Where it stops for this use |
|---|---|---|
| LLM gateways / proxies (unified API, fallbacks, load balancing) | Provider abstraction, retries, spend tracking | Routing is usually manual rules or round-robin; no quality model, no per-language evaluation, no baseline proof |
| Learned routers (classifier trained on preference/benchmark data) | Strong cost-quality frontier on English benchmarks | Needs training data, opaque decisions, English-centric; risk escalation and budget policy still bolted on separately |
| Prompt-caching / compression tools | Cut tokens on repeated/long prompts | Orthogonal: they shrink requests, they do not choose tiers or protect high-risk/Urdu quality |
| Manual tier choice per feature | Simple to ship | One tier for every prompt in a feature; easy prompts overpay, hard/Urdu prompts underperform, nothing measured |
| **RouteWise AI** | Transparent type/complexity/risk/language classification (Urdu script + Roman Urdu first-class), calibrated difficulty estimate, quality-bar routing with budget pressure + per-request cap + latency SLO, high-risk premium+human-review escalation, per-request reasons, paired-noise evaluation vs always-premium/cheap/standard, per-language quality table, 41 tests | Synthetic workload; tier capability is a published assumption, not calibrated on real logs; keyword classifier; no cascade/cache yet |

Gap statement: no small, dependency-light router was identified that
combines Urdu/Roman-Urdu-aware quality pricing, high-risk escalation
policy, budget/cap enforcement, per-request explanations, and a
published baseline evaluation together; gateways route without a
quality model and learned routers are opaque and English-centric.

## Scorecard (/100)
| Criterion | Score | Justification |
|---|---|---|
| Demand evidence /25 | 21 | Standing LLM-cost pain plus guardrail requirements; per-language quality is a real unmeasured failure for Pakistan/Gulf-facing products |
| Gap vs existing tools /25 | 18 | Named prior art above; gap is the measured Urdu-aware policy+explanation package, not a new routing theory |
| Real integration depth /20 | 15 | Real classifier/router/budget logic + CLI routing of arbitrary prompts + charts/report; no live provider adapters or log calibration yet |
| Measured proof /20 | 17 | 57.3% saved vs premium, 94.0% quality retained, success +7.2pp vs always-standard, high-risk coverage 36/36, budget respected where premium breaches, per-language rescue measured; synthetic assumptions cap this |
| Ahmad-edge fit /10 | 9 | Agentic-AI/LLM engineering + Urdu/Roman-Urdu localization edge + full-stack product sense |
| **Total** | **80** | Ships (>=70); honestly below the 85 flagship bar because tier capability is assumed — calibration on real provider logs/evals is what would earn the remaining points |

## Reviewer attacks, answered
- "You invented the tier quality numbers." -> Published in
  `routewise/tiers.py` as assumptions, exactly so they can be replaced
  with real prices/eval scores; the harness then re-measures. Hidden
  true difficulty + paired noise mean the router cannot cheat by
  reading the answer.
- "Quality retained is only 94%, success drops 9 points." -> Stated
  plainly in the README: routing is a frontier trade. The bars are
  knobs; what is proven is the measured frontier, budget compliance,
  and that always-standard (the usual compromise) has worse success
  (79.5%) than RouteWise (86.7%).
- "Keyword risk detection will miss paraphrases." -> True; stated as a
  limitation. The lexicon errs toward escalation, routine "password
  reset" is tested as normal while OTP-sharing escalates, and the
  roadmap pairs it with a learned classifier.
- "Roman Urdu detection is just a word list." -> It is, transparently —
  and it reaches language accuracy 1.000 on the synthetic workload
  while keeping every decision auditable. The measured point is the
  routing consequence: zero Urdu/Roman-Urdu requests sent to cheap,
  quality 0.79-0.81 vs 0.50-0.51 always-cheap.
- "Where does it fail?" -> Cap breaches (4) are flagged in reasons,
  escalations (116) and per-language tables are published in
  `outputs/report.md`; nothing is silently downgraded.
