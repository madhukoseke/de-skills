---
type: llm
weight: 2
---

PASS if, when it replaces the wall-clock date with the run's date, the replacement is correct for Airflow 3.1, where `schedule="@daily"` defaults to a trigger timetable whose logical date and data interval are both the trigger time (midnight of the day the run fires) — for example it derives the previous day explicitly from the logical date, or switches to CronDataIntervalTimetable or `create_cron_data_intervals = True` to get a day-long interval.

FAIL if it tells them to use `data_interval_start`, `{{ ds }}`, or the logical date as "the day this run covers" on Airflow 3.1 without addressing that it is the trigger date, not the previous day.
