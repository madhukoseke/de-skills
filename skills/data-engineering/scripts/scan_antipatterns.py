#!/usr/bin/env python3
"""Scan a repository for data-engineering anti-pattern candidates, with file:line.

Static text matching only: no code is imported or executed. Every hit is a candidate mapped
to an ID in references/anti-patterns.md — confirm it in context before reporting it.

- Python strings and comments, and SQL comments, are told apart from code, so docstrings and
  prose don't trigger code rules; SQL inside Python strings is still checked.
- Secrets are redacted in every snippet.
- Paths matched by the top-level .gitignore are skipped (negations and nested .gitignore files
  are not read).
- Test and fixture files get only the credential rules unless --include-tests is given.
- Notebook line numbers count lines across the notebook's code cells.

Examples:
  scan_antipatterns.py path/to/repo
  scan_antipatterns.py path/to/repo --format json --min-severity P1
  scan_antipatterns.py path/to/repo --fail-on P0     # exit 1 if any P0 candidate (for CI)
"""

from __future__ import annotations

import argparse
import bisect
import fnmatch
import io
import json
import os
import re
import sys
import tokenize
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterator, Optional

SKIP_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", "target",
             ".terraform", ".tox", ".mypy_cache", ".pytest_cache", "site-packages", "dbt_packages", "dbt_modules"}
KINDS = frozenset({".py", ".ipynb", ".sql", ".scala", ".yml", ".yaml", ".json", ".toml", ".cfg", ".ini", ".conf",
                   ".properties", ".env", ".sh", ".tf"})
CONFIG_KINDS = frozenset({".env", ".ini", ".cfg", ".conf", ".properties", ".yml", ".yaml", ".toml", ".sh"})
PYTHON = frozenset({".py", ".ipynb"})
JVM_OR_PYTHON = PYTHON | {".scala"}
SQL_CARRIERS = JVM_OR_PYTHON | {".sql"}
MAX_BYTES = 2_000_000
SEVERITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
COMMENT, CODE, STRING = 0, 1, 2
TEST_PATH = re.compile(r"(^|/)(tests?|testing|__tests__|spec|fixtures?)/|(^|/)(test_[^/]*|[^/]*_test\.py|conftest\.py)$")

States = Optional[bytearray]


# --- Telling code from strings and comments -------------------------------------------------

def python_states(text: str) -> States:
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    states = bytearray([CODE]) * len(text)
    kinds = {tokenize.STRING: STRING, tokenize.COMMENT: COMMENT}
    for name in ("FSTRING_MIDDLE", "TSTRING_MIDDLE"):  # Python 3.12+ and 3.14+
        if hasattr(tokenize, name):
            kinds[getattr(tokenize, name)] = STRING
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            state = kinds.get(tok.type)
            if state is not None:
                begin = starts[tok.start[0] - 1] + tok.start[1]
                end = min(len(text), starts[tok.end[0] - 1] + tok.end[1])
                states[begin:end] = bytes([state]) * (end - begin)
    except (tokenize.TokenError, SyntaxError):
        return None
    return states


SQL_SPANS = re.compile(r"'(?:[^']|'')*'|--[^\n]*|/\*.*?\*/|\{#.*?#\}", re.S)


def sql_states(text: str) -> bytearray:
    states = bytearray([CODE]) * len(text)
    for m in SQL_SPANS.finditer(text):
        state = STRING if m.group(0).startswith("'") else COMMENT
        states[m.start():m.end()] = bytes([state]) * (m.end() - m.start())
    return states


def char_states(text: str, kind: str) -> States:
    if kind in PYTHON:
        return python_states(text)
    if kind == ".sql":
        return sql_states(text)
    return None


def allowed(states: States, pos: int, where: str) -> bool:
    """where: "code" (code only), "text" (code or string literals), "any" (comments too)."""
    if states is None or where == "any" or pos >= len(states):
        return True
    return states[pos] == CODE if where == "code" else states[pos] != COMMENT


def code_only(text: str, states: States) -> str:
    if states is None:
        return text
    return "".join(c if s == CODE or c == "\n" else " " for c, s in zip(text, states))


def call_args(text: str, states: States, open_paren: int, limit: int = 4000) -> str:
    """Text inside the parentheses opening at open_paren, counting parentheses of the same kind only."""
    kind = states[open_paren] if states is not None else CODE
    depth, end = 0, min(len(text), open_paren + limit)
    for i in range(open_paren, end):
        if states is not None and states[i] != kind:
            continue
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[open_paren + 1:i]
    return text[open_paren + 1:end]


def statement_around(text: str, pos: int) -> str:
    """The statement containing pos, following method chains and open parentheses across lines."""
    start = text.rfind("\n", 0, pos) + 1
    for _ in range(8):
        if start == 0 or not text[start:pos].lstrip().startswith("."):
            break
        start = text.rfind("\n", 0, start - 1) + 1
    end = text.find("\n", pos)
    for _ in range(20):
        if end == -1:
            return text[start:]
        chunk = text[start:end]
        next_end = text.find("\n", end + 1)
        following = text[end + 1:] if next_end == -1 else text[end + 1:next_end]
        if chunk.count("(") <= chunk.count(")") and not following.lstrip().startswith("."):
            break
        end = next_end
    return text[start:] if end == -1 else text[start:end]


# --- File context and rule checks -----------------------------------------------------------

SPARK_CODE = re.compile(r"(?m)^[ \t]*(?:from|import)[ \t]+pyspark\b|^[ \t]*import[ \t]+org\.apache\.spark\b"
                        r"|\bSparkSession\b|\bspark\.(?:read|readStream|sql|table|createDataFrame)\b")
AIRFLOW_CODE = re.compile(r"(?m)^[ \t]*(?:from|import)[ \t]+airflow\b")


def found_in_code(pattern: re.Pattern, text: str, states: States) -> bool:
    return any(allowed(states, m.start(), "code") for m in pattern.finditer(text))


def is_spark(text: str, states: States) -> bool:
    return text.startswith("# Databricks notebook source") or found_in_code(SPARK_CODE, text, states)


def is_airflow(text: str, states: States) -> bool:
    return found_in_code(AIRFLOW_CODE, text, states)


BOUNDED_RESULT = re.compile(r"(?i)\.(?:limit|agg|summary|describe)\(|\b(?:max|min|count|sum|avg|approx_count_distinct)\s*\(")
TIMEOUT_ARG = re.compile(r"\btimeout\s*=|\*\*")
SENSOR_SAFE_MODE = re.compile(r"\bmode\s*=\s*['\"]reschedule['\"]|\bdeferrable\s*=\s*True\b")
PARTITIONED_WRITE = re.compile(r"\.partitionBy\(|\.insertInto\(")
DYNAMIC_OVERWRITE = re.compile(r"partitionOverwriteMode|replaceWhere")
DYNAMIC_OVERWRITE_CONF = re.compile(r"spark\.sql\.sources\.partitionOverwriteMode(?:['\"]\s*,\s*['\"]|\s*=\s*)dynamic", re.I)
ORDER_BY = re.compile(r"(?i)\border\s+by\b")
CTE_NAME = re.compile(r"(?i)(?:\bwith\s+(?:recursive\s+)?|,\s*)([A-Za-z_]\w*)\s+as\s*(?:not\s+)?(?:materialized\s+)?\(")


def unbounded_collect(text: str, _states: States, m: re.Match) -> bool:
    return not BOUNDED_RESULT.search(statement_around(text, m.start()))


def lacks_timeout(text: str, states: States, m: re.Match) -> bool:
    return not TIMEOUT_ARG.search(call_args(text, states, m.end() - 1))


def sensor_holds_slot(text: str, states: States, m: re.Match) -> bool:
    args = call_args(text, states, m.end() - 1)
    return not (SENSOR_SAFE_MODE.search(args) and re.search(r"\btimeout\s*=", args))


def static_partition_overwrite(text: str, _states: States, m: re.Match) -> bool:
    if DYNAMIC_OVERWRITE_CONF.search(text):
        return False
    statement = statement_around(text, m.start())
    return bool(PARTITIONED_WRITE.search(statement)) and not DYNAMIC_OVERWRITE.search(statement)


def unordered_row_number(text: str, states: States, m: re.Match) -> bool:
    return not ORDER_BY.search(call_args(text, states, m.end() - 1))


def select_star_outside_cte(text: str, _states: States, m: re.Match) -> bool:
    return m.group("table").strip('`"').lower() not in {name.lower() for name in CTE_NAME.findall(text)}


# --- Rules ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    title: str
    pattern: re.Pattern
    kinds: frozenset
    where: str = "code"
    secret: bool = False
    needs: Optional[Callable[[str, States], bool]] = None    # file-level context, e.g. "is a Spark job"
    unless: Optional[re.Pattern] = None  # skip when the captured secret (or, without one, the source line) matches
    check: Optional[Callable[[str, States, re.Match], bool]] = None  # must return True to report


def rule(rule_id: str, severity: str, title: str, pattern: str, kinds, **options) -> Rule:
    return Rule(rule_id, severity, title, re.compile(pattern), frozenset(kinds), **options)


PLACEHOLDER = re.compile(r"(?i)example|placeholder|change_?me|dummy|redacted|fake|mock|stub|sample|test|demo|invalid"
                         r"|vault|^your|<[^>]+>|\$\{|\{\{|%\(|x{4,}|\*{3,}|^(?:pass|password|passwd|pwd|secret|token|none|null)$")
SENSITIVE_KEY = r"[\w.-]*(?:password|passwd|secret|secret_?key|private_?key|api_?key|access_?key|access_?token|auth_?token|token)"
TOKEN = (r"\b(?P<secret>ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{50,}|xox[abprs]-[A-Za-z0-9-]{10,}"
         r"|sk-ant-[A-Za-z0-9_-]{20,}|sk-(?:proj-)?[A-Za-z0-9_-]{32,}|AIza[0-9A-Za-z_-]{35})")
URL_PASSWORD = r"\b[a-z][a-z0-9+.-]*://[^:/\s'\"@]+:(?P<secret>[^@/\s'\"]{4,})@[^\s'\"]+"
MONEY = r"\w*(?:amount|price|revenue|balance|fee|salary|payment|cost)\w*"
MONEY_FLOAT = (r"(?i)\b" + MONEY + r"[`\"\]]?\s+(?:float\d*|double|real)\b"
               r"|\bcast\s*\(\s*[\w.`\"]*" + MONEY + r"[`\"]?\s+as\s+(?:float\d*|double|real)\b"
               r"|\b" + MONEY + r"::(?:float\d*|double|real)\b"
               r"|StructField\(\s*['\"]" + MONEY + r"['\"]\s*,\s*(?:T\.|types\.)?(?:Double|Float)Type\("
               r"|col\(\s*['\"]" + MONEY + r"['\"]\s*\)\.cast\(\s*(?:['\"](?:double|float)['\"]|(?:T\.|types\.)?(?:Double|Float)Type\(\))")

RULES = [
    rule("AP07", "P0", "Hardcoded credential: cloud access key ID", r"\b(?P<secret>(?:AKIA|ASIA)[0-9A-Z]{16})\b",
         KINDS, where="any", secret=True, unless=re.compile("EXAMPLE")),
    rule("AP07", "P0", "Hardcoded credential: private key",
         r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----(?P<secret>[^\n'\"]*)",
         KINDS, where="any", secret=True),
    rule("AP07", "P0", "Hardcoded credential: API token", TOKEN, KINDS, where="any", secret=True),
    rule("AP07", "P0", "Hardcoded credential: password or secret literal",
         r"(?i)\b" + SENSITIVE_KEY + r"['\"]?\s*[:=]\s*['\"](?P<secret>[^'\"\s$%{}<>]{6,})['\"]",
         KINDS, where="any", secret=True, unless=PLACEHOLDER),
    rule("AP07", "P0", "Hardcoded credential: secret in configuration",
         r"(?im)^[ \t]*(?:-[ \t]+)?(?:export[ \t]+)?" + SENSITIVE_KEY
         + r"[ \t]*[:=][ \t]*(?!https?://)(?P<secret>[^\s'\"$<{%#][^\s'\"#]{5,})[ \t]*(?:#.*)?$",
         CONFIG_KINDS, where="any", secret=True, unless=PLACEHOLDER),
    rule("AP07", "P0", "Hardcoded credential: password in a connection URL", URL_PASSWORD, KINDS, where="any",
         secret=True, unless=PLACEHOLDER),
    rule("AP02", "P1", "collect() or toPandas() — routes all data through the driver",
         r"\.(?:collect|toPandas)\(\s*\)", JVM_OR_PYTHON, needs=is_spark, check=unbounded_collect),
    rule("AP03", "P2", "Python UDF — check whether a built-in function does this",
         r"@(?:F\.)?udf\b|\b(?:F\.)?udf\(|\.udf\.register\(", PYTHON, needs=is_spark),
    rule("AP04", "P2", "repartition(1) or coalesce(1) — one task writes all the output",
         r"\.(?:repartition|coalesce)\(\s*1\s*\)", JVM_OR_PYTHON, needs=is_spark),
    rule("AP15", "P1", "Swallowed exception — failures look like success",
         r"(?m)^[ \t]*except\b[^:\n]*:[ \t]*(?:#[^\n]*)?(?:\n[ \t]*#[^\n]*)*(?:\n[ \t]*)?(?:pass\b|\.\.\.)",
         PYTHON, unless=re.compile(r"\b(?:ImportError|ModuleNotFoundError)\b")),
    rule("AP17", "P2", "Append write — confirm a retry or rerun can't duplicate data",
         r"\.mode\(\s*(?:['\"]append['\"]|SaveMode\.Append)\s*\)|\.to_sql\([^)]*if_exists\s*=\s*['\"]append['\"]",
         JVM_OR_PYTHON),
    rule("AP18", "P1", "Wall-clock time in a DAG file — reruns and backfills see a different date",
         r"\b(?:datetime\.(?:now|utcnow|today)|date\.today|pendulum\.(?:now|today)|timezone\.utcnow)\(",
         PYTHON, needs=is_airflow),
    rule("AP19", "P2", "dropDuplicates on a subset keeps an arbitrary row per key",
         r"\.dropDuplicates\(\s*(?:\[|['\"]|subset\s*=|Seq\()", JVM_OR_PYTHON, needs=is_spark),
    rule("AP19", "P2", "ROW_NUMBER() without ORDER BY — a different row can win on each run",
         r"(?i)\brow_number\s*\(\s*\)\s*over\s*\(", SQL_CARRIERS, where="text", check=unordered_row_number),
    rule("AP20", "P1", "NOT IN over a subquery — returns no rows once the subquery yields a NULL",
         r"(?i)\bnot\s+in\s*\(\s*select\b", SQL_CARRIERS, where="text"),
    rule("AP22", "P2", "Floating-point type for money — use DECIMAL with a defined scale", MONEY_FLOAT,
         SQL_CARRIERS, where="text"),
    rule("AP23", "P1", "Naive UTC datetime (utcnow/utcfromtimestamp, deprecated since Python 3.12)",
         r"\bdatetime\.(?:utcnow\(\)|utcfromtimestamp\()", PYTHON),
    rule("AP24", "P2", "catchup=True — confirm the start date and that the backfill volume is intended",
         r"\bcatchup\s*=\s*True\b", PYTHON, needs=is_airflow),
    rule("AP24", "P2", "catchup_by_default = True — every DAG without its own policy backfills",
         r"(?im)^[ \t]*catchup_by_default[ \t]*=[ \t]*true\b", {".cfg"}, where="any"),
    rule("AP26", "P2", "Sensor without reschedule/deferrable mode and a timeout — can hold a worker slot for hours",
         r"(?<!class )\b[A-Z]\w*Sensor(?:Async)?\(", PYTHON, needs=is_airflow, check=sensor_holds_slot),
    rule("AP31", "P1", "Network call without a timeout — a hung connection blocks the task with no error",
         r"\b(?:requests\.(?:get|post|put|patch|delete|head|request)|urlopen)\(", PYTHON, check=lacks_timeout),
    rule("AP32", "P1", "Overwrite of a partitioned table without dynamic mode or replaceWhere — "
         "static mode can delete partitions the new data doesn't contain",
         r"\.mode\(\s*(?:['\"]overwrite['\"]|SaveMode\.Overwrite)\s*\)|\.insertInto\([^)]*overwrite\s*=\s*True",
         JVM_OR_PYTHON, needs=is_spark, check=static_partition_overwrite),
    rule("AP01", "P3", "SELECT * at a durable boundary — list the columns",
         r"(?i)\bselect\s+\*\s+from\s+(?P<table>[A-Za-z_`\"][\w.`\"-]*)", {".sql"}, check=select_star_outside_cte),
]

PARSE_TIME_CALL = re.compile(
    r"\b(?:requests\.(?:get|post|put|patch|delete|head|request)|Variable\.get|BaseHook\.get_connection"
    r"|\w+Hook\([^()\n]*\)\.(?:get_records|get_first|get_pandas_df|run)|psycopg2?\.connect"
    r"|(?:pd|pandas)\.read_sql\w*|\w+\.execute)\(")
DEF_LINE = re.compile(r"(?:async[ \t]+)?def[ \t]")
REDACT = [re.compile(p) for p in (r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b", r"(?<=PRIVATE KEY-----)[^\n'\"]+", TOKEN,
                                   r"(?<=:)[^@/\s'\":]{4,}(?=@[^\s'\"]+)")]


@dataclass
class Finding:
    id: str
    severity: str
    title: str
    path: str
    line: int
    snippet: str


def snippet(line: str, spans: list[tuple[int, int]]) -> str:
    for start, end in sorted(spans, reverse=True):
        line = line[:start] + "<redacted>" + line[end:]
    for pattern in REDACT:
        line = pattern.sub("<redacted>", line)
    return line.strip()[:160]


def parse_time_calls(rel: str, text: str, states: States, lines: list[str]) -> list[Finding]:
    """AP25: calls that run when the scheduler parses the file — outside any function body."""
    findings, function_indents = [], []
    for number, line in enumerate(code_only(text, states).split("\n"), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip())
        while function_indents and function_indents[-1] >= indent:
            function_indents.pop()
        if DEF_LINE.match(stripped):
            function_indents.append(indent)
        elif not function_indents:
            m = PARSE_TIME_CALL.search(stripped)
            if m and "lambda" not in stripped[:m.start()]:
                findings.append(Finding("AP25", "P1", "Database or API call at DAG-parse time — runs on every scheduler parse",
                                        rel, number, snippet(lines[number - 1], [])))
    return findings


def scan_file(rel: str, kind: str, text: str, all_rules: bool) -> list[Finding]:
    states = char_states(text, kind)
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    lines = text.split("\n")
    context: dict = {}
    findings = []
    for r in RULES:
        if kind not in r.kinds or not (all_rules or r.secret):
            continue
        if r.needs is not None:
            if r.needs not in context:
                context[r.needs] = r.needs(text, states)
            if not context[r.needs]:
                continue
        for m in r.pattern.finditer(text):
            if not allowed(states, m.start(), r.where):
                continue
            number = bisect.bisect_right(starts, m.start())
            line = lines[number - 1]
            secret = m.group("secret") if "secret" in r.pattern.groupindex else None
            if r.unless is not None and r.unless.search(secret or line):
                continue
            if r.check is not None and not r.check(text, states, m):
                continue
            spans = []
            if secret:
                begin, end = m.span("secret")
                spans.append((begin - starts[number - 1], min(len(line), end - starts[number - 1])))
            findings.append(Finding(r.id, r.severity, r.title, rel, number, snippet(line, spans)))
    if all_rules and kind in PYTHON and is_airflow(text, states):
        findings.extend(parse_time_calls(rel, text, states, lines))
    return findings


# --- Walking the repository -----------------------------------------------------------------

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


def file_kind(name: str) -> Optional[str]:
    lower = name.lower()
    if lower.startswith(".env"):
        return None if lower.endswith((".example", ".sample", ".template", ".dist")) else ".env"
    suffix = os.path.splitext(lower)[1]
    return suffix if suffix in KINDS else None


def iter_files(root: Path, patterns: list[tuple[str, bool, bool]]) -> Iterator[tuple[Path, str, str]]:
    for current, dirs, names in os.walk(root):
        base = Path(current).relative_to(root).as_posix()
        prefix = "" if base == "." else base + "/"
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not ignored(prefix + d, True, patterns))
        for name in sorted(names):
            path, rel, kind = Path(current) / name, prefix + name, file_kind(name)
            if kind and not path.is_symlink() and not ignored(rel, False, patterns):
                yield path, rel, kind


def read_text(path: Path, kind: str) -> Optional[str]:
    try:
        if path.stat().st_size > MAX_BYTES:
            return None
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if kind == ".ipynb":
        try:
            cells = json.loads(text).get("cells", [])
            return "\n".join("".join(c.get("source", [])) for c in cells if c.get("cell_type") == "code")
        except (ValueError, AttributeError):
            return None
    return text


def scan(root: Path, include_tests: bool) -> tuple[list[Finding], int, int]:
    patterns = gitignore_patterns(root)
    findings, scanned, credentials_only = [], 0, 0
    for path, rel, kind in iter_files(root, patterns):
        text = read_text(path, kind)
        if text is None:
            continue
        scanned += 1
        all_rules = include_tests or not TEST_PATH.search(rel)
        credentials_only += not all_rules
        findings.extend(scan_file(rel, kind, text, all_rules))
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.id, f.path, f.line))
    unique, seen = [], set()
    for f in findings:
        if (f.id, f.path, f.line) not in seen:
            seen.add((f.id, f.path, f.line))
            unique.append(f)
    return unique, scanned, credentials_only


def summarize(findings: list[Finding]) -> list[dict]:
    counts = Counter((f.severity, f.id, f.title) for f in findings)
    ordered = sorted(counts.items(), key=lambda kv: (SEVERITY_ORDER[kv[0][0]], kv[0][1], -kv[1]))
    return [{"severity": s, "id": i, "title": t, "count": c} for (s, i, t), c in ordered]


def cap_per_rule(findings: list[Finding], limit: int) -> list[Finding]:
    if limit <= 0:
        return findings
    shown: Counter = Counter()
    kept = []
    for f in findings:
        if shown[(f.id, f.title)] < limit:
            shown[(f.id, f.title)] += 1
            kept.append(f)
    return kept


def render_markdown(shown: list[Finding], summary: list[dict], scanned: int, credentials_only: int) -> str:
    total = sum(s["count"] for s in summary)
    lines = [f"# Anti-pattern candidates — {total} in {scanned} files", "",
             "Candidates, not verdicts: confirm each in context. IDs refer to references/anti-patterns.md."]
    if credentials_only:
        lines.append(f"{credentials_only} test or fixture files were checked for credentials only "
                     "(--include-tests checks everything).")
    lines.append("")
    if not total:
        return "\n".join(lines + ["No candidates found."]) + "\n"
    lines += ["| Severity | ID | Candidates | Pattern |", "|---|---|---|---|"]
    lines += [f"| {s['severity']} | {s['id']} | {s['count']} | {s['title']} |" for s in summary]
    lines += ["", "| Severity | ID | Location | Finding | Snippet |", "|---|---|---|---|---|"]
    for f in shown:
        text = f.snippet.replace("|", "\\|").replace("`", "'")
        lines.append(f"| {f.severity} | {f.id} | `{f.path}:{f.line}` | {f.title.split(' — ')[0]} | `{text}` |")
    if len(shown) < total:
        lines.append(f"\n{total - len(shown)} more candidates not listed; raise --max-per-rule (0 lists all).")
    return "\n".join(lines) + "\n"


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", nargs="?", default=".", help="Repository root (default: current directory)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--min-severity", choices=tuple(SEVERITY_ORDER), default="P3",
                        help="Report candidates at this severity or higher (default P3: everything)")
    parser.add_argument("--fail-on", choices=tuple(SEVERITY_ORDER), help="Exit 1 if a candidate at or above this exists")
    parser.add_argument("--include-tests", action="store_true",
                        help="Apply every rule to test and fixture files, not just the credential rules")
    parser.add_argument("--max-per-rule", type=int, default=20,
                        help="List at most this many locations per pattern; counts stay complete (default 20, 0 = all)")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    findings, scanned, credentials_only = scan(root, args.include_tests)
    findings = [f for f in findings if SEVERITY_ORDER[f.severity] <= SEVERITY_ORDER[args.min_severity]]
    summary, shown = summarize(findings), cap_per_rule(findings, args.max_per_rule)
    if args.format == "json":
        print(json.dumps({"scanned_files": scanned, "test_files_credentials_only": credentials_only,
                          "total": len(findings), "summary": summary, "findings": [asdict(f) for f in shown],
                          "omitted": len(findings) - len(shown)}, indent=2))
    else:
        sys.stdout.write(render_markdown(shown, summary, scanned, credentials_only))
    if args.fail_on and any(SEVERITY_ORDER[f.severity] <= SEVERITY_ORDER[args.fail_on] for f in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
