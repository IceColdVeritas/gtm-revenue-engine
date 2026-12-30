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
