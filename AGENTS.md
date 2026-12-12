# Working on de-skills

The portable package is in `skills/data-engineering/`. Keep shared behavior in
SKILL.md, specific methods under references, templates under assets and
read-only local helpers under scripts. Keep client integrations optional.
The four other skill folders are explicit Claude plugin commands.
Use [CONTRIBUTING.md](CONTRIBUTING.md) for source and behavior checks.

Use Python 3.12. Install `tests/requirements.txt` and `lab/requirements.txt`
in a virtual environment. Run these checks from the repository root.

```sh
python -m unittest discover -s tests -v
python lab/run.py all
python lab/dbt_demo.py
python scripts/check_clients.py
python scripts/package_release.py
```

Keep user logs, evaluation traces, model credentials and local client
settings out of commits. The lab uses synthetic data. Never start paid
evaluations in ordinary PR checks. Follow [the release checklist](docs/release-checklist.md).
