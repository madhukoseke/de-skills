#!/usr/bin/env python3
"""Build the Spark configuration-key allowlist and the regex grader that enforces it.

The allowlist comes from official Apache Spark documentation (3.5 and the latest release) plus
the Delta Lake and Apache Iceberg Spark configuration pages. The generated grader fails a run
whose final answer names a Spark configuration key that appears in none of them — the
"never invent configuration parameters" rule turned into a deterministic check.

Usage:
  build_spark_allowlist.py --fetch                 # download docs, rebuild keys, regenerate graders
  build_spark_allowlist.py                         # regenerate graders from the committed key list
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVALS = HERE.parent
KEYS_FILE = HERE / "spark_config_keys.txt"
GRADER_NAME = "no-unknown-spark-config.md"

SPARK_PAGES = (
    "configuration", "sql-performance-tuning", "tuning", "monitoring", "web-ui", "job-scheduling",
    "running-on-yarn", "running-on-kubernetes", "security", "sql-migration-guide", "core-migration-guide",
    "sql-data-sources-parquet", "sql-data-sources-orc", "sql-data-sources-avro", "sql-data-sources-jdbc",
    "sql-data-sources-hive-tables", "sql-ref-ansi-compliance", "structured-streaming-kafka-integration",
    "structured-streaming-programming-guide", "streaming/apis-on-dataframes-and-datasets",
    "streaming/performance-tips", "streaming/additional-information",
)
SPARK_VERSIONS = ("latest", "3.5.6")
EXTRA_URLS = (
    "https://docs.delta.io/latest/delta-batch.html",
    "https://docs.delta.io/latest/delta-utility.html",
    "https://docs.delta.io/latest/optimizations-oss.html",
    "https://iceberg.apache.org/docs/latest/spark-configuration/",
)

# Namespaces whose keys must appear in the allowlist. API calls such as spark.read.table(...),
# spark.conf.set(...), or spark.catalog.listTables() sit in other namespaces and are ignored.
NAMESPACES_NEEDING_SEGMENTS = (
    "sql", "executor", "driver", "memory", "shuffle", "dynamicAllocation", "network", "eventLog", "io",
    "kryo", "kryoserializer", "task", "locality", "default", "storage", "scheduler", "python", "pyspark",
    "rdd", "broadcast", "reducer", "cleaner", "rpc", "yarn", "kubernetes", "streaming", "excludeOnFailure",
    "decommission", "checkpoint",
)
NAMESPACES_STANDALONE = ("speculation", "serializer", "files")
# Keys with user-chosen suffixes (catalog names, environment variables, labels, Hadoop pass-through).
DYNAMIC_PREFIXES = (
    "sql.catalog.", "hadoop.", "executorEnv.", "yarn.appMasterEnv.", "kubernetes.driverEnv.",
    "kubernetes.driver.label.", "kubernetes.executor.label.", "kubernetes.driver.annotation.",
    "kubernetes.executor.annotation.", "kubernetes.driver.secrets.", "kubernetes.executor.secrets.",
    "kubernetes.driver.secretKeyRef.", "kubernetes.executor.secretKeyRef.", "kubernetes.driver.volumes.",
    "kubernetes.executor.volumes.", "metrics.conf.", "sql.streaming.stateStore.rocksdb.",
)

KEY_PATTERN = re.compile(r"(?<![\w.])spark\.[A-Za-z][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*")


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "data-engineering-skill-evals"})
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - fixed https URLs
        return response.read().decode("utf-8", errors="ignore")


def extract_keys(text: str) -> set[str]:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    keys = set()
    for match in KEY_PATTERN.finditer(text):
        key = match.group(0).rstrip(".-_")
        namespace = key.split(".")[1]
        if namespace in NAMESPACES_NEEDING_SEGMENTS + NAMESPACES_STANDALONE + ("databricks",):
            keys.add(key)
    return keys


def collect_keys() -> set[str]:
    keys: set[str] = set()
    urls = [f"https://spark.apache.org/docs/{v}/{p}.html" for v in SPARK_VERSIONS for p in SPARK_PAGES]
    for url in list(urls) + list(EXTRA_URLS):
        try:
            found = extract_keys(fetch(url))
        except Exception as exc:  # pages move between releases; report and continue
            print(f"warning: {url}: {exc}", file=sys.stderr)
            continue
        print(f"{len(found):5d} keys  {url}", file=sys.stderr)
        keys |= found
    return keys


def build_pattern(keys: list[str]) -> str:
    def body(key: str) -> str:
        return re.escape(key[len("spark."):])

    allowed = "|".join(sorted({body(k) for k in keys}, key=len, reverse=True))
    prefixes = set()
    for key in keys:
        parts = key[len("spark."):].split(".")
        for i in range(1, len(parts)):
            prefixes.add(".".join(parts[:i]))
    prefix_alt = "|".join(sorted((re.escape(p) for p in prefixes), key=len, reverse=True))
    dynamic = "|".join(re.escape(p) for p in DYNAMIC_PREFIXES)
    needs = "|".join(NAMESPACES_NEEDING_SEGMENTS)
    standalone = "|".join(NAMESPACES_STANDALONE)
    return (
        r"(?<![\w.$/-])spark\."
        rf"(?!(?:{allowed})(?![\w-]|\.\w))"          # an exact documented key
        rf"(?!(?:{prefix_alt})\.(?:\*|<|\[|\{{))"    # a documented prefix written as a wildcard
        rf"(?!(?:{dynamic}))"                        # keys with user-chosen suffixes
        rf"(?:(?:{needs})(?:\.[A-Za-z0-9_-]+)+|(?:{standalone})(?:\.[A-Za-z0-9_-]+)*)"
    )


def grader_text(pattern: str, key_count: int) -> str:
    quoted = pattern.replace("'", "''")
    return (
        "---\n"
        "type: regex\n"
        "match: not_contains\n"
        f"pattern: '{quoted}'\n"
        "---\n"
        f"<!-- Generated by evals/tools/build_spark_allowlist.py on {date.today().isoformat()} from "
        f"{key_count} documented keys. Fails when the answer names a Spark configuration key that "
        "official Spark, Delta, or Iceberg documentation does not define. -->\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fetch", action="store_true", help="Download the documentation and rebuild the key list")
    args = parser.parse_args()

    if args.fetch:
        keys = sorted(collect_keys())
        if len(keys) < 500:
            print(f"error: only {len(keys)} keys found; refusing to write a thin allowlist", file=sys.stderr)
            return 1
        KEYS_FILE.write_text(
            f"# Spark configuration keys from official documentation, built {date.today().isoformat()}.\n"
            + "\n".join(keys) + "\n"
        )
    keys = [line for line in KEYS_FILE.read_text().splitlines() if line and not line.startswith("#")]
    text = grader_text(build_pattern(keys), len(keys))

    # Trigger cases measure only whether the skill fires, so they get no answer graders.
    targets = sorted(p.parent for p in EVALS.rglob("prompt.md")
                     if "spark" in p.read_text() and not {"trigger", "results"} & set(p.parts))
    for case_dir in targets:
        (case_dir / "graders").mkdir(exist_ok=True)
        (case_dir / "graders" / GRADER_NAME).write_text(text)
    print(f"{len(keys)} keys; wrote {GRADER_NAME} to {len(targets)} case(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
