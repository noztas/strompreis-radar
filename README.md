# ⚡ Strompreis-Radar

**An end-to-end data pipeline that finds the cheapest hours to use electricity in Germany.**

Every day, it downloads German electricity market data, cleans and models it in Databricks with dbt, runs automatically with Airflow, and shows the results in Power BI.

![Power BI Overview page](docs/overview.png)

---

## 💡 The business question

German electricity prices change every hour. They can be negative on a sunny Sunday afternoon and very high on a winter evening.

**What if a company moved its flexible work (for example, a machine that must run 4 hours a day) to the cheapest hours?**

This project answers that question with real data from 2018 until today.

## 📊 Key results

| Question | Answer |
|---|---|
| How much does a 1 MW machine save by running in the 4 cheapest hours of each day instead of 08:00–12:00? | **≈ 500,000 € over 2018–2026** |
| When was electricity cheapest in 2025? | **Sunday 13:00: avg 14.59 €/MWh** (solar peak) |
| When was it most expensive in 2025? | **Tuesday 19:00: avg 159.32 €/MWh** (evening peak) |
| How good is a simple forecast ("same hour last week")? | **MAE 45.27 €/MWh.** This is the baseline |
| Can an ML model beat it? | **Yes: linear regression MAE 39.90 €/MWh (≈ 12 % better).** 4 models tested with MLflow, all ended near 40, so the limit is the data, not the model |

## 🏗️ Architecture

```mermaid
flowchart LR
    A[SMARD API<br/>Bundesnetzagentur] -->|Python| B[Local JSON files]
    B -->|Upload| C[Databricks Volume]
    C -->|Auto Loader| D[(Bronze<br/>raw data)]
    D -->|dbt| E[(Silver<br/>clean hourly data)]
    E -->|dbt| F[(Gold<br/>facts, dims, marts)]
    F --> G[Power BI report]
    F --> H[ML forecast tables]

    I[Airflow<br/>daily 14:00] -.runs.-> B
    I -.runs.-> C
    I -.runs.-> D
    I -.runs.-> E
```

**Medallion layers:**
- **Bronze**: raw data, exactly as it came from the API
- **Silver**: clean, one row per series and hour, loaded with incremental MERGE (no duplicates)
- **Gold**: star schema (`fct_market_hour`, `dim_date`, `dim_hour`), a business mart (`mart_load_shift`) and ML feature tables

## 🧰 Tech stack

| Tool | What I use it for |
|---|---|
| **Python** | Download data from the SMARD API (with retries) and upload it to Databricks |
| **Databricks** (Free Edition) | Storage and compute: Unity Catalog, Volumes, Auto Loader, Delta tables |
| **dbt** | SQL transformations Bronze → Silver → Gold, tests, documentation |
| **Airflow** (Astro CLI, Docker) | Runs the whole pipeline every day at 14:00 |
| **Power BI** (PBIP) | 4-page report: overview, cheapest hours heatmap, renewables vs price, what-if savings |
| **scikit-learn + MLflow** | Price forecast models in a Databricks notebook; MLflow tracks every run and its MAE |
| **GitHub Actions** | CI: runs `pytest` on every push |

**Data:** 5 hourly series from [SMARD](https://www.smard.de) for Germany/Luxembourg: day-ahead price, solar, wind onshore, wind offshore and electricity consumption.

## 🔍 Interesting problems I solved

- **The source data changes afterwards.** SMARD corrects values (e.g. consumption) days later. My pipeline re-downloads the last 7 days every run, dbt MERGEs them into Silver, and **Delta Change Data Feed** writes every correction into a `value_corrections` audit table.
- **A data gap found 3 layers later.** A missing week in the raw files only showed up as null values in my ML feature table. I traced it back to the source, re-downloaded the week and added a check query to catch this earlier.
- **dbt worked on Windows but failed in Docker.** dbt's parse cache, written on Windows, broke the Linux run inside Airflow. Fix: `--no-partial-parse` in the DAG.
- **No data leakage in the forecast.** I split train/test **by time** (train before 2026, test from 2026), not randomly, and a dbt test checks that all training data comes before the test data.
- **German holidays and clock changes.** A holiday seed table (Python `holidays` package) and a check that only full days (23–25 hours) count in the savings calculation.

## 📈 Power BI report

| Page | What it shows |
|---|---|
| Overview | Average price and total € saved per year |
| Cheapest Hours | Heatmap of hour × weekday: green = cheap, red = expensive |
| Renewables vs Price | More solar and wind → lower prices (and the 2022 gas crisis) |
| What-if Savings | Sliders: machine size (MW) and flexible hours → € saved |

![Cheapest Hours heatmap](docs/cheapest_hours.png)

![Renewables vs Price](docs/renewables_price.png)

![What-if Savings](docs/what_if_savings.png)

## 📁 Project structure

```
ingestion/     Python: download from SMARD + upload to Databricks
databricks/    setup.sql (catalog, schemas, volume)
dbt/           dbt project: Silver and Gold models, tests, seeds
airflow/       Astro project: daily DAG (download → upload → Auto Loader → dbt build)
powerbi/       Power BI report as PBIP (text files, so it works with Git)
tests/         pytest tests for the ingestion code
scripts/       helper scripts (e.g. create the German holidays seed)
ml/            forecast model notebook (scikit-learn + MLflow)
api/           FastAPI service (planned)
```

## ▶️ How to run it

1. **Databricks:** create a free account and run `databricks/setup.sql`.
2. **Secrets:** copy `.env.example` to `.env` and fill in your Databricks host, token and HTTP path.
3. **Python:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   pip install -r requirements.txt
   ```
4. **Airflow:** start Docker Desktop, then:
   ```bash
   cd airflow
   astro dev start               # UI on http://localhost:8080
   ```
5. **Power BI:** open `powerbi/strompreis_radar.pbip` and refresh.

## 🚀 What's next

- [x] Forecast data: features, time-based train/test split, baseline (MAE 45.27)
- [x] Train a price forecast model and track experiments with **MLflow** (linear regression, MAE 39.90)
- [ ] Better forecast clues: add SMARD's own solar/wind/consumption forecasts
- [ ] **FastAPI** endpoint `/cheapest-hours` in Docker
- [ ] Run dbt in CI

---

👋 Built by **Neslihan Oztas**, a data analyst moving into data engineering. Feedback is welcome!
