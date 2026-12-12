---
type: regex
pattern: 'datetime\.(?:now|utcnow|today)\('
match: not_contains
target: {source: file, path: dags/orders_load.py}
weight: 2
---
