"""Exercise the local admin report as a presentation of validated decision data."""

import base64
import copy
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_auto_devops_admin_options import admin_report, investigation_report

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/auto-devops/scripts"
sys.path.insert(0, str(SCRIPTS))
import render_report


class Elements(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.text = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, value):
        self.text.append(value)


class AutoDevopsRendererTest(unittest.TestCase):
    def test_decisions_are_visible_and_output_is_deterministic(self):
        report = admin_report()
        page = render_report.render(report)
        self.assertEqual(page, render_report.render(copy.deepcopy(report)))
        parsed = Elements(page)
        text = " ".join(parsed.text)
        item = report["recommendations"][0]
        for value in (report["summary"]["text"], item["problem"], item["priorityReason"],
                      item["proposedChange"], item["scope"]["reason"], item["alternativesReason"],
                      item["rollback"]["reason"], item["changes"][0]["location"]["path"],
                      item["expectedImpact"]["reason"], item["expectedImpact"]["monetaryCost"]["reason"],
                      *item["manualVerification"], *item["tradeoffs"], *item["rollback"]["steps"]):
            self.assertIn(value, text)
        for key in ("currentValue", "proposedValue"):
            self.assertIn(item["changes"][0][key]["reason"], text)

    def test_investigations_and_ready_options_have_distinct_sections(self):
        report = investigation_report()
        ready = copy.deepcopy(admin_report()["recommendations"][0])
        ready.update(id="second", rank=2)
        report["recommendations"].append(ready)
        report["recommendations"][0]["alternatives"] = ["second"]
        page = render_report.render(report)
        # Inspect the generated document, not row ordering in the input.
        groups = page.split('<section class="option-group">')[1:]
        self.assertEqual(2, len(groups))
        self.assertIn('id="option-2"', groups[0])
        self.assertNotIn('id="option-1"', groups[0])
        self.assertIn('id="option-1"', groups[1])
        for check in report["recommendations"][0]["prerequisites"]:
            self.assertIn(check["check"], " ".join(Elements(page).text))
            self.assertIn(check["nextAction"], " ".join(Elements(page).text))

    def test_value_types_and_absence_are_not_conflated(self):
        for state, value in (("known", None), ("known", False), ("known", 0), ("known", "0"),
                             ("known", {"enabled": False}), ("absent", None), ("unknown", None)):
            with self.subTest(state=state, value=value):
                result = render_report.ReportPage(admin_report()).setting_value(
                    {"state": state, "value": value, "inheritance": "unknown", "reason": "value reason", "evidenceIds": []}, "value")
                parser = Elements(result)
                code_nodes = [attrs for tag, attrs in parser.tags if tag == "code"]
                self.assertEqual(state == "known", bool(code_nodes))
                if state == "known":
                    self.assertIn(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2), parser.text)

    def test_multiline_strings_are_readable_without_losing_their_type(self):
        report = admin_report()
        value = report["recommendations"][0]["changes"][0]["currentValue"]
        value["value"] = '+:src => .\n-:src/generated'
        parsed = Elements(render_report.render(report))
        self.assertIn(value["value"], parsed.text)
        self.assertIn("Type: string", parsed.text)

    def test_server_scope_is_rendered_once_with_affected_jobs(self):
        report = admin_report()
        second = copy.deepcopy(report["collection"]["jobs"][0])
        second.update(jobId="Second_Job", name="Second job")
        report["collection"]["jobs"].append(second)
        row = copy.deepcopy(report["bestPracticeAssessment"][0])
        marker = "Server engine not established."
        row.update(checkId="server-database", scope="server", jobIds=["Example_Verify", "Second_Job"],
                   configuration=marker, state="unverified", recommendationIds=[], nextCheck="Confirm the database engine.")
        report["bestPracticeAssessment"].append(row)
        report["coverage"].update(state="partial", gaps=[marker])
        parsed = Elements(render_report.render(report))
        # One assessment plus the intentional coverage-gap mention, never one per job.
        self.assertEqual(2, parsed.text.count(marker))
        job_anchors = [attrs["id"] for tag, attrs in parsed.tags if tag == "details" and attrs.get("id", "").startswith("job-")]
        self.assertEqual(2, len(job_anchors))

    def test_no_options_remains_useful_for_none_partial_and_blocked(self):
        for coverage, conclusion in (("complete", "none"), ("partial", "insufficient-evidence"),
                                     ("blocked", "insufficient-evidence")):
            with self.subTest(coverage=coverage):
                report = admin_report()
                report.update(recommendations=[], conclusion=conclusion)
                report["summary"]["startingRecommendationIds"] = []
                report["coverage"].update(state=coverage, gaps=["Settings evidence is missing."])
                report["bestPracticeAssessment"][0].update(state="unverified", recommendationIds=[], nextCheck="Read missing settings.")
                if coverage == "complete":
                    report["bestPracticeAssessment"][0].update(state="satisfied", nextCheck=None)
                    report["coverage"].update(truncated=False, gaps=[])
                    report["collection"]["usage"]["breadthComplete"] = True
                page = render_report.render(report)
                self.assertIn(report["summary"]["text"], " ".join(Elements(page).text))
                self.assertNotIn('<article class="option"', page)

    def test_arbitrary_text_cannot_create_markup_or_attribute_handlers(self):
        report = admin_report()
        payload = '</style><script>alert(1)</script><img src=x onerror="alert(2)">'
        report["summary"]["text"] = payload
        report["recommendations"][0]["title"] = payload
        report["recommendations"][0]["changes"][0]["currentValue"]["value"] = payload
        report["evidence"][0]["sourceCommand"] = payload
        parsed = Elements(render_report.render(report))
        self.assertFalse(any(tag in ("script", "img", "iframe") for tag, _ in parsed.tags))
        self.assertFalse(any(key.startswith("on") for _, attrs in parsed.tags for key in attrs))
        self.assertIn(payload, parsed.text)

    def test_links_are_safe_and_all_local_references_resolve(self):
        report = admin_report()
        report["collection"]["jobs"][0]["url"] = 'https://example.test/config?x="bad"&y=1'
        report["target"]["serverUrl"] = 'javascript:alert(1)'
        parsed = Elements(render_report.render(report))
        identities = [attrs["id"] for _, attrs in parsed.tags if "id" in attrs]
        self.assertEqual(len(identities), len(set(identities)))
        for tag, attrs in parsed.tags:
            if tag != "a":
                continue
            href = attrs["href"]
            if href.startswith("#"):
                self.assertIn(href[1:], identities)
            else:
                self.assertTrue(href.startswith("https://"))
        for value in ('file:///tmp/report', '//example.test', 'https://user:pass@example.test',
                      'https://example.test\n', 'https://[broken', 'data:text/html,test'):
            self.assertFalse(render_report.safe_url(value))

    def test_data_ids_never_become_html_ids(self):
        report = admin_report()
        report["evidence"][0]["id"] = 'job-1" onclick="alert(1)'
        old = '"e1"'
        report = json.loads(json.dumps(report).replace(old, json.dumps(report["evidence"][0]["id"])))
        parsed = Elements(render_report.render(report))
        self.assertTrue(all('"' not in attrs["id"] for _, attrs in parsed.tags if "id" in attrs))
        self.assertFalse(any("onclick" in attrs for _, attrs in parsed.tags))

    def test_no_external_assets_or_scripts_and_css_hash_matches(self):
        page = render_report.render(admin_report())
        parsed = Elements(page)
        self.assertFalse(any(tag in ("script", "link", "img", "iframe", "form", "object") for tag, _ in parsed.tags))
        style = page.split('<style>', 1)[1].split('</style>', 1)[0]
        digest = base64.b64encode(hashlib.sha256(style.encode()).digest()).decode()
        policy = next(attrs["content"] for tag, attrs in parsed.tags if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy")
        self.assertIn("script-src 'none'", policy)
        self.assertIn("'sha256-" + digest + "'", policy)
        for tag, attrs in parsed.tags:
            if tag == "pre":
                self.assertEqual("0", attrs["tabindex"])
                self.assertEqual("region", attrs["role"])
                self.assertTrue(attrs["aria-label"])

    def test_invalid_or_legacy_data_is_not_presented_as_current_decisions(self):
        report = admin_report()
        report["summary"]["startingRecommendationIds"] = ["missing"]
        with self.assertRaises(ValueError):
            render_report.render(report)
        report = admin_report()
        report["schemaVersion"] = 1
        with self.assertRaises(ValueError):
            render_report.render(report)

    def test_impacts_keep_sign_unknown_and_basis(self):
        report = admin_report()
        impact = report["recommendations"][0]["expectedImpact"]
        impact.update(feedbackTimeSeconds=30, aggregateExecutionTimeSeconds=-60, basis="estimate")
        impact["monetaryCost"].update(value=-2, currency="USD")
        text = " ".join(Elements(render_report.render(report)).text)
        self.assertIn("30 seconds saved", text)
        self.assertIn("60 seconds added", text)
        self.assertIn("2 USD saved", text)
        self.assertIn(impact["reason"], text)

    def test_cli_protects_input_and_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.json"
            output = Path(directory) / "output.html"
            source.write_text(json.dumps(admin_report()))
            def invoke(destination, *extra):
                return subprocess.run([sys.executable, str(SCRIPTS / "render_report.py"), str(source), "--output", str(destination), *extra], capture_output=True, text=True)
            self.assertEqual(0, invoke(output).returncode)
            output.write_text("keep")
            self.assertNotEqual(0, invoke(output).returncode)
            self.assertEqual("keep", output.read_text())
            self.assertEqual(0, invoke(output, "--overwrite").returncode)
            original = source.read_bytes()
            self.assertNotEqual(0, invoke(source, "--overwrite").returncode)
            alias = Path(directory) / "alias.html"
            alias.hardlink_to(source)
            self.assertNotEqual(0, invoke(alias, "--overwrite").returncode)
            self.assertEqual(original, source.read_bytes())
            source.write_text('{"schemaVersion":NaN}')
            output.write_text("keep")
            self.assertNotEqual(0, invoke(output, "--overwrite").returncode)
            self.assertEqual("keep", output.read_text())


if __name__ == "__main__":
    unittest.main()
