import datetime
import os                                  

from databricks import sql                 
from dotenv import load_dotenv             
from fastapi import FastAPI, HTTPException, Query

load_dotenv()                              
app = FastAPI(title="Strompreis-Radar API")


def run_query(query, params=None):         # whole function
    with sql.connect(
        server_hostname=os.getenv("DATABRICKS_HOST").replace("https://", ""),
        http_path=os.getenv("DATABRICKS_HTTP_PATH"),
        access_token=os.getenv("DATABRICKS_TOKEN"),
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/newest-date")                   # whole endpoint
def newest_date():
    rows = run_query("""
        select max(date_day)
        from energy.gold.fct_market_hour
        where price_eur_mwh is not null
    """)
    return {"newest_date": str(rows[0][0])}

@app.get("/cheapest-hours")
def cheapest_hours(
    date: datetime.date,
    hours: int = Query(4, ge=1, le=24),
):
    rows = run_query(
        """
        select hour_of_day, price_eur_mwh
        from energy.gold.fct_market_hour
        where date_day = :day
          and price_eur_mwh is not null
        order by price_eur_mwh asc, ts_utc asc
        """,
        {"day": date},
    )

    if not rows:
        raise HTTPException(status_code=404, detail=f"No prices yet for {date}")

    cheapest = rows[:hours]
    return {
        "date": str(date),
        "hours": [{"hour": r[0], "price_eur_mwh": r[1]} for r in cheapest],
    }