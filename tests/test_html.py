"""Report contract. Browser interactions are also reproducible with the demo."""

import base64
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "ci-replay"
SCRIPT = SKILL / "scripts" / "replay.py"


class Document(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.lang = self.policy = ""
        self.scripts = {}
        self.current = None
        self.external = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()
        self.payload = json.loads(self.scripts["application/json"])

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            self.lang = values["lang"]
        if tag == "meta" and values.get("http-equiv") == "Content-Security-Policy":
            self.policy = values["content"]
        if "src" in values or "href" in values:
            self.external.append(tag)
        if tag == "script":
            self.current = values.get("type", "js")
            self.scripts[self.current] = ""

    def handle_data(self, data):
        if self.current:
            self.scripts[self.current] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.current = None


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.page = self.folder / "case study.html"

    def cli(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", SCRIPT, *args],
            capture_output=True,
            text=True,
            cwd=self.folder,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result

    def test_report_and_json_agree(self):
        res = self.cli(
            "--demo",
            "--gate",
            "Merge gate",
            "--drop",
            "Windows",
            "--html",
            self.page,
            "--lang",
            "zh-CN",
            "--json",
        )
        doc = Document(self.page)
        self.assertEqual(doc.lang, "zh-CN")
        self.assertEqual(doc.payload, json.loads(res.stdout))
        (z,) = doc.payload["workflows"].values()
        self.assertEqual(z["what_if"]["lost_runs"], [1])
        self.assertEqual(doc.payload["gates"], ["Merge gate"])
        if os.name == "posix":
            self.assertEqual(self.page.stat().st_mode & 0o077, 0)

    def test_self_contained_and_script_matches_policy(self):
        self.cli("--demo", "--html", self.page)
        doc = Document(self.page)
        self.assertEqual(doc.lang, "en")
        self.assertEqual(doc.external, [])
        self.assertIn("default-src 'none'", doc.policy)
        digest = hashlib.sha256(doc.scripts["js"].encode()).digest()
        self.assertIn("sha256-" + base64.b64encode(digest).decode(), doc.policy)

    def test_unusual_labels_stay_data(self):
        snap = json.loads((SKILL / "assets/demo.json").read_text(encoding="utf-8"))
        label = 'build </script> & "标记" <!--REPORT_DATA-->'
        snap["runs"][0]["jobs"][1]["name"] = label
        src = self.folder / "snap.json"
        src.write_text(json.dumps(snap), encoding="utf-8")
        self.cli("--offline", src, "--keep", label, "--html", self.page)
        doc = Document(self.page)
        (z,) = doc.payload["workflows"].values()
        self.assertEqual(z["what_if"]["names"], [label])
        self.assertEqual(z["what_if"]["lost_runs"], [2, 3])

    def test_empty_history(self):
        src = self.folder / "empty.json"
        src.write_text(json.dumps(dict(repo="example/project", branch="main", runs=[])))
        self.cli("--offline", src, "--html", self.page)
        self.assertEqual(Document(self.page).payload["workflows"], {})

    def test_refuses_overwrite(self):
        self.page.write_text("earlier run")
        self.cli("--demo", "--html", self.page, ok=False)
        self.assertEqual(self.page.read_text(), "earlier run")

    def test_distinct_outputs_required_before_network(self):
        self.cli(
            "--repo",
            "example/project",
            "--save",
            self.page,
            "--html",
            self.page,
            ok=False,
        )
        self.assertFalse(self.page.exists())

    def test_bad_policy_does_not_write_report(self):
        self.cli("--demo", "--drop", "unknown", "--html", self.page, ok=False)
        self.assertFalse(self.page.exists())

    def test_language_is_report_specific(self):
        self.cli("--demo", "--lang", "zh-CN", ok=False)
