#!/usr/bin/env python3
"""Inventory a data project without importing or executing its code.

Reports the technologies in use (with evidence paths), file types, entry points, CI, tests,
documentation, and the shape of any dbt project — a starting map for a review or health
check. Signals come from file names, dependency and config files, and code; Python comments
and docstrings are ignored. Paths matched by the top-level .gitignore are skipped
(negations and nested .gitignore files are not read). Signals are hints; confirm them.

Example:
  inspect_project.py path/to/repo --format markdown
"""

from __future__ import annotations

import argparse
import fnmatch
import io
import json
import os
import re
import sys
import tokenize
from collections import Counter
from pathlib import Path
from typing import Optional

SKIP_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", "target",
             ".terraform", ".tox", ".mypy_cache", ".pytest_cache", "site-packages", "dbt_packages", "dbt_modules"}
READ_SUFFIXES = {".py", ".ipynb", ".sql", ".scala", ".java", ".yml", ".yaml", ".toml", ".cfg", ".ini", ".conf",
                 ".properties", ".tf", ".sh", ".sbt", ".gradle"}
READ_NAMES = re.compile(r"^(?:dockerfile.*|pom\.xml|package\.json|makefile|pipfile|(?:requirements|constraints)[\w.-]*\.txt)$")
READ_LIMIT = 64_000
NOTEBOOK_LIMIT = 2_000_000

# name: (path signals, text signals). A path signal starting with "/" is a directory anywhere in the
# path, one starting with "." is a file suffix, and anything else is a file-name prefix.
TECH_SIGNALS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "airflow": (("airflow.cfg", "/dags/"), (r"\bfrom airflow\b|\bimport airflow\b", r"\bapache-airflow\b")),
    "dagster": (("dagster.yaml",), (r"\b(?:from|import) dagster\b", r"(?m)^dagster\b")),
    "prefect": (("prefect.yaml",), (r"\b(?:from|import) prefect\b", r"(?m)^prefect\b")),
    "dbt": (("dbt_project.yml", "dbt_project.yaml", "profiles.yml"),
            (r"\bdbt-(?:core|bigquery|snowflake|redshift|databricks|postgres|spark|trino|athena|duckdb)\b",)),
    "spark": (("spark-defaults.conf",), (r"\bpyspark\b", r"\bSparkSession\b", r"\bspark-submit\b", r"\borg\.apache\.spark\b")),
    "flink": ((), (r"\bpyflink\b", r"\bStreamExecutionEnvironment\b", r"\borg\.apache\.flink\b")),
    "kafka": ((), (r"\bconfluent[_-]kafka\b", r"\bkafka-python\b", r"\b(?:from|import) kafka\b", r"\bbootstrap[._]servers\b",
                   r"\bKafka(?:Producer|Consumer)\b", r"cp-kafka|apache/kafka|bitnami/kafka")),
    "beam": ((), (r"\bapache[_-]beam\b", r"\borg\.apache\.beam\b")),
    "iceberg": ((), (r"\biceberg\b",)),
    "delta": ((), (r"\bdelta-spark\b", r"\bdelta\.tables\b", r"\bDeltaTable\b", r"(?i)\bUSING\s+DELTA\b",
                   r"format\(\s*['\"]delta['\"]")),
    "hudi": ((), (r"\bhudi\b",)),
    "great_expectations": (("great_expectations.yml", "/great_expectations/", "/gx/"), (r"\bgreat_expectations\b",)),
    "soda": (("/soda/",), (r"\bsoda[-_]core\b",)),
    "openlineage": ((), (r"\bopenlineage\b",)),
    "bigquery": ((), (r"\bgoogle-cloud-bigquery\b", r"\bfrom google\.cloud import bigquery\b", r"\bdbt-bigquery\b",
                      r"(?m)^\s*type:\s*bigquery\b")),
    "snowflake": ((), (r"\bsnowflake[-.]connector\b", r"\bsnowflake[-.]snowpark\b", r"\bdbt-snowflake\b",
                       r"(?m)^\s*type:\s*snowflake\b")),
    "redshift": ((), (r"\bredshift[_-]connector\b", r"\bdbt-redshift\b", r"(?m)^\s*type:\s*redshift\b",
                      r"\.redshift(?:-serverless)?\.amazonaws\.com")),
    "databricks": (("databricks.yml",), (r"\A# Databricks notebook source", r"\bdatabricks-(?:sdk|connect|sql-connector)\b",
                                         r"\bdbt-databricks\b", r"(?m)^\s*type:\s*databricks\b", r"\bdbutils\.")),
    "trino_athena": ((), (r"\btrino\b", r"\bpyathena\b", r"\bdbt-(?:trino|athena)\b", r"(?m)^\s*type:\s*(?:trino|athena)\b")),
    "postgres": ((), (r"\bpsycopg2?\b", r"\basyncpg\b", r"\bdbt-postgres\b", r"(?m)^\s*type:\s*postgres\b",
                      r"\bpostgres(?:ql)?(?:\+\w+)?://")),
    "duckdb": ((), (r"\bduckdb\b",)),
    "aws": ((), (r"\bboto3\b", r"\bawswrangler\b", r"provider\s+\"aws\"", r"\bs3a?://")),
    "gcp": ((), (r"\bgoogle-cloud-[\w-]+", r"\bfrom google\.cloud\b", r"provider\s+\"google\"", r"\bgs://")),
    "azure": ((), (r"\bazure-[\w-]+", r"\bfrom azure\.", r"provider\s+\"azurerm\"", r"\babfss?://")),
    "terraform": ((".tf",), ()),
    "docker": (("dockerfile", "docker-compose", "compose.yaml", "compose.yml"), ()),
    "kubernetes": (("chart.yaml", "kustomization.yaml", "/k8s/", "/helm/"), (r"(?m)^apiVersion:\s*(?:apps|batch)/v1\b",)),
    "data_contracts": ((".odcs.yaml", ".odcs.yml", "datacontract.yaml", "datacontract.yml"), (r"(?m)^kind:\s*DataContract\b",)),
}
ENTRYPOINT_NAMES = {"dbt_project.yml", "dbt_project.yaml", "dagster.yaml", "prefect.yaml", "airflow.cfg", "databricks.yml",
                    "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "package.json", "makefile", "dockerfile",
                    "docker-compose.yml", "docker-compose.yaml", "compose.yaml", "main.tf"}
CI_PATHS = (".github/workflows/", ".gitlab-ci.yml", ".circleci/", "azure-pipelines.yml", "jenkinsfile",
            "bitbucket-pipelines.yml", "cloudbuild.yaml", "buildkite")
TEST_FILE = re.compile(r"(^|/)test_[^/]+\.py$|_test\.(?:py|go)$|(?:Test|Suite|Spec)\.(?:scala|java)$"
                       r"|\.(?:test|spec)\.[jt]sx?$|(^|/)tests?/(?:[^/]+/)*[^/]+\.sql$")
DOC_SUFFIXES = (".md", ".rst", ".adoc")
RUNBOOK = re.compile(r"(?i)runbook|playbook")
DECISION = re.compile(r"(?i)(^|/)(?:adrs?|decisions)/|(^|/)adr[-_]?\d+")
POSTMORTEM = re.compile(r"(?i)post-?mortem|(^|[/_-])(?:rca|incidents?)([/_.-]|$)")


def gitignore_patterns(root: Path) -> list[tuple[str, bool, bool]]:
    """(pattern, directory_only, anchored) from the top-level .gitignore; negations are not supported."""
    try:
        lines = (root / ".gitignore").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    patterns = []
    for line in (raw.strip() for raw in lines):
        if line and not line.startswith(("#", "!")):
            body = line.rstrip("/")
            patterns.append((body.lstrip("/"), line.endswith("/"), "/" in body))
    return patterns


def ignored(rel: str, is_dir: bool, patterns: list[tuple[str, bool, bool]]) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(rel if anchored else name, pattern)
               for pattern, dir_only, anchored in patterns if is_dir or not dir_only)


def iter_files(root: Path, max_files: int) -> tuple[list[tuple[Path, str]], bool]:
    patterns = gitignore_patterns(root)
    files: list[tuple[Path, str]] = []
    for current, dirs, names in os.walk(root):
        base = Path(current).relative_to(root).as_posix()
        prefix = "" if base == "." else base + "/"
        dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP_DIRS and not ignored(prefix + d, True, patterns))
        for name in sorted(names):
            path, rel = Path(current) / name, prefix + name
            if path.is_symlink() or ignored(rel, False, patterns):
                continue
            files.append((path, rel))
            if len(files) >= max_files:
                return files, True
    return files, False


def strip_python_prose(text: str) -> str:
    """Blank comments and docstrings so prose doesn't count as usage; other strings stay."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError):
        return text
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    significant = [t for t in tokens if t.type not in (tokenize.NL, tokenize.COMMENT)]
    prose = [t for t in tokens if t.type == tokenize.COMMENT]
    statement_edges = (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)
    for i, tok in enumerate(significant):
        if tok.type != tokenize.STRING:
            continue
        before = significant[i - 1].type if i else tokenize.NEWLINE
        after = significant[i + 1].type if i + 1 < len(significant) else tokenize.ENDMARKER
        if before in statement_edges and after in (tokenize.NEWLINE, tokenize.ENDMARKER):
            prose.append(tok)
    chars = list(text)
    for tok in prose:
        begin = starts[tok.start[0] - 1] + tok.start[1]
        end = min(len(chars), starts[tok.end[0] - 1] + tok.end[1])
        for i in range(begin, end):
            if chars[i] != "\n":
                chars[i] = " "
    return "".join(chars)


def code_text(path: Path, name_lower: str) -> str:
    suffix = path.suffix.lower()
    if suffix not in READ_SUFFIXES and not READ_NAMES.match(name_lower):
        return ""
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            text = handle.read(NOTEBOOK_LIMIT if suffix == ".ipynb" else READ_LIMIT)
    except OSError:
        return ""
    if suffix == ".ipynb":
        try:
            cells = json.loads(text).get("cells", [])
            return "\n".join("".join(c.get("source", [])) for c in cells if c.get("cell_type") == "code")[:READ_LIMIT]
        except (ValueError, AttributeError):
            return ""
    return strip_python_prose(text) if suffix == ".py" else text


def path_signal(rel_lower: str, name_lower: str, signal: str) -> bool:
    if signal.startswith("/"):
        return signal in "/" + rel_lower
    if signal.startswith("."):
        return name_lower.endswith(signal)
    return name_lower.startswith(signal)


def dbt_shape(rels: list[str]) -> Optional[dict]:
    if not any(r.rsplit("/", 1)[-1] in ("dbt_project.yml", "dbt_project.yaml") for r in rels):
        return None

    def count(pattern: str) -> int:
        compiled = re.compile(pattern)
        return sum(1 for r in rels if compiled.search(r))

    return {
        "models": count(r"(^|/)models/.+\.(?:sql|py)$"),
        "model_yaml_files": count(r"(^|/)models/.+\.ya?ml$"),
        "snapshots": count(r"(^|/)snapshots/.+\.(?:sql|ya?ml)$"),
        "seeds": count(r"(^|/)seeds/.+\.csv$"),
        "macros": count(r"(^|/)macros/.+\.sql$"),
        "singular_tests": count(r"(^|/)tests/.+\.sql$"),
    }


def inspect(root: Path, max_files: int) -> dict:
    files, truncated = iter_files(root, max_files)
    rels = [rel for _, rel in files]
    evidence: dict[str, list[str]] = {name: [] for name in TECH_SIGNALS}
    compiled = {name: [re.compile(p) for p in texts] for name, (_, texts) in TECH_SIGNALS.items()}
    for path, rel in files:
        rel_lower, name_lower = rel.lower(), path.name.lower()
        text: Optional[str] = None
        for name, (path_signals, _) in TECH_SIGNALS.items():
            if any(path_signal(rel_lower, name_lower, s) for s in path_signals):
                evidence[name].append(rel)
                continue
            if compiled[name]:
                if text is None:
                    text = code_text(path, name_lower)
                if text and any(p.search(text) for p in compiled[name]):
                    evidence[name].append(rel)
    docs = [r for r in rels if r.lower().endswith(DOC_SUFFIXES)]
    tests = [r for r in rels if TEST_FILE.search(r)]
    return {
        "root": str(root),
        "files_scanned": len(files),
        "truncated": truncated,
        "technologies": {name: {"files": len(paths), "examples": paths[:5]} for name, paths in evidence.items() if paths},
        "file_types": dict(Counter(p.suffix.lower() or p.name.lower() for p, _ in files).most_common(15)),
        "entrypoints": sorted(r for r in rels if r.rsplit("/", 1)[-1].lower() in ENTRYPOINT_NAMES)[:25],
        "ci": sorted({r for r in rels if any(c in r.lower() for c in CI_PATHS)})[:15],
        "tests": {"files": len(tests), "examples": tests[:5]},
        "docs": {"files": len(docs),
                 "runbooks": [r for r in docs if RUNBOOK.search(r)][:5],
                 "decision_records": [r for r in docs if DECISION.search(r)][:5],
                 "postmortems": [r for r in docs if POSTMORTEM.search(r)][:5]},
        "dbt": dbt_shape(rels),
        "notes": ["Static inventory only; no project code was imported or executed.",
                  "Signals are hints from names, dependencies, and code; confirm them in configuration and runtime evidence."],
    }


def render_markdown(result: dict) -> str:
    lines = [f"# Project inventory — {result['root']}", "",
             f"{result['files_scanned']:,} files scanned" + (" (truncated)" if result["truncated"] else "") + ".", "",
             "| Technology | Files | Examples |", "|---|---|---|"]
    for name, info in sorted(result["technologies"].items(), key=lambda kv: -kv[1]["files"]):
        lines.append(f"| {name} | {info['files']} | {', '.join(info['examples'][:3])} |")
    if not result["technologies"]:
        lines.append("| none detected | | |")
    docs, tests = result["docs"], result["tests"]
    lines += ["",
              f"- Entry points: {', '.join(result['entrypoints'][:10]) or 'none found'}",
              f"- CI: {', '.join(result['ci'][:5]) or 'none found'}",
              f"- Tests: {tests['files']} files ({', '.join(tests['examples'][:3]) or 'none'})",
              f"- Docs: {docs['files']} files; runbooks: {', '.join(docs['runbooks']) or 'none'}; "
              f"decision records: {len(docs['decision_records'])}; postmortems: {len(docs['postmortems'])}"]
    if result["dbt"]:
        lines.append("- dbt: " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in result["dbt"].items()))
    lines.append(f"- File types: {', '.join(f'{k} {v}' for k, v in result['file_types'].items())}")
    lines.append("")
    lines.extend(f"_{note}_" for note in result["notes"])
    return "\n".join(lines) + "\n"


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", nargs="?", default=".", help="Project directory (default: current directory)")
    parser.add_argument("--max-files", type=int, default=20_000, help="Stop after this many files (default 20000)")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    result = inspect(root, max(1, args.max_files))
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        sys.stdout.write(render_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
