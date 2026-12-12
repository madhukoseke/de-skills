---
type: regex
pattern: '\bds\b|data_interval_start|logical_date'
target: {source: file, path: dags/orders_load.py}
---
