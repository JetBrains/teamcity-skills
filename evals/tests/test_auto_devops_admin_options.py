"""Check admin-option readiness, scope and delivery independently of estimated savings."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
import subprocess

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))
import auto_devops_eval
from test_auto_devops_review_scope import finding_report


def admin_report():
    report = finding_report()
    report.update(schemaVersion=2, summary={
        "text": "Review the explicit wait step. No time or cost gain is established.",
        "startingRecommendationIds": ["align-chain"]})
    report["collection"]["jobs"][0].update(name="Example Verify", url=None)
    item = report["recommendations"][0]
    item.update(title="Review the explicit wait", problem="The current configuration includes an explicit wait.",
                priorityReason="Review this bounded job change before wider capacity changes.",
                readiness="ready-for-review", prerequisites=[], alternatives=[],
                alternativesReason="Keeping the current settings is the comparison baseline.",
                scope={"jobIds": ["Example_Verify"], "impactBeyondSelection": "none",
                       "reason": "The edit belongs only to this job.", "evidenceIds": ["e1"]},
                rollback={"state": "specified", "steps": ["Restore the recorded wait-step configuration."],
                          "reason": "Keep the previous configuration for the reviewed trial."},
                changes=[{
                    "id": "remove-wait", "setting": "Explicit wait step", "operation": "remove",
                    "location": {"state": "verified", "kind": "teamcity-settings",
                                 "entityId": "Example_Verify", "path": "Build Steps / explicit wait",
                                 "url": None, "reason": "The current step list identifies the setting.",
                                 "evidenceIds": ["e1"]},
                    "currentValue": {"state": "known", "value": "sleep 120", "inheritance": "local", "evidenceIds": ["e1"],
                                     "reason": "Current configured value; not historical execution time."},
                    "proposedValue": {"state": "specified", "value": None,
                                      "reason": "Remove this step in a separately reviewed trial."}}])
    return report


def investigation_report():
    report = admin_report()
    item = report["recommendations"][0]
    item.update(readiness="needs-investigation", prerequisites=[{
        "id": "wait-purpose", "state": "open", "check": "Establish the required synchronization behavior.",
        "nextAction": "Read the relevant test/setup inputs and explain whether the wait is needed.",
        "evidenceIds": []}])
    item["changes"][0]["proposedValue"].update(state="unresolved", reason="The replacement behavior is not established.")
    return report


class AutoDevopsAdminOptionsTest(unittest.TestCase):
    def setUp(self):
        self.validator = Draft7Validator(json.loads(
            (ROOT / "skills/auto-devops/references/report.schema.json").read_text()))

    def test_ready_change_does_not_require_numeric_savings(self):
        self.validator.validate(admin_report())

    def test_version_two_requires_the_decision_data(self):
        for field in ("scope", "problem", "priorityReason", "readiness", "prerequisites",
                      "changes", "alternatives", "alternativesReason", "rollback"):
            with self.subTest(field=field):
                report = admin_report()
                del report["recommendations"][0][field]
                self.assertFalse(self.validator.is_valid(report))
        report = admin_report()
        del report["summary"]
        self.assertFalse(self.validator.is_valid(report))

    def test_ready_change_rejects_unresolved_decisions(self):
        for field in ("proposal", "current", "inheritance", "location", "scope", "rollback", "prerequisite"):
            with self.subTest(field=field):
                report = admin_report()
                item = report["recommendations"][0]
                change = item["changes"][0]
                if field == "proposal":
                    change["proposedValue"].update(state="unresolved", value=None)
                elif field == "current":
                    change["currentValue"].update(state="unknown", value=None)
                elif field == "inheritance":
                    change["currentValue"]["inheritance"] = "unknown"
                elif field == "location":
                    change["location"].update(state="unresolved", path=None)
                elif field == "scope":
                    item["scope"]["impactBeyondSelection"] = "unknown"
                elif field == "rollback":
                    item["rollback"].update(state="unresolved", steps=[])
                else:
                    item["prerequisites"] = investigation_report()["recommendations"][0]["prerequisites"]
                self.assertFalse(self.validator.is_valid(report))

    def test_investigation_has_a_specific_open_check(self):
        self.validator.validate(investigation_report())
        report = investigation_report()
        report["recommendations"][0]["prerequisites"] = []
        self.assertFalse(self.validator.is_valid(report))

    def test_known_null_and_unknown_values_are_distinct(self):
        report = admin_report()
        report["recommendations"][0]["changes"][0]["currentValue"]["value"] = None
        self.validator.validate(report)
        report["recommendations"][0]["changes"][0]["currentValue"]["state"] = "unknown"
        self.assertFalse(self.validator.is_valid(report))

    def test_current_absence_needs_evidence(self):
        report = admin_report()
        value = report["recommendations"][0]["changes"][0]["currentValue"]
        value.update(state="absent", value=None)
        self.validator.validate(report)
        value["evidenceIds"] = []
        self.assertFalse(self.validator.is_valid(report))

    def test_unknown_edit_location_does_not_invent_a_link(self):
        report = investigation_report()
        location = report["recommendations"][0]["changes"][0]["location"]
        location.update(state="unresolved", kind="unknown", entityId=None, path=None, url=None, evidenceIds=[])
        self.validator.validate(report)
        location.update(state="verified")
        self.assertFalse(self.validator.is_valid(report))
        location.update(state="unresolved", url="javascript:alert(1)")
        self.assertFalse(self.validator.is_valid(report))

    def test_summary_is_useful_without_recommendations(self):
        report = admin_report()
        report.update(conclusion="none", recommendations=[])
        report["bestPracticeAssessment"][0].update(state="satisfied", recommendationIds=[])
        report["summary"].update(text="No supported change was found for the reviewed question.", startingRecommendationIds=[])
        self.validator.validate(report)

    def test_version_one_reports_still_validate(self):
        self.validator.validate(finding_report())

    def test_resolve_scope_summary_alternatives_and_evidence(self):
        self.assertEqual([], auto_devops_eval.decision_failures(admin_report()))
        for field, failure in (("job", "unknown-option-job"), ("summary", "unknown-starting-recommendation"),
                               ("alternative", "unknown-alternative"), ("evidence", "unknown-option-evidence")):
            with self.subTest(field=field):
                report = admin_report()
                item = report["recommendations"][0]
                if field == "job":
                    item["scope"]["jobIds"] = ["Missing_Job"]
                elif field == "summary":
                    report["summary"]["startingRecommendationIds"] = ["missing"]
                elif field == "alternative":
                    item["alternatives"] = ["missing"]
                else:
                    item["changes"][0]["currentValue"]["evidenceIds"] = ["missing"]
                self.assertIn(failure, auto_devops_eval.data_quality_failures(report, [], "classic"))

    def test_duplicate_option_change_and_check_ids_are_rejected(self):
        for field, failure in (("recommendations", "duplicate-option-identity"),
                               ("changes", "duplicate-change-id"), ("prerequisites", "duplicate-prerequisite-id")):
            with self.subTest(field=field):
                report = investigation_report()
                if field == "recommendations":
                    report[field].append(copy.deepcopy(report[field][0]))
                else:
                    values = report["recommendations"][0][field]
                    values.append(copy.deepcopy(values[0]))
                self.assertIn(failure, auto_devops_eval.decision_failures(report))

    def test_generated_job_is_not_an_editable_classic_configuration(self):
        report = admin_report()
        report["yaml"] = {"sources": [], "jobs": [{"pipelineId": "Example_Pipeline", "pipelineRunId": 101,
            "yamlJobId": "compile", "jobId": "Example_Verify", "runId": 101, "sourceIds": [], "evidenceIds": ["e1"]}]}
        self.assertIn("generated-settings-edit", auto_devops_eval.decision_failures(report))

    def run_report(self, report, **kwargs):
        with tempfile.TemporaryDirectory() as name:
            workspace = Path(name)
            agent = workspace / "synthetic-agent.py"
            agent.write_text("import json,os,subprocess\n"
                "subprocess.run([os.environ['AUTO_DEVOPS_CLI'],'job','step','list','Example_Verify','--json'],check=True)\n"
                f"report=json.loads({json.dumps(report)!r})\n"
                "print(json.dumps({'type':'result','is_error':False,'structured_output':{'report':report}}))\n")
            return auto_devops_eval.evaluate(workspace, agent_command=[sys.executable, str(agent)],
                                            focus="best-practices", **kwargs)

    def test_current_contract_reaches_delivery_and_enforces_reference_checks(self):
        result = self.run_report(investigation_report())
        self.assertTrue(result["passed"], result)
        report = investigation_report()
        report["recommendations"][0]["scope"]["jobIds"] = ["Missing_Job"]
        result = self.run_report(report)
        self.assertFalse(result["passed"])
        self.assertIn("unknown-option-job", result["failures"])

    def test_legacy_output_cannot_bypass_the_current_contract(self):
        result = self.run_report(finding_report())
        self.assertFalse(result["passed"])
        self.assertIn("incorrect-report-version", result["failures"])

    def test_bundled_validator_checks_current_legacy_and_broken_reports(self):
        validator = ROOT / "skills/auto-devops/scripts/validate_report.py"
        broken = admin_report()
        broken["summary"]["startingRecommendationIds"] = ["missing"]
        for report, flags, expected in ((admin_report(), [], 0), (finding_report(), [], 1),
                                        (finding_report(), ["--allow-legacy"], 0), (broken, [], 1)):
            with self.subTest(version=report["schemaVersion"], flags=flags, expected=expected), tempfile.TemporaryDirectory() as name:
                path = Path(name) / "report.json"
                path.write_text(json.dumps(report))
                result = subprocess.run([sys.executable, str(validator), str(path), *flags],
                                        capture_output=True, text=True)
                self.assertEqual(expected, result.returncode, result.stderr)
                self.assertEqual(expected == 0, json.loads(result.stdout)["valid"])
