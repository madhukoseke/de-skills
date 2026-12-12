#!/usr/bin/env python3
"""Exercise local discovery and plugin validation. No model calls or user installs."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]


def check_codex():
    with tempfile.TemporaryDirectory(prefix="de-discovery-") as tmp:
        project = Path(tmp).resolve()
        dest = project / ".agents/skills/data-engineering"
        shutil.copytree(ROOT / "skills/data-engineering", dest, ignore=shutil.ignore_patterns("__pycache__"))
        with subprocess.Popen(["codex", "app-server"], cwd=project, text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as server:
            def send(method, params, seq=None):
                msg = {"method": method, "params": params}
                if seq is not None:
                    msg["id"] = seq
                server.stdin.write(json.dumps(msg) + "\n")
                server.stdin.flush()
                if seq is not None:
                    for line in server.stdout:
                        response = json.loads(line)
                        if response.get("id") == seq:
                            if "error" in response:
                                raise RuntimeError(response["error"])
                            return response["result"]
                    raise RuntimeError("Codex stopped before responding")

            timeout = threading.Timer(30, server.kill)
            timeout.start()
            try:
                send("initialize", {"clientInfo": {"name": "de-check", "version": "1.0.0"}}, 1)
                send("initialized", {})
                listed = send("skills/list", {"cwds": [str(project)], "forceReload": True}, 2)
                matches = [s for row in listed["data"] for s in row["skills"]
                           if s["name"] == dest.name and Path(s["path"]).resolve() == dest / "SKILL.md"
                           and s.get("enabled", True)]
                if len(matches) != 1:
                    raise RuntimeError("Codex could not discover the temporary project skill")
                print("PASS — Codex discovered the portable skill from a fresh project.")
            finally:
                timeout.cancel()
                server.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=["all", "codex", "claude"], default="all", nargs="?")
    client = parser.parse_args().client
    if client in ("codex", "all"):
        check_codex()
    if client in ("claude", "all"):
        for part in [".claude-plugin/plugin.json", "skills", "agents", "."]:
            subprocess.run(["claude", "plugin", "validate", "--strict", part], cwd=ROOT,
                           stdin=subprocess.DEVNULL, check=True, timeout=90)


if __name__ == "__main__":
    main()
