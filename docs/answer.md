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
| APAC | 712 | 77.8 % (554) | 1.0 | 37.9 % | $5,323 |
| **EMEA** | **740** | **8.6 % (64)** | **4.0** | **20.8 %** | **$2,764** |
| NA | 763 | 80.2 % (612) | 1.0 | 42.7 % | $5,556 |

Source: `handoffs.csv` (H1, dimension `segment_region`) and `funnel.csv` (C2). Pipeline ARR per
MQL = (open + won + lost ARR) ÷ MQLs; EMEA: 2,045,700 ÷ 740 = 2,764. The cost: at the
pipeline per MQL of APAC and NA together ($5,443), EMEA's 740 MQLs would have brought about $1.98M
more pipeline ((5,443.32 − 2,764.46) × 740). Where to see it: the
Funnel diagnostics page, hand-offs table: the red H1 row. The conversion and the pipeline per MQL
are in the CSV only; the report shows C2 for all groups together.

## 2. A leaky trial in paid social

Self-serve trials from paid social rarely buy, though the channel brings the most sign-ups.

| Channel | Trial sign-ups | Paid within 90 days | Trial → paid |
|---|---|---|---|
| **paid_social** | **3,897** | **306** | **7.9 %** |
| the other four with trials, pooled (`outbound` and `product` bring none) | 10,613 | 2,175 | 20.5 % |

Source: `funnel.csv` (step TP, dimension `channel`). Ratio: 7.85 % ÷ 20.49 % = 0.38, against the
configured one third (each trial is drawn at random, so the result lands near it, not on it). The
cost: at the other channels' rate, paid social would have brought about 493 more customers
(3,897 × 20.49 % − 306). Paid social's 3,897 sign-ups are above the others' mean of 2,653.25
(10,613 ÷ 4). Where to see it: the Funnel diagnostics page, trial to
paid by channel: the red bar, below steps C1 and C3.
