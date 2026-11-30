"""Format findings as SARIF 2.1.0, for GitHub code scanning and other SARIF readers."""

from __future__ import annotations

import hashlib
import json

from cq_measure.reporting.findings import Finding

SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
TOOL_URL = "https://github.com/gener8v/gener8v.guidelines.code-quality"
LEVELS = {"fail": "error", "warn": "warning"}


def render_sarif(findings: list[Finding], checks: dict, rules: dict, version: str) -> str:
    """Return one SARIF run. `checks` is the `checks` configuration, `rules` the rule titles and links by number."""
    rule_ids = sorted({finding.check for finding in findings})
    driver = {
        "name": "cq-measure",
        "version": version,
        "informationUri": TOOL_URL,
        "rules": [_rule(check_id, checks.get(check_id, {}), rules) for check_id in rule_ids],
    }
    index = {check_id: position for position, check_id in enumerate(rule_ids)}
    results = [_result(finding, index[finding.check]) for finding in findings]
    log = {"$schema": SCHEMA, "version": "2.1.0", "runs": [{"tool": {"driver": driver}, "results": results}]}
    return json.dumps(log, indent=2) + "\n"


def _rule(check_id: str, spec: dict, rules: dict) -> dict:
    number = spec.get("rule")
    rule = rules.get(number, {}) if number else {}
    title = f"Rule {number}: {rule['title']}" if rule else check_id
    entry = {
        "id": check_id,
        "name": check_id,
        "shortDescription": {"text": title},
        "helpUri": rule.get("url", TOOL_URL),
        "properties": {"rule": number},
    }
    level = LEVELS.get(spec.get("severity", ""))
    if level:
        entry["defaultConfiguration"] = {"level": level}
    return entry


def _result(finding: Finding, rule_index: int) -> dict:
    location = {"artifactLocation": {"uri": finding.path, "uriBaseId": "%SRCROOT%"}}
    if finding.line is not None:
        location["region"] = {"startLine": finding.line}
    return {
        "ruleId": finding.check,
        "ruleIndex": rule_index,
        "level": LEVELS.get(finding.severity, "note"),
        "message": {"text": finding.message},
        "locations": [{"physicalLocation": location}],
        "partialFingerprints": {"cqMeasure/v1": _fingerprint(finding)},
    }


def _fingerprint(finding: Finding) -> str:
    """Identify a finding without its line, so that GitHub matches it after lines move."""
    text = f"{finding.path}\0{finding.check}\0{finding.message}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]
