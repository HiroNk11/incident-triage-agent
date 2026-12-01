# Offline benchmark — publication audit

Measured on 2026-12-01 with Python 3.11.9 on Windows. One repetition per incident and mode.

**Scripted oracle / pipeline verification only. These results do not measure LLM repair quality.**

| Mode | Runs | Public pass | Hidden pass | Overall success | Mean provider-interface calls | Actual tokens | Mean latency (s) | Total latency (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| agent | 5 | 5/5 | 5/5 | 5/5 | 5 | 0 | 2.595 | 12.977 |
| single_shot_baseline | 5 | 5/5 | 5/5 | 5/5 | 1 | 0 | 1.270 | 6.351 |

## Per-incident evidence

| Incident | Mode | Public Pass | Hidden Pass | Steps | Tokens | Cost USD | Latency (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01_item_quantities | agent | Yes | Yes | 5 | 0 | N/A | 4.350 |
| 01_item_quantities | baseline | Yes | Yes | 1 | 0 | N/A | 1.240 |
| 02_shipping_threshold | agent | Yes | Yes | 5 | 0 | N/A | 2.060 |
| 02_shipping_threshold | baseline | Yes | Yes | 1 | 0 | N/A | 1.242 |
| 03_refund_history | agent | Yes | Yes | 5 | 0 | N/A | 2.190 |
| 03_refund_history | baseline | Yes | Yes | 1 | 0 | N/A | 1.256 |
| 04_discount_rounding | agent | Yes | Yes | 5 | 0 | N/A | 2.154 |
| 04_discount_rounding | baseline | Yes | Yes | 1 | 0 | N/A | 1.306 |
| 05_invalid_state_transition | agent | Yes | Yes | 5 | 0 | N/A | 2.224 |
| 05_invalid_state_transition | baseline | Yes | Yes | 1 | 0 | N/A | 1.307 |

Latency includes local public/hidden grading and varies with the host. The first run includes cold-start effects. Provider-interface calls are scripted steps, not network requests. Actual external model requests: **0**. Monetary estimates are `N/A` because pricing is not configured; external API spend for this offline execution is zero.

The same reference repair is supplied to both modes. Equal pass rates are expected and must not be used to claim an agent advantage. Use repeated live trials to compare model performance.

Reproduce: `python -m benchmark.evaluate --offline --log-root logs/publication-audit`. Raw run logs remain ignored; this reviewed summary intentionally contains no credentials or local absolute paths.
