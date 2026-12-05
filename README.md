# Strompreis-Radar

English · [Deutsch](README.de.md)

An end-to-end data pipeline that tells a company when electricity in Germany is cheapest, and how much it saves by moving flexible work to those hours.

Every day at 14:00, it downloads German electricity market data, cleans and models it in Databricks with dbt, and serves the answer two ways: a Power BI report for people and a FastAPI service for other programs.

![Power BI Overview page](docs/overview.png)

---

## Who it's for

**User:** an energy manager in a company with flexible electricity use, for example a machine that must run 4 hours a day but not at fixed times, or a fleet of electric vehicles that can charge at any time of day.

**Their question:** *"Which hours tomorrow are cheapest, and is it worth planning around them?"*

**The decision it supports:** move flexible work out of fixed hours (08:00–12:00) into the cheapest hours of each day.

| | Product brief |
|---|---|
| **Problem** | German day-ahead prices change every hour. They can be negative on a sunny Sunday and very high on a winter evening. Fixed schedules ignore this. |
| **MVP** | One number per day: € saved by running 4 hours in the cheapest hours instead of 08:00–12:00. Then the cheapest hours for tomorrow as an API. |
| **Success** | The savings in Power BI match my SQL model to the euro, and the API answer matches my own SQL query. |
| **Left out on purpose** | Grid fees and taxes (the market price already answers the question), streaming (prices change once a day), the ML forecast in the API (it's ~40 €/MWh off, so a program shouldn't trust it yet), and the rule that the 4 hours must be in a row. |

## Results

| Question | Answer |
|---|---|
| How much does a 1 MW machine save by running in the 4 cheapest hours of each day instead of 08:00–12:00? | **≈ 500,000 € over 2018–2026**, about 62,000 € a year (market price only, without grid fees and taxes) |
| Is the saving growing? | **Yes: since 2024 it is about 50 % of those power costs** (2022: 36 %), because more solar makes midday prices fall |
| Which hours of the week are cheapest, and which are most expensive? | **Weekend middays are cheapest, weekday evenings most expensive.** In 2025, Sunday 13:00 cost 14.59 €/MWh on average (over all Sundays), Tuesday 19:00 cost 159.32 €/MWh: **more than 10× more** |
| How good is a simple forecast ("same hour last week")? | **MAE 45.27 €/MWh.** This is the baseline |
| Can an ML model beat it? | **Yes: linear regression MAE 39.90 €/MWh (≈ 12 % better).** I tested 4 models in MLflow and all ended near 40. My clues are 7 days old, and the price depends on that day's weather, so better input data would help more than another model |

**About the savings:** 08:00–12:00 is my assumption for a typical fixed morning schedule. The 4 cheapest hours don't have to be in a row, so a machine that needs 4 hours without a break would save less.

**Why a forecast:** tomorrow's prices are already known after the day-ahead auction (about 12:45). For planning days 2–7, they aren't, so the model predicts them.

## Architecture

```mermaid
flowchart LR
    A[SMARD API<br/>Bundesnetzagentur] -->|Python| B[Local JSON files]
    B -->|Upload| C[Databricks Volume]
    C -->|Auto Loader| D[(Bronze<br/>raw data)]
    D -->|dbt| E[(Silver<br/>clean hourly data)]
    E -->|dbt| F[(Gold<br/>facts, dims, marts)]
    F --> G[Power BI report<br/>for people]
    F --> H[FastAPI in Docker<br/>for programs]
    F --> J[ML forecast<br/>scikit-learn + MLflow]

    I[Airflow<br/>daily 14:00] -.runs.-> B
    I -.runs.-> C
    I -.runs.-> D
    I -.runs.-> E
```

The daily Airflow run on 5 Dec 2026: 4 tasks in order, all green, 2 min 49 s in total.

![Airflow DAG strompreis_daily](docs/airflow_dag.png)

**Medallion layers:**
- **Bronze**: raw data, exactly as it came from the API
- **Silver**: clean, one row per series and hour, loaded with incremental MERGE (no duplicates)
- **Gold**: star schema (`fct_market_hour`, `dim_date`, `dim_hour`), a business mart (`mart_load_shift`) and ML feature tables

The dbt lineage graph: from the Bronze source (green) through Silver and Gold to the ML tables. The `assert_...` boxes are my own SQL tests.

![dbt lineage graph](docs/dbt_lineage.png)

## Tech stack

| Tool | What I use it for |
|---|---|
| **Python** | Download data from the SMARD API (with retries) and upload it to Databricks |
| **Databricks** (Free Edition) | Storage and compute: Unity Catalog, Volumes, Auto Loader, Delta tables, Change Data Feed |
| **dbt** | SQL transformations Bronze → Silver → Gold, 15+ data tests, seeds |
| **Airflow** (Astro CLI, Docker) | Runs the whole pipeline every day at 14:00, with retries |
| **Power BI** (PBIP) | 4-page report: overview, cheapest hours heatmap, renewables vs price, what-if savings |
| **scikit-learn + MLflow** | Price forecast models in a Databricks notebook; MLflow tracks every run and its MAE |
| **FastAPI + Docker** | `/cheapest-hours` API, packed in a small Docker image (4 packages) |
| **GitHub Actions** | CI on every push and pull request: `pytest` + build the Docker image and check that the API starts |

**Data:** 5 hourly series from [SMARD](https://www.smard.de) for Germany/Luxembourg: day-ahead price, solar, wind onshore, wind offshore and electricity consumption.

## The API

Another program asks with a web address and gets JSON back:

```text
GET /cheapest-hours?date=2026-12-06&hours=4

{"date": "2026-12-06",
 "hours": [{"hour": 4, "price_eur_mwh": 215.91},
           {"hour": 3, "price_eur_mwh": 215.97},
           {"hour": 5, "price_eur_mwh": 218.84},
           {"hour": 6, "price_eur_mwh": 223.04}]}
```

| Endpoint | Answer |
|---|---|
| `/health` | `{"status": "ok"}` |
| `/newest-date` | the newest date that has prices |
| `/cheapest-hours?date=...&hours=4` | the n cheapest hours of that day; **404** if the prices aren't published yet, **422** for wrong input (e.g. `hours=30`) |

The date goes into SQL as a parameter (no SQL injection). The Databricks token is passed only when the container starts, never built into the image.

## Problems I ran into

- **The source data changes afterwards.** SMARD corrects values (e.g. consumption) days later. My pipeline re-downloads the 2 newest weeks every run, dbt MERGEs them into Silver, and **Delta Change Data Feed** writes every real correction into a `value_corrections` audit table. Prices were never corrected: the auction result is final.
- **A pipeline that broke after 7 days.** My corrections model read the change log from a fixed version. After 7 days Delta deleted that log and the Airflow run failed. Fix: an incremental model that reads only the last 3 days.
- **A data gap found 3 layers later.** A missing week in the raw files only showed up as null values in my ML feature table. I traced it back to the source, re-downloaded the week and added a check query to catch this earlier.
- **dbt worked on Windows but failed in Docker.** dbt's parse cache, written on Windows, broke the Linux run inside Airflow. Fix: `--no-partial-parse` in the DAG.
- **No data leakage in the forecast.** I split train/test **by time** (train before 2026, test from 2026), not randomly, and a dbt test checks that all training data comes before the test data.
- **A percentage that exploded.** Negative prices on spring weekends made a daily "% saved" jump to −54 % and 6,271 %. Fix: add up first, then divide.

## Power BI report

| Page | What it shows |
|---|---|
| Overview | Average price and total € saved per year |
| Cheapest Hours | Heatmap of hour × weekday: green = cheap, red = expensive |
| Renewables vs Price | More solar and wind → lower prices (and the 2022 gas crisis) |
| What-if Savings | Sliders: machine size (MW) and flexible hours → € saved. With 1 MW and 4 hours, DAX gives the same total as the dbt mart |

![Cheapest Hours heatmap](docs/cheapest_hours.png)

![Renewables vs Price](docs/renewables_price.png)

![What-if Savings](docs/what_if_savings.png)

## Project structure

```
ingestion/     Python: download from SMARD + upload to Databricks
databricks/    setup.sql (catalog, schemas, volumes) + Auto Loader notebook
dbt/           dbt project: Silver and Gold models, tests, seeds
airflow/       Astro project: daily DAG (download → upload → Auto Loader → dbt build)
powerbi/       Power BI report as PBIP (text files, so it works with Git)
ml/            forecast model notebook (scikit-learn + MLflow)
api/           FastAPI service + Dockerfile
tests/         pytest tests for the ingestion code and the API
scripts/       helper scripts (e.g. create the German holidays seed)
```

## How to run it

1. **Databricks:** create a free account and run `databricks/setup.sql`.
2. **Secrets:** copy `.env.example` to `.env` and fill in your Databricks host, token and HTTP path.
3. **Python:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   pip install -r requirements.txt
   pytest                        # 3 tests
   ```
4. **Airflow:** add your Databricks details to `airflow/.env`, start Docker Desktop, then:
   ```bash
   cd airflow
   astro dev start               # UI on http://localhost:8080
   ```
5. **API in Docker:**
   ```bash
   docker build -t strompreis-api api
   docker run --rm -p 8000:8000 --env-file .env strompreis-api
   # open http://127.0.0.1:8000/docs
   ```
6. **Power BI:** open `powerbi/strompreis_radar.pbip` and refresh.

## What's next

- [x] Forecast data: features, time-based train/test split, baseline (MAE 45.27)
- [x] Price forecast model tracked with **MLflow** (linear regression, MAE 39.90)
- [x] **FastAPI** endpoint `/cheapest-hours` in **Docker**, built and checked in CI
- [ ] Better forecast clues: add SMARD's own solar/wind/consumption forecasts
- [ ] Run dbt in CI (GitHub secret + separate dev schema)
- [ ] Run Airflow and the API in the cloud instead of on my laptop

---

## About me

I'm Neslihan Oztas Ates, a data analyst in Ingolstadt moving into analytics engineering. My background is biochemistry and statistics. I started this project in October 2026 to learn dbt, Airflow and Docker on real German data, and built it one layer at a time: download, Bronze, Silver, Gold, tests, scheduling, the report, the forecast and the API.

Questions or feedback: [LinkedIn](https://www.linkedin.com/in/neslihanoztas/)
