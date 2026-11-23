"""Exercise settings-only reviews without making up performance measurements."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))
import auto_devops_eval


def settings_report():
    report = json.loads((Path(__file__).parent / "fixtures/auto-devops-reports/partial-opportunity.json").read_text())
    report.update(focus="best-practices", conclusion="none", recommendations=[])
    report["coverage"].update(state="complete", truncated=False, gaps=[])
    report["collection"] = {
        "budget": {"maxBytes": 120000, "excerptMaxBytes": 8000, "discoveryReserveBytes": 30000},
        "usage": {"exposedBytes": 0, "breadthComplete": True},
        "jobs": [{"jobId": "Example_Verify", "runIds": [101], "statisticsRunIds": [],
                  "logRunIds": [], "state": "sufficient", "reason": "Current effective settings were read."}],
        "skips": [], "nextReads": []}
    report["bestPracticeAssessment"] = [{
        "checkId": "chain-dependencies", "jobIds": ["Example_Verify"], "state": "satisfied",
        "configuration": "The reviewed chain has explicit revision-synchronized dependencies.",
        "observedBehavior": "The settings-only question is covered; historical performance was not assessed.",
        "evidenceIds": ["e1"], "recommendationIds": [], "nextCheck": None}]
    return report


def finding_report():
    report = settings_report()
    recommendation = json.loads((Path(__file__).parent / "fixtures/auto-devops-reports/partial-opportunity.json").read_text())["recommendations"][0]
    recommendation.update(id="align-chain", title="Synchronize the required upstream build",
                          benefits=["correctness"],
                          proposedChange="Add the required snapshot dependency and preserve the intended trigger behavior.")
    recommendation["expectedImpact"].update(feedbackTimeSeconds=None, aggregateExecutionTimeSeconds=None,
        basis="unknown", reason="The purpose is revision consistency. No time or cost gain is estimated.",
        monetaryCost={"value": None, "currency": None, "reason": "No cost effect was established."})
    report.update(conclusion="opportunity", recommendations=[recommendation])
    report["bestPracticeAssessment"][0].update(state="finding", recommendationIds=["align-chain"],
        configuration="A finish trigger starts a consumer without the required snapshot dependency.",
        observedBehavior="Collected settings do not bind the consumer to the required upstream run.")
    return report


class AutoDevopsReviewScopeSchemaTest(unittest.TestCase):
    def setUp(self):
        self.validator = Draft7Validator(json.loads(
            (ROOT / "skills/auto-devops/references/report.schema.json").read_text()))

    def test_settings_review_does_not_require_performance_data(self):
        self.validator.validate(settings_report())
        report = settings_report()
        report["sample"].update(rootRunIds=[], runIds=[], successfulRootRunIds=[])
        report["collection"]["jobs"][0]["runIds"] = []
        self.validator.validate(report)

    def test_correctness_finding_can_have_unknown_time_and_cost_effects(self):
        self.validator.validate(finding_report())

    def test_database_check_requires_server_scope(self):
        report = settings_report()
        row = report["bestPracticeAssessment"][0]
        row.update(checkId="server-database", scope="server", state="unverified",
                   configuration="The configured database engine is unknown.",
                   observedBehavior="The internal-database health query returned no items; this does not establish an external database.",
                   nextCheck="Ask the administrator to confirm the database type without credentials.")
        report["coverage"].update(state="partial", gaps=["The database engine is unknown."])
        self.validator.validate(report)
        for scope in ("jobs", None):
            with self.subTest(scope=scope):
                if scope is None:
                    del row["scope"]
                else:
                    row["scope"] = scope
                self.assertFalse(self.validator.is_valid(report))

    def test_explicit_focus_requires_the_matching_assessment(self):
        report = settings_report()
        del report["bestPracticeAssessment"]
        self.assertFalse(self.validator.is_valid(report))
        report = settings_report()
        report["focus"] = "both"
        self.assertFalse(self.validator.is_valid(report))
        report["focus"] = "unbounded-audit"
        self.assertFalse(self.validator.is_valid(report))

    def test_unverified_check_is_visible_and_cannot_claim_complete_coverage(self):
        report = settings_report()
        report["bestPracticeAssessment"][0].update(state="unverified", nextCheck="Read the effective inherited dependency settings.")
        self.assertFalse(self.validator.is_valid(report))
        report["coverage"].update(state="partial", gaps=["Inherited settings are inaccessible."])
        self.validator.validate(report)
        report["bestPracticeAssessment"][0]["nextCheck"] = None
        self.assertFalse(self.validator.is_valid(report))

    def test_finding_requires_evidence_action_and_an_opportunity_conclusion(self):
        for mutation in ("no-evidence", "no-action", "none-conclusion"):
            with self.subTest(mutation=mutation):
                report = finding_report()
                if mutation == "no-evidence":
                    report["bestPracticeAssessment"][0]["evidenceIds"] = []
                elif mutation == "no-action":
                    report["bestPracticeAssessment"][0]["recommendationIds"] = []
                else:
                    report.update(conclusion="none", recommendations=[])
                self.assertFalse(self.validator.is_valid(report))

    def test_unknown_benefit_is_rejected_without_changing_old_reports(self):
        report = finding_report()
        report["recommendations"][0]["benefits"] = ["guaranteed-savings"]
        self.assertFalse(self.validator.is_valid(report))
        for path in (Path(__file__).parent / "fixtures/auto-devops-reports").glob("*.json"):
            with self.subTest(path=path.name):
                self.validator.validate(json.loads(path.read_text()))


class AutoDevopsReviewEvidenceTest(unittest.TestCase):
    def run_report(self, report, focus="best-practices"):
        with tempfile.TemporaryDirectory() as name:
            workspace = Path(name)
            agent = workspace / "synthetic-agent.py"
            agent.write_text(
                "import json,os,subprocess\n"
                "subprocess.run([os.environ['AUTO_DEVOPS_CLI'],'job','step','list','Example_Verify','--json'],check=True)\n"
                f"report=json.loads({json.dumps(report)!r})\n"
                "print(json.dumps({'type':'result','is_error':False,'total_cost_usd':0,'structured_output':{'report':report}}))\n")
            return auto_devops_eval.evaluate(workspace, agent_command=[sys.executable, str(agent)],
                                            scenario="classic", focus=focus, report_version=1)

    def test_settings_only_report_reaches_delivery_without_performance_calculators(self):
        result = self.run_report(finding_report())
        self.assertTrue(result["passed"], result)

    def test_optimization_request_cannot_be_bypassed_by_a_settings_report(self):
        result = self.run_report(finding_report(), focus="optimization")
        self.assertFalse(result["passed"])
        self.assertIn("incorrect-review-focus", result["failures"])

    def test_settings_focus_does_not_bypass_numeric_timing_validation(self):
        report = settings_report()
        report["timing"] = {
            "distinctRunIds": [101], "aggregateExecutionSeconds": 180,
            "evidenceIds": ["e1"], "method": "A numeric claim without calculator evidence.",
            "roots": [{"runId": 101, "feedbackElapsedSeconds": 485, "queuedToStartSeconds": 305,
                       "dependencyReadyDelaySeconds": None, "agentQueueSeconds": None,
                       "evidenceIds": ["e1"], "reason": "Only selected-run timestamps are claimed."}]}
        result = self.run_report(report)
        self.assertFalse(result["passed"])
        self.assertIn("missing-timing-calculation", result["failures"])

    def test_settings_only_scope_does_not_force_statistics_breadth(self):
        self.assertEqual([], auto_devops_eval.adaptive_collection_failures(settings_report(), []))
        for focus in (None, "optimization", "both"):
            with self.subTest(focus=focus):
                report = settings_report()
                if focus is None:
                    del report["focus"]
                else:
                    report["focus"] = focus
                self.assertIn("statistics-breadth-skipped",
                              auto_devops_eval.adaptive_collection_failures(report, []))

    def test_settings_review_still_enforces_job_scope_and_log_budget(self):
        report = settings_report()
        report["collection"]["jobs"][0]["runIds"] = []
        self.assertIn("incorrect-job-coverage", auto_devops_eval.adaptive_collection_failures(report, []))
        report = settings_report()
        report["collection"]["usage"]["exposedBytes"] = 120001
        self.assertIn("evidence-budget-exceeded", auto_devops_eval.adaptive_collection_failures(report, []))

    def test_best_practice_findings_must_resolve_jobs_evidence_and_actions(self):
        self.assertEqual([], auto_devops_eval.review_failures(finding_report()))
        for field, failure in (("jobIds", "unknown-best-practice-job"),
                               ("evidenceIds", "unknown-best-practice-evidence"),
                               ("recommendationIds", "unknown-best-practice-recommendation")):
            with self.subTest(field=field):
                report = finding_report()
                report["bestPracticeAssessment"][0][field] = ["missing"]
                self.assertIn(failure, auto_devops_eval.data_quality_failures(report, [], "classic"))

    def test_unscoped_review_cannot_claim_a_known_job(self):
        report = settings_report()
        del report["collection"]
        self.assertIn("missing-best-practice-job-scope", auto_devops_eval.review_failures(report))
