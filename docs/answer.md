# The answer

Two problems are planted in the generated data (`docs/architecture.md`, section 4.3). Their size
is set in [`config/engine.toml`](../config/engine.toml), section `[answer_key]`, and the acceptance
tests check that each is the largest gap in its table. The figures below are the committed marts
in [`dashboard/data/`](../dashboard/data/) (`cohort_month = all`: the mature months pooled). Codes:
the table in the root `README.md`.

## 1. A slow sales hand-off in Mid-market EMEA

Mid-market MQLs (marketing-qualified leads) in EMEA wait for their first touch by an SDR (sales
development rep). The SLA is 1 business day (H1).

| Mid-market | MQLs | Met the SLA | Median delay (business days) | MQL → SQL | Pipeline ARR per MQL |
|---|---|---|---|---|---|
| APAC | 843 | 79.2 % (668) | 1.0 | 74.1 % | $9,509 |
| **EMEA** | **910** | **10.1 % (92)** | **4.0** | **39.2 %** | **$5,351** |
| NA | 857 | 78.9 % (676) | 1.0 | 69.4 % | $9,282 |

Source: `handoffs.csv` (H1, dimension `segment_region`) and `funnel.csv` (C2). Pipeline ARR per
MQL = (open + won + lost ARR) ÷ MQLs; EMEA: 4,869,000 ÷ 910 = 5,351. Where to see it: the
Hand-offs page (breach flag set), then the Funnel page filtered to C2 by segment and region.

## 2. A leaky trial in paid social

Self-serve trials from paid social rarely buy, though the channel brings the most sign-ups.

| Channel | Trial sign-ups | Paid within 90 days | Trial → paid |
|---|---|---|---|
| **paid_social** | **2,207** | **292** | **13.2 %** |
| the other four with trials, pooled (`outbound` and `product` bring none) | 5,874 | 2,407 | 41.0 % |

Source: `funnel.csv` (step TP, dimension `channel`). Ratio: 13.2 % ÷ 41.0 % = 0.32, against the
configured one third. Paid social's 2,207 sign-ups are above the others' mean of 1,468.5
(5,874 ÷ 4). Where to see it: the Trial → paid page, next to steps C1 and C3.
