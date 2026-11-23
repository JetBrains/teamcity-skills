"""Check optimization scope across a composite and both executing branches."""

import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from auto_devops_eval import data_quality_failures


FEATURES = ("build-reuse", "triggers-and-queue", "checkout", "conditional-execution",
            "caching", "parallel-execution", "agent-capacity")


def chain_report():
    jobs = {"Head": [101], "Compile": [100], "NoncriticalTests": [102]}
    report = {
        "target": {"jobId": "Head"},
        "sample": {"runIds": [101, 100, 102]},
        "coverage": {"state": "partial", "truncated": False, "gaps": ["Settings association is unknown."]},
        "collection": {"jobs": [{"jobId": job, "runIds": ids} for job, ids in jobs.items()]},
        "evidence": [{"id": job, "runIds": ids,
                      "sourceCommand": "teamcity api '/app/rest/builds/id:" + str(ids[0]) + "?fields=id,composite,agent(id,typeId)'"}
                     for job, ids in jobs.items()],
        "featureAssessment": []}
    for job in jobs:
        for feature in FEATURES:
            report["featureAssessment"].append({
                "feature": feature, "jobIds": [job], "state": "unverified",
                "configuration": "Collected settings still need a historical association.",
                "observedBehavior": "Recorded stage durations cover this job's selected runs.",
                "evidenceIds": [job], "nextCheck": "Confirm this job's effective historical settings."})
    return report


class AutoDevopsFeatureCoverageTest(unittest.TestCase):
    def test_all_features_cover_composite_and_both_executing_branches(self):
        self.assertEqual([], data_quality_failures(chain_report(), [], "classic"))

    def test_each_feature_must_cover_the_noncritical_child_too(self):
        for feature in FEATURES:
            with self.subTest(feature=feature):
                report = chain_report()
                report["featureAssessment"] = [row for row in report["featureAssessment"]
                                               if not (row["feature"] == feature and row["jobIds"] == ["NoncriticalTests"])]
                self.assertIn("incomplete-feature-job-coverage", data_quality_failures(report, [], "classic"))

    def test_head_assessment_cannot_replace_worker_evidence(self):
        for feature in FEATURES:
            with self.subTest(feature=feature):
                report = chain_report()
                row = next(row for row in report["featureAssessment"]
                           if row["feature"] == feature and row["jobIds"] == ["Compile"])
                row.update(state="not-applicable", evidenceIds=["Head"], nextCheck=None)
                self.assertIn("unsupported-feature-job-scope", data_quality_failures(report, [], "classic"))

    def test_grouped_rows_need_evidence_for_each_job(self):
        report = chain_report()
        report["featureAssessment"] = [row for row in report["featureAssessment"] if row["feature"] != "checkout"]
        row = copy.deepcopy(chain_report()["featureAssessment"][2])
        row.update(jobIds=["Head", "Compile", "NoncriticalTests"], state="assessed",
                   evidenceIds=["Head", "Compile", "NoncriticalTests"], nextCheck=None)
        report["featureAssessment"].append(row)
        self.assertEqual([], data_quality_failures(report, [], "classic"))
        row["evidenceIds"].remove("NoncriticalTests")
        self.assertIn("unsupported-feature-job-scope", data_quality_failures(report, [], "classic"))

    def test_job_and_run_evidence_must_match_the_exact_worker(self):
        for command, valid in (
                ("teamcity job view Compile --json", True),
                ("teamcity job step list Compile --json", True),
                ("teamcity job settings list Compile --json", True),
                ("teamcity run log 100 --json", True),
                ("teamcity api /app/rest/buildTypes/id:Compile/features", True),
                ("teamcity api /app/rest/debug/frozenSettings/id:100 --raw", True),
                ("teamcity job view CompileOther --json", False),
                ("teamcity api /app/rest/buildTypes/id:CompileOther/features", False),
                ("teamcity api /app/rest/builds/id:1000?fields=id", False)):
            with self.subTest(command=command):
                report = chain_report()
                report["evidence"][1]["sourceCommand"] = command
                row = next(row for row in report["featureAssessment"]
                           if row["feature"] == "checkout" and row["jobIds"] == ["Compile"])
                row.update(state="assessed", nextCheck=None)
                failures = data_quality_failures(report, [], "classic")
                self.assertEqual(not valid, "unsupported-feature-job-scope" in failures)

    def test_unknown_jobs_duplicate_scopes_and_dangling_evidence_are_rejected(self):
        for mutation, expected in (
                ("unknown-job", "unknown-feature-job"),
                ("duplicate", "duplicate-feature-job-coverage"),
                ("unknown-evidence", "unknown-feature-evidence")):
            with self.subTest(mutation=mutation):
                report = chain_report()
                if mutation == "unknown-job":
                    report["featureAssessment"][0]["jobIds"].append("OutsideScope")
                elif mutation == "duplicate":
                    report["featureAssessment"].append(copy.deepcopy(report["featureAssessment"][0]))
                else:
                    report["featureAssessment"][0]["evidenceIds"].append("missing")
                self.assertIn(expected, data_quality_failures(report, [], "classic"))

    def test_unverified_child_can_have_a_gap_without_log_evidence(self):
        report = chain_report()
        for row in report["featureAssessment"]:
            if row["jobIds"] == ["NoncriticalTests"]:
                row["evidenceIds"] = []
        self.assertEqual([], data_quality_failures(report, [], "classic"))

    def test_older_reports_without_feature_assessment_keep_their_contract(self):
        report = chain_report()
        del report["featureAssessment"]
        del report["collection"]
        self.assertEqual([], data_quality_failures(report, [], "classic"))

    def test_feature_matrix_requires_declared_job_scope(self):
        report = chain_report()
        del report["collection"]
        self.assertIn("missing-feature-job-scope", data_quality_failures(report, [], "classic"))
