# Incremental pipeline: REST API → PostgreSQL → Power BI (demo)

*[Versión en español](./README.md)*

## Context

Many businesses keep their data in a cloud system that can only be read through an API, and their reports depend on manual spreadsheet exports. This project shows the alternative: a **scheduled pipeline** that pulls only what changed since the last run, keeps the full history in PostgreSQL, and exposes a star schema ready for Power BI, with a run log and data-quality checks on every execution.

It also joins sales with the **official USD exchange rate from Argentina's Central Bank public API (BCRA)**, so the business can see growth in pesos and in dollars.

> **Based on real work:** for a healthcare company I built, with AI-assisted development, and run in production a 16-step pipeline that syncs the client's API into a layered PostgreSQL model feeding their Power BI report. This demo reproduces the architecture with a **mock API and synthetic data** (a fictional online store); the BCRA exchange rates are real.

## Architecture

```mermaid
flowchart LR
    A[Sales API<br/>paginated, token auth,<br/>rate limited] -->|changes since<br/>watermark only| P(pipeline.py)
    B[BCRA public API<br/>official USD rate] -->|missing dates| P
    P --> R[(raw<br/>append-only history<br/>+ run log + quality)]
    R --> S[(stg<br/>latest version per order<br/>daily rate incl. weekends)]
    S --> T[(rpt<br/>star schema)]
    T --> PBI[Power BI]
```

- **raw:** every snapshot of every order exactly as received, never deleted; a hash avoids duplicates. Run log and quality results per load.
- **stg:** latest version of each order; weekends and holidays get the previous business day's rate.
- **rpt:** `fact_ventas`, `dim_fecha` and a monthly summary, amounts in ARS and USD.

## What the pipeline does

1. Connects to PostgreSQL and creates schemas and tables if missing.
2. Opens a run-log record.
3. Computes the **watermark** (last update loaded, with a 1-hour overlap for safety).
4. Downloads only orders changed since then, page by page, with **retries** on HTTP 429, 5xx and network errors (honours `Retry-After`).
5. Stores each order in `raw`; identical snapshots are skipped.
6. Fetches missing BCRA rates; if the BCRA is down, the run continues and logs a warning.
7. Rebuilds the `stg` and `rpt` views.
8. Runs **data-quality checks**: invalid amounts, duplicated orders, days without a rate, sales without a USD amount.
9. Closes the run with its status.

## Demo results

`ejecutar_demo.py` runs two loads: the API "as of Oct 15" and then "as of Nov 30".

| Load | Since | Orders received | New snapshots | BCRA rates | Retries | Status |
|---|---|---|---|---|---|---|
| 1 | full load | 7,520 | 7,520 | 38 | 1 (HTTP 429) | OK |
| 2 | Oct 15 22:59 | 9,769 | 9,755 (14 skipped by the overlap) | 28 | 1 (HTTP 429) | OK |

The second load brings new orders and old ones whose status changed (pending → paid → refunded): `stg` keeps the latest version and `raw` keeps the whole history. Sep–Nov 2026: 14,289 paid orders, ARS 986 million, USD 642,524 (synthetic sales, real exchange rates).

![Pipeline run](./Capturas/Ejecucion_pipeline.png)

## How to run it

```bash
pip install -r requirements.txt
# 1. Create an empty PostgreSQL database (e.g. demo_pipeline)
# 2. Copy .env.example to .env and fill in the connection
python ejecutar_demo.py          # full demo: mock API + two loads
```

## Power BI report

`powerbi/Ventas_pipeline.pbip` is a **Power BI project** (TMDL semantic model + PBIR report, plain text and versioned in Git) on top of the `rpt` layer: star schema, 9 DAX measures and two pages (sales in ARS and USD; data quality and run log). How to open it and the DAX measures: [`powerbi/Guia_Power_BI.md`](./powerbi/Guia_Power_BI.md) (in Spanish).

![Sales in pesos and dollars](./Capturas/Tablero_PowerBI_ventas.png)

![Data quality and run log](./Capturas/Tablero_PowerBI_calidad.png)

## Tech stack

`Python (requests, psycopg2), AI-assisted development (Claude Code)` · `PostgreSQL (JSONB, DISTINCT ON, LATERAL, generate_series)` · `REST APIs` · `Incremental loading` · `Star schema` · `Power BI / DAX`
