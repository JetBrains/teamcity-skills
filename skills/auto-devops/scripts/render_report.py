#!/usr/bin/env python3
"""Render a validated version-two report as standalone, offline HTML.

Usage: python render_report.py REPORT.json --output REPORT.html [--overwrite]
Requires the same jsonschema dependency as validate_report.py.
"""

import argparse
import base64
from collections import Counter, defaultdict
import hashlib
import html
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

from validate_report import reject_constant, validation_failures


LABELS = {
    "ready-for-review": "Ready for review", "needs-investigation": "Needs investigation",
    "opportunity": "Options found", "none": "No supported change found",
    "insufficient-evidence": "Insufficient evidence for a recommendation",
    "complete": "Complete", "partial": "Partial", "blocked": "Blocked",
    "assessed": "Assessed", "satisfied": "Satisfied", "finding": "Finding",
    "unverified": "Unverified", "not-applicable": "Not applicable",
}
STYLE_PATH = Path(__file__).resolve().parents[1] / "assets/report.css"


def esc(value):
    return html.escape(str(value), quote=True)


def label(value):
    return LABELS.get(value, value.replace("-", " ").capitalize())


def badge(value):
    return f'<span class="badge {esc(value)}">{esc(label(value))}</span>'


def paragraph(value, css=""):
    return f'<p class="{esc(css)}">{esc(value)}</p>'


def listing(values, ordered=False):
    tag = "ol" if ordered else "ul"
    return f'<{tag}>' + "".join(f'<li>{value}</li>' for value in values) + f'</{tag}>'


def safe_url(value):
    """Only explicit web URLs may become links; local paths stay plain text."""
    if not value or any(char.isspace() or ord(char) < 32 for char in value):
        return False
    try:
        url = urlsplit(value)
        return (url.scheme in ("http", "https") and bool(url.hostname)
                and url.username is None and url.password is None)
    except ValueError:
        return False


def web_link(text, url):
    if safe_url(url):
        return f'<a href="{esc(url)}" rel="noreferrer">{esc(text)}</a>'
    return esc(text)


def code(value, name):
    return (f'<pre tabindex="0" role="region" aria-label="{esc(name)}">'
            f'<code>{esc(value)}</code></pre>')


def json_block(value, name):
    return code(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), name)


def disclosure(title, content, identity=None):
    attribute = f' id="{esc(identity)}"' if identity else ""
    return f'<details{attribute}><summary>{esc(title)}</summary><div class="detail-body">{content}</div></details>'


class ReportPage:
    def __init__(self, report):
        self.data = report
        self.options = {row["id"]: row for row in report["recommendations"]}
        self.jobs = {row["jobId"]: row for row in report["collection"]["jobs"]}
        # Report IDs are data, never HTML IDs. Separate namespaces also avoid collisions.
        self.anchors = {}
        for kind, ids in (("option", self.options), ("job", self.jobs),
                          ("evidence", [row["id"] for row in report["evidence"]])):
            for index, identity in enumerate(ids, 1):
                self.anchors[kind, identity] = f"{kind}-{index}"

    def reference(self, kind, identity, text=None):
        anchor = self.anchors.get((kind, identity))
        text = identity if text is None else text
        if anchor:
            return f'<a href="#{anchor}">{esc(text)}</a>'
        return esc(text) + ' <span class="muted">(reference unavailable)</span>'

    def job_refs(self, ids):
        return listing(self.reference("job", identity, self.jobs.get(identity, {}).get("name") or identity)
                       for identity in ids)

    def evidence_refs(self, ids):
        if not ids:
            return paragraph("No evidence cited.", "muted")
        return '<p class="references">Evidence: ' + ", ".join(
            self.reference("evidence", identity) for identity in ids) + '</p>'

    def option_refs(self, ids):
        return listing(self.reference("option", identity, self.options[identity]["title"])
                       for identity in ids)

    def setting_value(self, value, name):
        state = value["state"]
        content = paragraph(label(state))
        if state in ("known", "specified"):
            # Strings keep their line breaks, with an explicit type to distinguish "0" from 0.
            if isinstance(value["value"], str):
                content += paragraph("Type: string") + code(value["value"], name)
            else:
                content += json_block(value["value"], name)
        if "inheritance" in value:
            content += paragraph("Inheritance: " + label(value["inheritance"]))
        content += paragraph(value["reason"])
        if "evidenceIds" in value:
            content += self.evidence_refs(value["evidenceIds"])
        return content

    def change(self, row):
        location = row["location"]
        content = f'<h4>{esc(row["setting"])}</h4>' + paragraph("Operation: " + row["operation"])
        content += '<div class="values"><section><h5>Current value</h5>'
        content += self.setting_value(row["currentValue"], "Current value: " + row["setting"])
        content += '</section><section><h5>Proposed value</h5>'
        content += self.setting_value(row["proposedValue"], "Proposed value: " + row["setting"])
        content += '</section></div><h5>Where to change it</h5>'
        content += paragraph(label(location["state"]) + " · " + label(location["kind"]))
        for key, title in (("entityId", "Owner"), ("path", "Path")):
            if location[key] is not None:
                content += paragraph(title + ": " + location[key])
        if location["url"]:
            content += '<p>' + web_link("Open edit source", location["url"]) + '</p>'
        content += paragraph(location["reason"]) + self.evidence_refs(location["evidenceIds"])
        return '<section class="change">' + content + '</section>'

    def impact(self, impact):
        content = paragraph("Basis: " + label(impact["basis"]))
        for key, title in (("feedbackTimeSeconds", "Feedback time"),
                           ("aggregateExecutionTimeSeconds", "Aggregate execution time")):
            value = impact[key]
            effect = "Unknown" if value is None else f'{abs(value):g} seconds ' + (
                "saved" if value > 0 else "added" if value < 0 else "change")
            content += paragraph(title + ": " + effect)
        content += paragraph(impact["reason"])
        cost = impact["monetaryCost"]
        effect = "Unknown" if cost["value"] is None else f'{abs(cost["value"]):g} {cost["currency"] or "(currency unknown)"} ' + (
            "added" if cost["value"] > 0 else "saved" if cost["value"] < 0 else "change")
        return content + paragraph("Cost per comparable successful chain: " + effect) + paragraph(cost["reason"])

    def option(self, row):
        content = (f'<article class="option" id="{self.anchors["option", row["id"]]}">'
                   + badge(row["readiness"]) + f'<h3>{row["rank"]}. {esc(row["title"])}</h3>'
                   + paragraph(row["problem"]) + '<h4>Proposed change</h4>'
                   + paragraph(row["proposedChange"]) + paragraph("Benefits: " + ", ".join(row["benefits"]))
                   + '<h4>Why this priority</h4>' + paragraph(row["priorityReason"])
                   + '<h4>Affected configurations</h4>' + self.job_refs(row["scope"]["jobIds"])
                   + paragraph("Impact outside this selection: " + row["scope"]["impactBeyondSelection"])
                   + paragraph(row["scope"]["reason"]) + self.evidence_refs(row["scope"]["evidenceIds"]))
        content += '<h4>Checks before a trial</h4>'
        if not row["prerequisites"]:
            content += paragraph("No open prerequisites are recorded. Review the change before applying it.")
        for check in row["prerequisites"]:
            content += ('<section class="prerequisite">' + paragraph(label(check["state"]) + ": " + check["check"])
                        + paragraph(check["nextAction"]) + self.evidence_refs(check["evidenceIds"]) + '</section>')
        content += "".join(self.change(change) for change in row["changes"])
        content += '<h4>Expected effect</h4>' + self.impact(row["expectedImpact"])
        content += '<h4>Costs and risks</h4>' + listing(esc(value) for value in row["tradeoffs"])
        content += '<h4>Alternatives</h4>' + self.option_refs(row["alternatives"]) + paragraph(row["alternativesReason"])
        content += '<h4>Verify the trial</h4>' + listing((esc(value) for value in row["manualVerification"]), ordered=True)
        content += '<h4>Undo the change</h4>' + paragraph(label(row["rollback"]["state"]))
        content += listing((esc(value) for value in row["rollback"]["steps"]), ordered=True) + paragraph(row["rollback"]["reason"])
        content += disclosure("Supporting evidence", self.evidence_refs(row["evidenceIds"]))
        return content + '</article>'

    def assessment(self, category, topic, row):
        content = '<section class="assessment"><h4>' + esc(category + " / " + label(topic)) + '</h4>' + badge(row["state"])
        if row.get("scope"):
            content += paragraph("Scope: " + row["scope"])
        if len(row["jobIds"]) > 1:
            content += disclosure("Shared assessment scope", self.job_refs(row["jobIds"]))
        content += '<h5>Configuration</h5>' + paragraph(row["configuration"])
        content += '<h5>Observed behavior</h5>' + paragraph(row["observedBehavior"])
        if row["nextCheck"]:
            content += '<h5>Next check</h5>' + paragraph(row["nextCheck"])
        return content + self.option_refs(row.get("recommendationIds", [])) + self.evidence_refs(row["evidenceIds"]) + '</section>'

    def assessments(self):
        groups = (("Optimization checks", "featureAssessment", "feature"),
                  ("Best-practice checks", "bestPracticeAssessment", "checkId"))
        summaries = ""
        per_job = defaultdict(list)
        server_rows = []
        for title, field, key in groups:
            rows = self.data.get(field, [])
            if not rows:
                continue
            topics = defaultdict(list)
            for row in rows:
                topics[row[key]].append(row)
                if row.get("scope") == "server":
                    server_rows.append((title, row[key], row))
                    continue
                for identity in row["jobIds"]:
                    per_job[identity].append((title, row[key], row))
            table = '<table><caption>' + esc(title) + '</caption><thead><tr><th scope="col">Topic</th><th scope="col">Recorded assessment rows</th></tr></thead><tbody>'
            for topic, topic_rows in sorted(topics.items()):
                counts = Counter(row["state"] for row in topic_rows)
                table += '<tr><th scope="row">' + esc(label(topic)) + '</th><td>'
                table += ' · '.join(f'{count} {esc(label(state))}' for state, count in sorted(counts.items())) + '</td></tr>'
            summaries += table + '</tbody></table>'
        content = '<section id="checks"><h2>Settings checks</h2>'
        content += paragraph("Counts describe recorded checks, not an efficiency score. Assessed means reviewed; it does not mean optimal. See each job for scope, behavior and missing evidence.", "muted")
        content += summaries or paragraph("No assessment rows were included for this focus.")
        if server_rows:
            content += '<h3>Server-wide checks</h3>'
            for category, topic, row in server_rows:
                content += disclosure(label(topic) + " — " + label(row["state"]), self.assessment(category, topic, row))
        content += '<h3>Per-configuration detail</h3>'
        for identity, job in self.jobs.items():
            name = job["name"] or identity
            details = '<p>' + web_link(name, job["url"]) + '</p>'
            details += paragraph("Job ID: " + identity) + badge(job["state"]) + paragraph(job["reason"])
            details += json_block({key: job[key] for key in ("runIds", "statisticsRunIds", "logRunIds")}, "Collected runs: " + name)
            for category, topic, row in per_job[identity]:
                details += self.assessment(category, topic, row)
            content += disclosure(name + " — " + label(job["state"]), details, self.anchors["job", identity])
        return content + '</section>'

    def render(self):
        report = self.data
        target, sample, coverage = (report[key] for key in ("target", "sample", "coverage"))
        heading = self.jobs.get(target["jobId"], {}).get("name") or target["jobId"]
        content = '<header><p class="eyebrow">TeamCity · Auto DevOps</p><h1>' + esc(heading) + '</h1>'
        content += '<p>' + web_link(target["serverUrl"], target["serverUrl"]) + ' · Branch: <code>' + esc(target["branch"]) + '</code></p>'
        content += '<p>' + badge(coverage["state"]) + ' ' + badge(report["conclusion"]) + '</p>'
        content += paragraph("Focus: " + report["focus"] + " · Sample window: " + sample["since"] + " to " + sample["until"])
        content += paragraph(f'{len(sample["rootRunIds"])} root runs · {len(sample["successfulRootRunIds"])} successful roots · {len(sample["runIds"])} distinct runs · {len(self.jobs)} configurations')
        content += paragraph(report["summary"]["text"], "lead") + '</header>'
        content += '<nav aria-label="Report sections"><a href="#options">Settings options</a><a href="#checks">Settings checks</a><a href="#trail">Evidence and collection</a></nav>'
        content += '<aside class="coverage"><h2>Scope and limits</h2>'
        content += paragraph("Sample truncated: " + ("Yes" if coverage["truncated"] else "No"))
        content += paragraph("Configuration association: " + label(target["configuration"]["association"]))
        content += paragraph(target["configuration"]["reason"])
        if coverage["gaps"]:
            content += disclosure(f'Coverage gaps ({len(coverage["gaps"])})', listing(esc(gap) for gap in coverage["gaps"]))
        content += '</aside><section id="options"><h2>Settings options</h2>'
        content += paragraph("These are review options. This report does not apply changes or prove a saving.", "muted")
        if report["summary"]["startingRecommendationIds"]:
            content += '<h3>Start here</h3>' + listing(
                self.reference("option", identity, self.options[identity]["title"]) + ' — ' + esc(label(self.options[identity]["readiness"]))
                for identity in report["summary"]["startingRecommendationIds"])
        if not self.options:
            content += paragraph(label(report["conclusion"]) + ". Read the scope and evidence gaps before drawing a wider conclusion.")
        for state in ("ready-for-review", "needs-investigation"):
            rows = sorted((row for row in self.options.values() if row["readiness"] == state), key=lambda row: row["rank"])
            content += f'<section class="option-group"><h3>{esc(label(state))} <span class="count">{len(rows)}</span></h3>'
            content += "".join(self.option(row) for row in rows) if rows else paragraph("No options in this group.", "muted")
            content += '</section>'
        content += '</section>' + self.assessments()
        content += '<section id="trail"><h2>Evidence and collection</h2>'
        content += paragraph("The JSON is the source of the analysis. This page presents its recorded values without a second AI interpretation.", "muted")
        for key, title in (("target", "Target and revisions"), ("sample", "Sample and limits"),
                           ("collection", "Collection coverage and next reads"), ("timing", "Timing calculations"),
                           ("yaml", "YAML sources and job mapping")):
            if key in report:
                content += disclosure(title, json_block(report[key], title))
        evidence = ""
        for row in report["evidence"]:
            detail = paragraph(row["observation"]) + paragraph("Run IDs: " + (", ".join(map(str, row["runIds"])) or "None"))
            detail += code(row["sourceCommand"], "Evidence command: " + row["id"])
            evidence += disclosure(row["id"], detail, self.anchors["evidence", row["id"]])
        content += disclosure(f'Evidence records ({len(report["evidence"])})', evidence)
        content += '</section><footer>Auto DevOps · JSON schema version 2 · Offline report</footer>'
        style = STYLE_PATH.read_text(encoding="utf-8")
        digest = base64.b64encode(hashlib.sha256(style.encode("utf-8")).digest()).decode("ascii")
        policy = f"default-src 'none'; script-src 'none'; style-src 'sha256-{digest}'; img-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
        return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
                + '<meta name="viewport" content="width=device-width, initial-scale=1">'
                + f'<meta http-equiv="Content-Security-Policy" content="{esc(policy)}">'
                + '<meta name="referrer" content="no-referrer">'
                + '<title>' + esc(heading) + ' · TeamCity settings report</title><style>' + style
                + '</style></head><body><a class="skip" href="#options">Skip to settings options</a><main>'
                + content + '</main></body></html>\n')


def render(report):
    failures = validation_failures(report)
    if failures:
        # Do not echo arbitrary report values into terminal diagnostics.
        raise ValueError(f"Report validation failed ({len(failures)} issue(s)). Run validate_report.py for details.")
    return ReportPage(report).render()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing HTML output, never the input JSON.")
    args = parser.parse_args()
    try:
        if args.report.resolve() == args.output.resolve() or (args.output.exists() and args.report.samefile(args.output)):
            raise ValueError("Input and output must be different files.")
        if args.output.suffix.lower() not in (".html", ".htm"):
            raise ValueError("Output must have an .html or .htm extension.")
        report = json.loads(args.report.read_text(encoding="utf-8"), parse_constant=reject_constant)
        page = render(report)
        with args.output.open("w" if args.overwrite else "x", encoding="utf-8") as output:
            output.write(page)
    except (OSError, ValueError) as error:
        print(f"Cannot render report: {error}", file=sys.stderr)
        return 1
    print(f"Saved HTML report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
