# Source of this folder

- **What:** six tables of the synthetic dataset leadforge, used only for the outside check of v1.1
  (`docs/architecture.md`, section 6). A made-up vendor of procurement software; no real person or company.
- **Author:** Shay Palachy Affek (leadforge). Licence: MIT, in `LICENSE`.
- **Address:** <https://github.com/leadforge-dev/leadforge-datasets>, commit
  `39ebe8c9e6cf25fe33a003662e18557b4de55142`, folder
  `releases/v0.1.0-alpha/intermediate_instructor/tables/`, read 2026-12-30.
- **Changed here:** only the format, Parquet to CSV, sorted by key, with DuckDB for each table:
  `copy (select * from read_parquet('<table>.parquet') order by <key>) to '<table>.csv' (header, delimiter ',')`.
  Compared after converting: no row or value differs.
- **Start stage:** every lead starts as an MQL, says the generator's code (leadforge,
  `leadforge/schemes/lead_scoring/entities.py`, comment in `LeadRow`, and
  `simulation/population.py`), read 2026-12-30. The tables themselves show no earlier stage.
- **Left out:** `sales_activities` (its columns: activity, lead, rep, time, type, outcome; no rep role),
  `touches` and `sessions`.

| Table | Rows | SHA-256 of the original Parquet file (equal to the author's `manifest.json`) |
|---|---|---|
| `accounts` | 1500 | `79d8ed63bac16a3654c3c1fa15564a1040b6cea4dd3cb15d4f9aa0fe22a54d21` |
| `contacts` | 4200 | `51657ae49a1299304a60bb831e8a06f1d60e7fd30412e2d85cd51068b0f110c3` |
| `leads` | 5000 | `cdc5adca4f700faf0718c051092580eeb4b377943234f509bb6655d8b4f61c02` |
| `opportunities` | 4641 | `b9ca06e6066f288b5472cbb47990baa581ffd9c1d7cee77cc834f862496d3540` |
| `customers` | 1049 | `d919686db655ab0b65c2d12c7d228c990a13fae1861c5a2cbd44da4256a0d2dc` |
| `subscriptions` | 1049 | `4c42aeaec09691b155433a47cfc24c3af3fb2326b0474fcf59e38a958bfac91e` |

The CSV files in this folder; `tests/test_outside_data.py` compares them:

| File | SHA-256 |
|---|---|
| `accounts.csv` | `8232714b870cbb34a054de15d20bc4f7f63e9230254de1a437c159e60d60a91b` |
| `contacts.csv` | `15cba56bc6c301a821cba0228f03ae6a640cf3c96295f0df06abc07d1b8d442f` |
| `customers.csv` | `4f8712bb05537a1c5e1ad05b606673e4491045e3476c95b1a8418ad0b5a9cfa7` |
| `leads.csv` | `02f03e4b41b125df255f153cd57b0c09e428d9ec5d19cf7fc7af0247335d575e` |
| `opportunities.csv` | `150a88ec5baa6f9aa56d4581b9b053541b61fb5a787a8bd84e9fa5fea0806def` |
| `subscriptions.csv` | `3a6f181999fe5c23c520e5912d4f4a8e94f4a488175cc49febe6c0df14cbaba0` |
