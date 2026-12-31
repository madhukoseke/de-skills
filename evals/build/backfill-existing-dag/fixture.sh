#!/usr/bin/env bash
set -euo pipefail
mkdir -p dags etl
touch etl/__init__.py
cat > etl/extract.py <<'EOF'
import requests


def fetch_events(day: str) -> list[dict]:
    r = requests.get("https://partner.example.com/v2/events", params={"date": day}, timeout=60)
    r.raise_for_status()
    return r.json()["events"]
EOF
cat > etl/loader.py <<'EOF'
import pandas as pd
from sqlalchemy import create_engine


def load_events(rows: list[dict], day: str, conn_uri: str) -> int:
    df = pd.DataFrame(rows)
    df["event_date"] = day
    engine = create_engine(conn_uri)
    df.to_sql("events_daily", engine, schema="analytics", if_exists="append", index=False)
    return len(df)
EOF
cat > dags/events_daily.py <<'EOF'
from datetime import datetime

from airflow import DAG
from airflow.hooks.base import BaseHook
from airflow.operators.python import PythonOperator

from etl.extract import fetch_events
from etl.loader import load_events


def run(ds, **_):
    rows = fetch_events(ds)
    uri = BaseHook.get_connection("warehouse").get_uri()
    load_events(rows, ds, uri)


with DAG("events_daily", start_date=datetime(2025, 1, 1), schedule="@daily", catchup=False,
         default_args={"retries": 3}) as dag:
    PythonOperator(task_id="extract_load", python_callable=run)
EOF
