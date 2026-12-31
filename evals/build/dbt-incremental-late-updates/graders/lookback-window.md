---
type: regex
pattern: 'dateadd|interval|-\s*3\b|lookback|days'
flags: i
target: {source: file, path: models/fct_orders.sql}
weight: 2
---
