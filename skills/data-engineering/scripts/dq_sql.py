#!/usr/bin/env python3
"""Print dialect-correct data-quality SQL: profile, duplicates, freshness, volume, reconcile.

Generates SQL text only — it never connects to a database. Review the query, then run it
yourself. Identifiers and predicates are trusted SQL fragments. Check them before use.

Dialects: bigquery, snowflake, redshift, postgres, databricks, spark, trino, athena, duckdb.

Examples:
  dq_sql.py profile    --dialect snowflake --table analytics.orders --columns order_id,amount,status
  dq_sql.py duplicates --dialect bigquery  --table analytics.orders --key order_id
  dq_sql.py freshness  --dialect redshift  --table analytics.orders --ts loaded_at
  dq_sql.py volume     --dialect postgres  --table analytics.orders --ts created_at --days 28
  dq_sql.py reconcile  --dialect bigquery  --source legacy.orders --target analytics.orders \\
                       --key order_id --columns status,amount --group-by order_date
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional

DIALECTS = ("bigquery", "snowflake", "redshift", "postgres", "databricks", "spark", "trino", "athena", "duckdb")
FAMILY = {"databricks": "spark", "athena": "trino"}

NOW = {"bigquery": "CURRENT_TIMESTAMP()", "snowflake": "CURRENT_TIMESTAMP()", "redshift": "GETDATE()",
       "postgres": "now()", "spark": "current_timestamp()", "trino": "current_timestamp", "duckdb": "now()"}
FLOAT_TYPE = {"bigquery": "FLOAT64", "snowflake": "FLOAT", "redshift": "DOUBLE PRECISION",
              "postgres": "DOUBLE PRECISION", "spark": "DOUBLE", "trino": "DOUBLE", "duckdb": "DOUBLE"}


def family(dialect: str) -> str:
    return FAMILY.get(dialect, dialect)


def minutes_since_max(dialect: str, ts: str) -> str:
    d = family(dialect)
    return {
        "bigquery": f"TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), MAX({ts}), MINUTE)",
        "snowflake": f"DATEDIFF('minute', MAX({ts}), CURRENT_TIMESTAMP())",
        "redshift": f"DATEDIFF(minute, MAX({ts}), GETDATE())",
        "postgres": f"EXTRACT(EPOCH FROM (now() - MAX({ts}))) / 60",
        "spark": f"timestampdiff(MINUTE, MAX({ts}), current_timestamp())",
        "trino": f"date_diff('minute', MAX({ts}), current_timestamp)",
        "duckdb": f"date_diff('minute', MAX({ts}), now())",
    }[d]


def since_days(dialect: str, column: str, days: int, is_date: bool) -> str:
    d = family(dialect)
    if is_date:
        bound = {
            "bigquery": f"DATE_SUB(CURRENT_DATE(), INTERVAL {days} DAY)",
            "snowflake": f"DATEADD(day, -{days}, CURRENT_DATE())",
            "redshift": f"DATEADD(day, -{days}, CURRENT_DATE)",
            "postgres": f"CURRENT_DATE - {days}",
            "spark": f"date_sub(current_date(), {days})",
            "trino": f"current_date - INTERVAL '{days}' DAY",
            "duckdb": f"current_date - INTERVAL {days} DAY",
        }[d]
    else:
        bound = {
            "bigquery": f"TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {days} DAY)",
            "snowflake": f"DATEADD(day, -{days}, CURRENT_TIMESTAMP())",
            "redshift": f"DATEADD(day, -{days}, GETDATE())",
            "postgres": f"now() - INTERVAL '{days} days'",
            "spark": f"current_timestamp() - INTERVAL {days} DAYS",
            "trino": f"current_timestamp - INTERVAL '{days}' DAY",
            "duckdb": f"now() - INTERVAL {days} DAY",
        }[d]
    return f"{column} >= {bound}"


def approx_distinct(dialect: str, column: str) -> str:
    d = family(dialect)
    return {
        "bigquery": f"APPROX_COUNT_DISTINCT({column})",
        "snowflake": f"APPROX_COUNT_DISTINCT({column})",
        "redshift": f"APPROXIMATE COUNT(DISTINCT {column})",
        "postgres": f"COUNT(DISTINCT {column})",
        "spark": f"approx_count_distinct({column})",
        "trino": f"approx_distinct({column})",
        "duckdb": f"approx_count_distinct({column})",
    }[d]


def where(clauses: list[str]) -> str:
    clauses = [c for c in clauses if c]
    return ("WHERE " + "\n  AND ".join(clauses)) if clauses else ""


def split(value: Optional[str]) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def sql_profile(args: argparse.Namespace) -> str:
    columns = split(args.columns)
    if not columns:
        raise SystemExit("error: --columns is required for profile")
    lines = ["SELECT", "  COUNT(*) AS row_count"]
    for c in columns:
        distinct = approx_distinct(args.dialect, c) if args.approx else f"COUNT(DISTINCT {c})"
        lines.append(f"  , SUM(CASE WHEN {c} IS NULL THEN 1 ELSE 0 END) AS {safe(c)}__nulls")
        lines.append(f"  , {distinct} AS {safe(c)}__distinct")
        lines.append(f"  , MIN({c}) AS {safe(c)}__min")
        lines.append(f"  , MAX({c}) AS {safe(c)}__max")
    lines.append(f"FROM {args.table}")
    w = where([args.where])
    return "\n".join(lines) + (f"\n{w}" if w else "") + ";\n"


def sql_duplicates(args: argparse.Namespace) -> str:
    keys = split(args.key)
    if not keys:
        raise SystemExit("error: --key is required for duplicates")
    key_list = ", ".join(keys)
    w = where([args.where])
    filter_line = f"\n  {w}" if w else ""
    return (
        f"-- Keys appearing more than once at the declared grain ({key_list})\n"
        f"SELECT {key_list}, COUNT(*) AS copies\n"
        f"FROM {args.table}{filter_line}\n"
        f"GROUP BY {key_list}\n"
        f"HAVING COUNT(*) > 1\n"
        f"ORDER BY copies DESC\n"
        f"LIMIT {args.limit};\n\n"
        "-- Summary: count composite and nullable keys without text conversion.\n"
        "SELECT COALESCE(SUM(copies), 0) AS total_rows, COUNT(*) AS distinct_keys,\n"
        "       COALESCE(SUM(copies - 1), 0) AS surplus_rows\n"
        f"FROM (SELECT {key_list}, COUNT(*) AS copies FROM {args.table}{filter_line}\n"
        f"      GROUP BY {key_list}) key_counts;\n"
    )


def sql_freshness(args: argparse.Namespace) -> str:
    if not args.ts:
        raise SystemExit("error: --ts is required for freshness")
    w = where([args.where])
    return (
        "-- Freshness: newest timestamp and minutes behind now.\n"
        "-- For timestamps without a time zone, the result depends on the session time zone.\n"
        f"SELECT MAX({args.ts}) AS latest, {minutes_since_max(args.dialect, args.ts)} AS minutes_behind\n"
        f"FROM {args.table}" + (f"\n{w}" if w else "") + ";\n"
    )


def sql_volume(args: argparse.Namespace) -> str:
    if not (args.ts or args.date_col):
        raise SystemExit("error: --ts or --date-col is required for volume")
    d = family(args.dialect)
    day_expr = args.date_col or f"CAST({args.ts} AS DATE)"
    if args.date_col:
        bound = since_days(args.dialect, args.date_col, args.days, is_date=True)
    else:
        bound = since_days(args.dialect, args.ts, args.days, is_date=False)
    window = "OVER (ORDER BY day ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING)"
    return (
        "-- Daily volume with the trailing 7-day average; a ratio far from 1 is an anomaly to investigate.\n"
        "WITH daily AS (\n"
        f"  SELECT {day_expr} AS day, COUNT(*) AS row_count\n"
        f"  FROM {args.table}\n"
        f"  {where([bound, args.where])}\n"
        "  GROUP BY 1\n"
        ")\n"
        "SELECT day, row_count,\n"
        f"  AVG(CAST(row_count AS {FLOAT_TYPE[d]})) {window} AS trailing_7d_avg,\n"
        f"  CAST(row_count AS {FLOAT_TYPE[d]}) / NULLIF(AVG(CAST(row_count AS {FLOAT_TYPE[d]})) {window}, 0) "
        "AS ratio_to_trailing\n"
        "FROM daily\n"
        "ORDER BY day;\n"
    )


def sql_reconcile(args: argparse.Namespace) -> str:
    if not (args.source and args.target):
        raise SystemExit("error: --source and --target are required for reconcile")
    keys, columns, sums = split(args.key), split(args.columns), split(args.sum_columns)
    target_dialect = args.target_dialect or args.dialect
    group = args.group_by
    # Scope every source read before aggregation, windowing or sampling.
    scope = f"\nWHERE ({args.where})" if args.where else ""
    out = []
    for table, dialect in ((args.source, args.dialect), (args.target, target_dialect)):
        select = [f"{group} AS grp" if group else "'all' AS grp", "COUNT(*) AS row_count"]
        select.extend(f"SUM({c}) AS sum_{safe(c)}" for c in sums)
        if len(keys) == 1:
            select.append(f"COUNT(DISTINCT {keys[0]}) AS distinct_keys")
        suffix = "\nGROUP BY 1\nORDER BY 1" if group else ""
        out.append(f"-- Compare totals and missing groups ({dialect}).\n"
                   f"SELECT {', '.join(select)}\nFROM {table}{scope}{suffix};")
    if not keys:
        return "\n\n".join(out) + "\n"

    key_list = ", ".join(keys)
    null_key = " OR ".join(f"{k} IS NULL" for k in keys)
    for table in (args.source, args.target):
        out.append("-- Resolve null and duplicate keys before interpreting differences.\n"
                   f"SELECT {key_list}, COUNT(*) AS copies FROM {table}{scope}\n"
                   f"GROUP BY {key_list}\nHAVING COUNT(*) > 1 OR {null_key}\nLIMIT {args.limit};")
    if target_dialect != args.dialect:
        out.append("-- Native values are not comparable across engines by SQL join. "
                   "Compare group coverage, exact totals and key exceptions independently.")
        return "\n\n".join(out) + "\n"

    compare = list(dict.fromkeys(c for c in columns + sums + [group] if c and c not in keys))
    fields = ", ".join(keys + compare)
    valid = " AND ".join(f"{k} IS NOT NULL" for k in keys)

    def counted_rows(table: str) -> str:
        return (f"SELECT {fields}, de_copies FROM (\n"
                f"    SELECT {fields}, COUNT(*) OVER (PARTITION BY {key_list}) AS de_copies\n"
                f"    FROM {table}{scope}\n"
                f"  ) keyed WHERE {valid}")

    join = " AND ".join(f"s.{k} = t.{k}" for k in keys)
    key_out = ", ".join(f"s.{k} AS source_{safe(k)}, t.{k} AS target_{safe(k)}" for k in keys)
    differences = ["s.de_copies IS NULL", "t.de_copies IS NULL"]
    differences.extend(
        f"(s.{c} <> t.{c} OR (s.{c} IS NULL AND t.{c} IS NOT NULL) "
        f"OR (t.{c} IS NULL AND s.{c} IS NOT NULL))" for c in compare)
    out.append("-- Same database only. Treat this sample as inconclusive if either key check failed.\n"
               f"WITH s AS (\n  {counted_rows(args.source)}\n), t AS (\n  {counted_rows(args.target)}\n)\n"
               f"SELECT {key_out},\n"
               "  CASE WHEN s.de_copies IS NULL THEN 'missing_in_source'\n"
               "       WHEN t.de_copies IS NULL THEN 'missing_in_target'\n"
               "       ELSE 'values_differ' END AS issue\n"
               f"FROM s FULL OUTER JOIN t ON {join}\n"
               "WHERE COALESCE(s.de_copies, 1) = 1 AND COALESCE(t.de_copies, 1) = 1\n"
               f"  AND ({' OR '.join(differences)})\nLIMIT {args.limit};")
    return "\n\n".join(out) + "\n"


def safe(name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in name.split(".")[-1])


COMMANDS = {"profile": sql_profile, "duplicates": sql_duplicates, "freshness": sql_freshness,
            "volume": sql_volume, "reconcile": sql_reconcile}


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=sorted(COMMANDS))
    parser.add_argument("--dialect", choices=DIALECTS, required=True)
    parser.add_argument("--table", help="Table for profile, duplicates, freshness, volume")
    parser.add_argument("--columns", help="Comma-separated columns")
    parser.add_argument("--key", help="Comma-separated key columns (the declared grain)")
    parser.add_argument("--ts", help="Timestamp column")
    parser.add_argument("--date-col", help="Date (partition) column to group and filter on")
    parser.add_argument("--days", type=int, default=28, help="Lookback for volume (default 28)")
    parser.add_argument("--where", help="Extra filter, e.g. a partition range, to limit cost")
    parser.add_argument("--approx", action="store_true", help="Use approximate distinct counts where available")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--source", help="Reconcile: source table")
    parser.add_argument("--target", help="Reconcile: target table")
    parser.add_argument("--target-dialect", choices=DIALECTS, help="Reconcile: target dialect if different")
    parser.add_argument("--group-by", help="Reconcile: grouping column, usually a business date")
    parser.add_argument("--sum-columns", help="Reconcile: comma-separated numeric columns to sum per group")
    args = parser.parse_args(argv)
    if args.command != "reconcile" and not args.table:
        parser.error("--table is required")
    if args.limit < 1 or (args.where is not None and not args.where.strip()):
        parser.error("provide a positive limit and a nonempty filter")
    return args


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    sys.stdout.write(COMMANDS[args.command](args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
