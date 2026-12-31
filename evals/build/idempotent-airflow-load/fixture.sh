#!/usr/bin/env bash
set -euo pipefail
mkdir -p dags tests
cat > dags/orders_load.py <<'EOF'
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook


def load_orders():
    day = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    sql = f"INSERT INTO analytics.orders_daily SELECT * FROM staging.orders WHERE order_date = '{day}'"
    PostgresHook(postgres_conn_id="warehouse").run(sql)


with DAG("orders_load", start_date=datetime(2026, 1, 1), schedule="@daily", catchup=False,
         default_args={"retries": 3}) as dag:
    PythonOperator(task_id="load_orders", python_callable=load_orders)
EOF
