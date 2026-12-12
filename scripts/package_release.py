#!/usr/bin/env python3
"""Build a deterministic standalone Agent Skill archive with licensing notices."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import json
import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/data-engineering"


def main():
    version = (ROOT / "VERSION").read_text().strip()
    front = yaml.safe_load((SKILL / "SKILL.md").read_text().split("---", 2)[1])
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
    if version != front["metadata"]["version"] or version != plugin["version"]:
        raise SystemExit("Inconsistent release versions")
    out = ROOT / "release-artifacts"
    out.mkdir(exist_ok=True)
    output = out / f"data-engineering-{version}.zip"
    files = {f.name: f for f in (ROOT / "LICENSE", ROOT / "LICENSE-MIT", ROOT / "NOTICE")}
    for file in SKILL.rglob("*"):
        path = file.relative_to(SKILL)
        if file.is_symlink():
            raise SystemExit(f"Unexpected symlink: {path}")
        if file.is_file() and not any(p.startswith(".") or p == "__pycache__" for p in path.parts):
            if file.suffix not in {".yaml", ".json", ".md", ".py", ".txt"}:
                raise SystemExit(f"Unexpected file: {path}")
            files[str(path)] = file
    with ZipFile(output, "w") as bundle:
        for name, file in sorted(files.items()):
            entry = ZipInfo("data-engineering/" + name)
            entry.external_attr = (0o100755 if file.suffix == ".py" else 0o100644) << 16
            bundle.writestr(entry, file.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(output) as bundle:
        if bundle.testzip() or bundle.read("data-engineering/SKILL.md") != (SKILL / "SKILL.md").read_bytes():
            raise SystemExit("Failed archive verification")
    digest = sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n")
    print(output, digest)


if __name__ == "__main__":
    main()
