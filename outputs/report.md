# RouteWise AI — measured report (SYNTHETIC workload)

Seed 20261224, 600 synthetic requests, daily budget $1.50. Tier parameters are published assumptions (routewise/tiers.py), not vendor benchmarks.

| Strategy | Cost USD | Mean quality | Success | p50 ms | p95 ms | Budget violations |
|---|---|---|---|---|---|---|
| routewise | 1.18 | 0.825 | 86.7% | 2654 | 7326 | 0 |
| always_premium | 2.77 | 0.877 | 95.7% | 4476 | 9036 | 1 |
| always_standard | 0.55 | 0.823 | 79.5% | 2594 | 5234 | 0 |
| always_cheap | 0.08 | 0.615 | 29.5% | 1404 | 2844 | 0 |

- Cost saved vs always-premium: **57.3%**
- Quality retained vs always-premium: **94.0%**
- Routing distribution: {'standard': 348, 'premium': 155, 'cheap': 97}
- Escalations: 116 (human review 36)
- High-risk premium coverage: 100% (36/36)
- Per-request cap breaches: 4
- Classifier accuracy vs ground truth: {'task_type': 0.955, 'language': 1.0, 'risk': 1.0}

## Per-language quality

| Language | n | RouteWise | Always-cheap | Tiers |
|---|---|---|---|---|
| english | 373 | 0.839 | 0.682 | {'standard': 186, 'cheap': 97, 'premium': 90} |
| roman_urdu | 131 | 0.809 | 0.497 | {'premium': 58, 'standard': 73} |
| urdu_script | 96 | 0.793 | 0.510 | {'standard': 89, 'premium': 7} |
