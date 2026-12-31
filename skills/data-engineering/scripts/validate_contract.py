#!/usr/bin/env python3
"""Validate an ODCS data contract against the official JSON Schema, plus practical checks.

Structural validation uses the bundled official ODCS v3.2.0 JSON Schema
(assets/odcs-json-schema-v3.2.0.json). On top of it, the script reports what makes a
contract usable in practice: unresolved template placeholders (errors), and missing grain,
keys, owner, support route, or freshness SLA (warnings).

Requires PyYAML and jsonschema (see scripts/requirements.txt).

Exit codes: 0 valid, 1 invalid, 2 usage or environment error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_SCHEMA = SCRIPT_DIR.parent / "assets" / "odcs-json-schema-v3.2.0.json"
PLACEHOLDER = re.compile(r"<[^<>\n]+>")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("contract", help="ODCS YAML contract")
    parser.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="JSON Schema to validate against")
    parser.add_argument("--allow-placeholders", action="store_true", help="Report placeholders as warnings")
    parser.add_argument("--json", action="store_true", dest="json_output", help="Emit a JSON result")
    return parser.parse_args(argv)


def find_placeholders(value: Any, location: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(value, str) and PLACEHOLDER.search(value):
        found.append(location or "/")
    elif isinstance(value, dict):
        for key, child in value.items():
            found.extend(find_placeholders(child, f"{location}/{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(find_placeholders(child, f"{location}/{index}"))
    return found


def practical_checks(contract: dict) -> list[str]:
    warnings: list[str] = []
    schemas = contract.get("schema") or []
    if not schemas:
        warnings.append("schema: no datasets described")
    for index, model in enumerate(schemas):
        if not isinstance(model, dict):
            continue
        where = f"schema/{index} ({model.get('name', '?')})"
        if not model.get("dataGranularityDescription"):
            warnings.append(f"{where}: dataGranularityDescription (grain) is missing")
        properties = [p for p in model.get("properties") or [] if isinstance(p, dict)]
        names = [p.get("name") for p in properties]
        duplicates = sorted({n for n in names if n and names.count(n) > 1})
        if duplicates:
            warnings.append(f"{where}: duplicate property names {duplicates}")
        if properties and not any(p.get("primaryKey") for p in properties):
            warnings.append(f"{where}: no primaryKey property; state keyless or append-only semantics explicitly")
        unclassified = [p.get("name") for p in properties if not p.get("classification")]
        if unclassified:
            warnings.append(f"{where}: properties without classification: {unclassified[:10]}")
    team = contract.get("team")
    if not team:
        warnings.append("team: ownership is missing")
    elif isinstance(team, list):
        warnings.append("team: the array form is deprecated since ODCS v3.1.0; use a team object with members")
    if not contract.get("support"):
        warnings.append("support: no support channel")
    sla = [s.get("property") for s in contract.get("slaProperties") or [] if isinstance(s, dict)]
    if not any(p in ("latency", "frequency", "timeOfAvailability") for p in sla):
        warnings.append("slaProperties: no freshness-related SLA (latency, frequency, or timeOfAvailability)")
    return warnings


def validate(contract_path: Path, schema_path: Path, allow_placeholders: bool) -> dict:
    try:
        import jsonschema
        import yaml
    except ImportError as exc:  # pragma: no cover - environment problem
        raise SystemExit(f"error: {exc.name} is required: pip install -r scripts/requirements.txt") from exc

    result: dict = {"contract": str(contract_path), "schema": str(schema_path), "valid": False,
                    "errors": [], "warnings": []}
    try:
        contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        result["errors"].append(f"cannot read YAML: {exc}")
        return result
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        result["errors"].append(f"cannot read schema: {exc}")
        return result
    if not isinstance(contract, dict):
        result["errors"].append("contract root must be a mapping")
        return result

    validator_cls = jsonschema.validators.validator_for(schema, default=jsonschema.Draft201909Validator)
    for error in sorted(validator_cls(schema).iter_errors(contract), key=lambda e: list(e.absolute_path)):
        location = "/" + "/".join(str(part) for part in error.absolute_path)
        result["errors"].append(f"{location}: {error.message[:300]}")

    placeholders = find_placeholders(contract)
    if placeholders:
        message = f"unresolved placeholders at {placeholders[:10]}" + (" …" if len(placeholders) > 10 else "")
        (result["warnings"] if allow_placeholders else result["errors"]).append(message)

    result["warnings"].extend(practical_checks(contract))
    api_version = contract.get("apiVersion")
    if api_version and api_version != "v3.2.0" and schema_path == DEFAULT_SCHEMA:
        result["warnings"].append(f"contract declares {api_version}; validated against the bundled v3.2.0 schema")
    result["valid"] = not result["errors"]
    return result


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    contract_path, schema_path = Path(args.contract).resolve(), Path(args.schema).resolve()
    if not contract_path.is_file():
        print(f"error: {contract_path} not found", file=sys.stderr)
        return 2
    result = validate(contract_path, schema_path, args.allow_placeholders)
    if args.json_output:
        print(json.dumps(result, indent=2))
    else:
        print("VALID" if result["valid"] else "INVALID")
        for error in result["errors"]:
            print(f"ERROR: {error}")
        for warning in result["warnings"]:
            print(f"WARN: {warning}")
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
