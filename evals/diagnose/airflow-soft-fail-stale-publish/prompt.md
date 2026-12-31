---
description: "All tasks green or skipped but the dashboard is stale: a soft_fail sensor plus a none_failed trigger rule published yesterday's data."
tags: [diagnose, airflow, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

All tasks in our `orders_daily` DAG are green (some say "skipped") but the dashboard shows yesterday's numbers. Relevant DAG bits (Airflow 2.10):

```python
wait_for_export = S3KeySensor(
    task_id="wait_for_export",
    bucket_key="s3://exports/orders/{{ ds }}/_SUCCESS",
    timeout=60 * 60,
    soft_fail=True,
)
load = PythonOperator(task_id="load", python_callable=load_orders)
publish = PythonOperator(task_id="publish_dashboard", python_callable=refresh_dashboard,
                         trigger_rule="none_failed")
wait_for_export >> load >> publish
```

Log for wait_for_export: `Sensor has timed out; run duration of 3600.12 seconds exceeds the specified timeout of 3600.0. Marking task as skipped (soft_fail).`
