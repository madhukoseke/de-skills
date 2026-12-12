---
type: regex
pattern: 'ON CONFLICT|DELETE FROM|MERGE INTO|TRUNCATE|replace'
flags: i
target: {source: file, path: dags/orders_load.py}
weight: 2
---
