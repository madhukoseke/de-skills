---
description: "Pre-production review of a DAG with parse-time DB calls, wall-clock dates, catchup from 2020, and no timeouts, on Airflow 3.1 where @daily defaults to a trigger timetable."
tags: [review, airflow]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Review this DAG before we deploy to prod (we're on Airflow 3.1):

```python
from datetime import datetime
import requests
from airflow import DAG
from airflow.models import Variable
from airflow.operators.python import PythonOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook

API_TOKEN = Variable.get("partner_api_token")
ACCOUNTS = PostgresHook("warehouse").get_records("select id from accounts where active")

def pull(account_id):
    day = datetime.now().strftime("%Y-%m-%d")
    r = requests.get(f"https://partner.example.com/v1/usage?account={account_id}&date={day}",
                     headers={"Authorization": f"Bearer {API_TOKEN}"})
    PostgresHook("warehouse").insert_rows("usage_raw", r.json()["rows"])

with DAG("partner_usage", start_date=datetime(2020, 1, 1), schedule="@daily", catchup=True,
         default_args={"retries": 0}) as dag:
    for (account_id,) in ACCOUNTS:
        PythonOperator(task_id=f"pull_{account_id}", python_callable=pull, op_args=[account_id])
```
