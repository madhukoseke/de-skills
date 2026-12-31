#!/usr/bin/env python3
"""Measure whether a fresh Claude Code or Codex session loads the portable skill.

Each probe starts the client in an empty project that holds only the skill, sends one prompt from
evals/trigger or evals/holdout, and records whether the client opened the skill. `run` SPENDS MODEL
USAGE and never runs in tests or CI. `report` only reads saved results.

  evals/activation.py run ../activation --client claude --prompts trigger --max-usd 4
  evals/activation.py run ../activation --client codex --prompts holdout --runs 3
  evals/activation.py report ../activation

Results go outside the repository. Rerun the same command to resume after a limit.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "data-engineering"
MODELS = {"claude": "claude-sonnet-5-5", "codex": "gpt-5.6-luna"}
SESSION_CAP = {"claude": 0.45, "codex": 0.0}
KEEP_ENV = {"PATH", "HOME", "LANG", "TMPDIR", "USER", "LOGNAME", "SHELL", "TERM", "CODEX_HOME"}


def prompts(folder: str) -> dict[str, str]:
    found = {p.parent.name: p.read_text(encoding="utf-8").split("---", 2)[2].strip()
             for p in sorted((ROOT / "evals" / folder).glob("*/*/prompt.md"))}
    if not found:
        raise SystemExit(f"no prompts in evals/{folder}")
    return found


def loaded(client: str, events: list[dict]) -> bool:
    """True only when the client opened the skill successfully. Mentioning it does not count."""
    if client == "codex":
        items = [e.get("item", {}) for e in events if e.get("type") == "item.completed"]
        return any(i.get("type") == "command_execution" and i.get("exit_code") == 0
                   and "data-engineering/SKILL.md" in i.get("command", "")
                   and "name: data-engineering" in i.get("aggregated_output", "") for i in items)
    calls = set()
    for event in events:
        content = event.get("message", {}).get("content") if event.get("type") in ("assistant", "user") else None
        for block in content if isinstance(content, list) else []:
            args = block.get("input", {})
            if block.get("type") == "tool_use" and (
                    (block["name"] == "Skill" and args.get("skill") == "data-engineering")
                    or (block["name"] == "Read" and args.get("file_path", "").endswith("/data-engineering/SKILL.md"))):
                calls.add(block["id"])
            if block.get("type") == "tool_result" and block.get("tool_use_id") in calls and not block.get("is_error"):
                return True
    return False


def command(client: str, model: str, binary: str, descriptions: bool = False) -> list[str]:
    if client == "claude":
        # Project settings only: the user's own skills, hooks, memory and connectors stay out.
        return [binary, "--print", "--model", model, "--output-format", "stream-json", "--verbose",
                "--no-session-persistence", "--setting-sources", "project", "--strict-mcp-config",
                "--permission-mode", "dontAsk", "--tools", "Read,Glob,Grep,Skill",
                "--allowedTools", "Read,Glob,Grep,Skill", "--max-budget-usd", str(SESSION_CAP["claude"]),
                "--settings", '{"autoMemoryEnabled":false,"disableAllHooks":true}']
    own = [p for home in (".agents", ".codex") for p in Path.home().glob(f"{home}/skills/*/SKILL.md")]
    hidden = ",".join(f"{{path={json.dumps(str(p))},enabled=false}}" for p in own)
    args = [binary, "exec", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--ephemeral",
            "--json", "--sandbox", "read-only", "--model", model, "-c", 'model_reasoning_effort="low"',
            "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0", "-c", f"skills.config=[{hidden}]"]
    for feature in ("plugins", "apps", "hooks", "multi_agent", "memories"):
        args += ["--disable", feature]
    # Since 0.176.0 Codex gives the model only skill names and paths unless this feature is off.
    return args + (["--disable", "omit_skill_descriptions"] if descriptions else []) + ["-"]


def probe(client: str, model: str, prompt: str, binary: str, limit: float = 180, descriptions: bool = False) -> dict:
    events, late = [], threading.Event()
    with tempfile.TemporaryDirectory(prefix="activation-") as folder, tempfile.TemporaryFile("w+") as errors:
        home = ".agents" if client == "codex" else ".claude"
        shutil.copytree(SKILL, Path(folder) / home / "skills" / "data-engineering",
                        ignore=shutil.ignore_patterns("__pycache__"))
        env = {k: v for k, v in os.environ.items() if k in KEEP_ENV}
        with subprocess.Popen(command(client, model, binary, descriptions), cwd=folder, env=env, text=True, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=errors) as session:
            assert session.stdin is not None and session.stdout is not None
            timer = threading.Timer(limit, lambda: (late.set(), session.kill()))
            timer.start()
            try:
                session.stdin.write(prompt)
                session.stdin.close()
                for line in session.stdout:
                    try:
                        events.append(json.loads(line))
                    except ValueError:
                        continue
                    # The answer is known once the skill is open. Claude reports its cost only at the end,
                    # and the spending cap needs that, so only Codex sessions stop here.
                    if client == "codex" and loaded(client, events):
                        session.kill()
                        break
            finally:
                timer.cancel()
        errors.seek(0)
        detail = errors.read().strip()[-300:]
    usd = next((e["total_cost_usd"] for e in events if "total_cost_usd" in e), None)
    start = next((e for e in events if e.get("subtype") == "init"), {})
    if client == "claude" and "data-engineering" not in start.get("skills", []):
        return {"loaded": None, "error": "the client did not list the skill", "usd": usd}
    if loaded(client, events):  # still true when the session was cut short afterwards
        return {"loaded": True, "error": None, "usd": usd}
    if late.is_set():
        return {"loaded": None, "error": "timed out", "usd": usd}
    if session.returncode:
        said = next((str(e["result"]) for e in events if e.get("is_error") and e.get("result")), "")
        return {"loaded": None, "error": f"exit {session.returncode}: {(said or detail)[:300]}", "usd": usd}
    return {"loaded": False, "error": None, "usd": usd}


def run(args: argparse.Namespace) -> int:
    if args.out.resolve().is_relative_to(ROOT):
        raise SystemExit("Keep results outside the repository.")
    args.out.mkdir(parents=True, exist_ok=True)
    binary = args.binary or args.client
    version = subprocess.check_output([binary, "--version"], text=True).strip()
    description = re.search(r"^description: >-\n(.*?)^\w", (SKILL / "SKILL.md").read_text(), re.S | re.M)
    assert description is not None
    model = args.model or MODELS[args.client]
    folder = args.out / f"{args.label}-{args.client}-{args.prompts}"
    folder.mkdir(exist_ok=True)
    header = {"client": args.client, "version": version, "model": model, "prompts": args.prompts,
              "description": " ".join(description[1].split())}
    if args.client == "codex":
        header["skill_descriptions"] = "turned on" if args.codex_descriptions else "client default"
    saved = folder / "run.json"
    if saved.exists() and json.loads(saved.read_text()) != header:
        raise SystemExit(f"{folder} holds a different client, model or description. Use another --label.")
    saved.write_text(json.dumps(header, indent=2) + "\n")
    chosen = {k: v for k, v in prompts(args.prompts).items() if not args.only or re.search(args.only, k)}
    jobs = [(name, text, n) for n in range(1, args.runs + 1) for name, text in chosen.items()
            if not (folder / f"{name}.{n}.json").exists()]
    spent, failures, lock = 0.0, 0, threading.Lock()

    def one(job: tuple[str, str, int]) -> None:
        nonlocal spent, failures
        name, text, number = job
        with lock:
            if failures >= 3 or (args.max_usd is not None and spent >= args.max_usd):
                return
        result = probe(args.client, model, text, binary, descriptions=args.codex_descriptions)
        with lock:
            # A session that ended without a cost counts as the most it was allowed to spend.
            spent += result["usd"] if result["usd"] is not None else SESSION_CAP[args.client]
            failures += result["loaded"] is None
            suffix = "json" if result["loaded"] is not None else "failed"
            (folder / f"{name}.{number}.{suffix}").write_text(json.dumps(result) + "\n")
            print(f"{name} {number}: {result['error'] or ('loaded' if result['loaded'] else 'not loaded')}", flush=True)

    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(one, jobs))
    left = len(jobs) - sum((folder / f"{name}.{n}.json").exists() for name, _, n in jobs)
    print(f"spent about ${spent:.2f} this time; {left} probes left" + ("; rerun to resume" if left else ""))
    return int(left > 0)


def summarize(results: dict[str, list[bool]]) -> dict:
    """Rates over probes. A prompt counts as unreliable when any of its runs went the wrong way."""
    relevant = {k: v for k, v in results.items() if k.startswith("trig-pos-")}
    other = {k: v for k, v in results.items() if k.startswith("trig-neg-")}
    hits, false = sum(map(sum, relevant.values())), sum(map(sum, other.values()))
    probes = sum(map(len, relevant.values()))
    return {"hits": hits, "relevant": probes, "false": false, "unrelated": sum(map(len, other.values())),
            "recall": hits / probes if probes else None, "precision": hits / (hits + false) if hits + false else None,
            "missed": {k: f"{len(v) - sum(v)}/{len(v)}" for k, v in sorted(relevant.items()) if not all(v)},
            "false_loads": {k: f"{sum(v)}/{len(v)}" for k, v in sorted(other.items()) if any(v)}}


def report(args: argparse.Namespace) -> int:
    for saved in sorted(args.out.glob("*/run.json")):
        results, usd = defaultdict(list), 0.0
        for path in sorted(saved.parent.glob("trig-*.json")):
            row = json.loads(path.read_text())
            results[path.name.rsplit(".", 2)[0]].append(row["loaded"])
            usd += row["usd"] or 0
        print(json.dumps({"set": saved.parent.name, **json.loads(saved.read_text()), "usd": round(usd, 2),
                          "failed": len(list(saved.parent.glob("*.failed"))), **summarize(results)}, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    go = actions.add_parser("run", help="start client sessions (spends model usage)")
    go.add_argument("out", type=Path)
    go.add_argument("--client", choices=sorted(MODELS), required=True)
    go.add_argument("--prompts", choices=("trigger", "holdout"), required=True)
    go.add_argument("--label", default="current", help="name for this wording (default: current)")
    go.add_argument("--model")
    go.add_argument("--binary", help="path to the client, when the one on PATH is too old")
    go.add_argument("--runs", type=int, default=1)
    go.add_argument("--jobs", type=int, default=1, help="sessions at once (default: 1; more can time out)")
    go.add_argument("--codex-descriptions", action="store_true",
                    help="show skill descriptions to the model, which Codex 0.176.0 and later hide by default")
    go.add_argument("--only", help="run only prompts whose name matches this pattern")
    go.add_argument("--max-usd", type=float, help="start no new probe after this estimated spend (Claude only)")
    go.set_defaults(call=run)
    show = actions.add_parser("report", help="summarize saved results")
    show.add_argument("out", type=Path)
    show.set_defaults(call=report)
    args = parser.parse_args(argv)
    return args.call(args)


if __name__ == "__main__":
    sys.exit(main())
