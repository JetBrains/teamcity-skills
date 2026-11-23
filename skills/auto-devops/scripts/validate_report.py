#!/usr/bin/env python3
"""Validate a local report without contacting TeamCity or changing settings."""

import argparse
import json
from pathlib import Path

from jsonschema import Draft7Validator

CURRENT_VERSION = 2
SCHEMA_PATH = Path(__file__).resolve().parents[1] / "references/report.schema.json"


def decision_failures(report):
    """Resolve option references; structural readiness rules live in the schema."""
    if report.get("schemaVersion") != CURRENT_VERSION:
        return []
    options = report["recommendations"]
    identities = [item["id"] for item in options]
    ranks = [item["rank"] for item in options]
    known = set(identities)
    jobs = {item["jobId"] for item in report["collection"]["jobs"]}
    evidence = {item["id"] for item in report["evidence"]}
    generated = {item["jobId"] for item in report.get("yaml", {}).get("jobs", [])}
    failures = []
    if len(evidence) != len(report["evidence"]):
        failures.append("duplicate-evidence-id")
    if len(jobs) != len(report["collection"]["jobs"]):
        failures.append("duplicate-option-job-scope")
    if len(known) != len(identities) or len(set(ranks)) != len(ranks):
        failures.append("duplicate-option-identity")
    if not set(report["summary"]["startingRecommendationIds"]).issubset(known):
        failures.append("unknown-starting-recommendation")

    def evidence_references(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key == "evidenceIds" and not set(child).issubset(evidence):
                    failures.append("unknown-option-evidence")
                else:
                    evidence_references(child)
        elif isinstance(value, list):
            for child in value:
                evidence_references(child)

    for item in options:
        if not set(item["scope"]["jobIds"]).issubset(jobs):
            failures.append("unknown-option-job")
        alternatives = set(item["alternatives"])
        if not alternatives.issubset(known):
            failures.append("unknown-alternative")
        if item["id"] in alternatives:
            failures.append("self-alternative")
        for field, failure in (("changes", "duplicate-change-id"),
                               ("prerequisites", "duplicate-prerequisite-id")):
            ids = [row["id"] for row in item[field]]
            if len(ids) != len(set(ids)):
                failures.append(failure)
        for change in item["changes"]:
            location = change["location"]
            if location["kind"] == "teamcity-settings" and location["entityId"] in generated:
                failures.append("generated-settings-edit")
        evidence_references(item)
    for row in report.get("featureAssessment", []) + report.get("bestPracticeAssessment", []):
        if not set(row["jobIds"]).issubset(jobs):
            failures.append("unknown-assessment-job")
        if not set(row.get("recommendationIds", [])).issubset(known):
            failures.append("unknown-assessment-option")
        evidence_references(row)
    return list(dict.fromkeys(failures))


def validation_failures(report, allow_legacy=False):
    validator = Draft7Validator(json.loads(SCHEMA_PATH.read_text()))
    structural = list(validator.iter_errors(report))
    if structural:
        return ["schema: " + "/".join(map(str, error.absolute_path)) + ": " + error.message
                for error in structural]
    failures = []
    if not allow_legacy and report["schemaVersion"] != CURRENT_VERSION:
        failures.append("incorrect-report-version")
    failures.extend(decision_failures(report))
    return failures


def reject_constant(value):
    raise ValueError("Non-finite JSON number: " + value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--allow-legacy", action="store_true", help="Accept a saved version-one report without upgrading it.")
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(), parse_constant=reject_constant)
        failures = validation_failures(report, allow_legacy=args.allow_legacy)
    except (OSError, ValueError) as error:
        failures = [str(error)]
    print(json.dumps({"valid": not failures, "failures": failures}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
