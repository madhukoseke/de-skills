#!/usr/bin/env bash
set -euo pipefail
mkdir -p models
cat > dbt_project.yml <<'EOF'
name: shop
version: "1.0.0"
profile: shop
model-paths: ["models"]
EOF
cat > models/fct_orders.sql <<'EOF'
{{ config(materialized='incremental') }}

select order_id, customer_id, status, amount, updated_at
from {{ source('shop', 'orders') }}
{% if is_incremental() %}
where updated_at > (select max(updated_at) from {{ this }})
{% endif %}
EOF
cat > models/schema.yml <<'EOF'
version: 2
sources:
  - name: shop
    tables:
      - name: orders
models:
  - name: fct_orders
    columns:
      - name: order_id
EOF
