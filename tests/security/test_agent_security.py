"""Regression tests for the agent's defaults and the data sent to reports."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[2] / "skills" / "ci-replay"
sys.path.insert(0, str(SKILL / "scripts"))
import replay  # noqa: E402


class AgentSecurity(unittest.TestCase):
    def test_installed_prompt_stays_read_only(self):
        lines = (SKILL / "agents/openai.yaml").read_text(encoding="utf-8").splitlines()
        (prompt,) = (
            line for line in lines if line.strip().startswith("default_prompt:")
        )
        self.assertIn("$ci-replay", prompt)
        self.assertIn("read-only", prompt)
        self.assertIn("Leave code unchanged", prompt)
        instructions = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("A review or a question authorizes diagnosis only", instructions)
        self.assertIn("Installation alone does not authorize changes", instructions)

    def test_github_reads_use_get_and_the_public_github_host(self):
        with patch("replay.subprocess.check_output", return_value=b"[]") as call:
            replay.api("repos/example/project/actions/runs", pages=True)
        args = call.call_args.args[0]
        self.assertEqual(
            args[:6], ["gh", "api", "--hostname", "github.com", "--method", "GET"]
        )
        self.assertFalse(call.call_args.kwargs.get("shell", False))

    def test_private_labels_are_only_present_in_report_data(self):
        label = "Private step label — 取样"
        doc = replay.html_report(dict(workflows={}, review={"gates": [label]}), "zh-CN")
        tagged = json.dumps(label, ensure_ascii=True)
        self.assertEqual(doc.count(tagged), 1)
        self.assertNotIn(tagged, doc.split("<script>", 1)[1])
        self.assertIn("default-src 'none'", doc)
        self.assertIn('name="referrer" content="no-referrer"', doc)
        self.assertIn("form-action 'none'", doc)
