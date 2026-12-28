"""Cross-check decision support using only synthetic GitHub records."""

from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / "skills" / "ci-replay"
sys.path.insert(0, str(SKILL / "scripts"))
import replay as r  # noqa: E402


class Decisions(unittest.TestCase):
    def setUp(self):
        self.snap = json.loads((SKILL / "assets/demo.json").read_text())
        self.one = self.snap["runs"][0]
        self.review = dict(
            repo=self.snap["repo"],
            workflow_id=100,
            path=self.one["path"],
            revision="b" * 40,
            gates=["Merge gate"],
        )

    def report(self):
        return next(iter(r.analyze(self.snap, review=self.review).values()))

    def test_separate_intervals_and_dependencies(self):
        self.review["needs"] = {"Windows": ["Linux"]}
        self.one["jobs"][0]["completed_at"] = "2026-01-01T12:00:06Z"
        self.one["jobs"][1]["failed_steps"][0]["completed_at"] = "2026-01-01T12:00:30Z"
        self.one["jobs"][1]["failed_steps"][0]["name"] = "Checkout"
        z = self.report()
        self.assertEqual(z["timelines"][0]["gap_s"], 10)
        self.assertTrue(z["timelines"][0]["failures"][0]["setup_hint"])
        w = z["signals"]["Windows"]
        self.assertEqual(w["after_needs_s"], {"median": 4, "n": 1})
        self.assertEqual(w["before_start_s"]["median"], 10)
        self.assertEqual(w["step_tail_s"]["median"], 130)
        self.one["jobs"][0]["conclusion"] = "skipped"
        self.assertIsNone(
            self.report()["signals"]["Windows"]["after_needs_s"]["median"]
        )

    def test_summary_state_and_missing_evidence(self):
        self.review["gates"] = []
        self.one["jobs"] = [dict(self.one["jobs"][0], conclusion="cancelled")]
        z = self.report()
        self.assertEqual(z["unassigned"], {})
        self.assertEqual(
            z["failure_total"],
            z["measurable"] + len(z["missing"]) + z["retry_failures"],
        )
        self.review["unassigned_jobs"] = [11]
        self.assertEqual(self.report()["unassigned"], {"1": [11]})

    def test_review_rejects_wrong_scope_or_unverified_ids(self):
        for change in (
            dict(repo="someone/else"),
            dict(workflow_id=23),
            dict(revision="main"),
            dict(reviewer="unsupported"),
            dict(gates=None),
            dict(unassigned_jobs=[11]),
            dict(needs={"Linux": ["Linux"]}),
            dict(path=".github/workflows/other.yml"),
            dict(gates=["typo"]),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                r.analyze(self.snap, review={**self.review, **change})

    def test_check_runner_only_keeps_positive_classification(self):
        self.one["jobs"] = [dict(self.one["jobs"][0], conclusion="cancelled")]
        note = dict(
            path=".github",
            message="The job was not acquired by Runner of type hosted. PRIVATE",
        )
        with patch("replay.api", return_value=[[note]]) as api:
            r.check_runners(self.snap["repo"], self.one)
            self.assertIn("/check-runs/11/annotations?", api.call_args.args[0])
        self.assertEqual(self.report()["unassigned"], {"1": [11]})
        self.assertNotIn("PRIVATE", json.dumps(self.snap))

    def test_current_repo_and_typo_suggestion(self):
        with patch(
            "replay.subprocess.check_output", return_value="example/synthetic\n"
        ):
            self.assertEqual(r.current_repo(), "example/synthetic")
        with self.assertRaisesRegex(ValueError, "Windows"):
            r.analyze(self.snap, drop=["Windwos"])
        with self.assertRaisesRegex(ValueError, "编译"):
            r.analyze(self.snap, drop=["编译"])

    def test_verification_capture_keeps_success_labels_only(self):
        run = dict(self.one, repository={"full_name": "example/synthetic"})
        job = dict(
            run["jobs"][0],
            steps=[
                dict(name="Checked", conclusion="success", log="PRIVATE"),
                dict(name="PRIVATE", conclusion="skipped"),
            ],
        )
        with patch(
            "replay.api", side_effect=[run, [dict(total_count=1, jobs=[job])]]
        ) as api:
            after = r.capture_run(self.snap["repo"], 1, "main")
            self.assertEqual(api.call_count, 2)
        self.assertEqual(after["runs"][0]["jobs"][0]["passed_steps"], ["Checked"])
        self.assertNotIn("PRIVATE", json.dumps(after))

    def followup(self):
        self.snap["runs"] = [self.one]
        new = deepcopy(self.snap)
        run = new["runs"][0]
        run.update(
            id=77,
            created_at="2026-01-03T12:00:00Z",
            head_sha="f" * 40,
            conclusion="success",
        )
        for j in run["jobs"]:
            j.update(run_id=77, conclusion="success", id=j["id"] + 100)
            j["passed_steps"] = [s["name"] for s in j.pop("failed_steps", [])]
            for key in ("started_at", "completed_at"):
                j[key] = j[key].replace("2026-01-01", "2026-01-03")
        return new

    def compare(self, new, expected="f" * 40):
        reports = r.analyze(self.snap, review=self.review)
        r.verify(self.snap, new, reports, expected, r.stamp, r.jobs, self.review)
        z = next(iter(reports.values()))
        self.assertEqual(z["pr"], 1)
        return z["verification"]

    def test_pinned_head_and_independent_scope(self):
        new = self.followup()
        self.assertTrue(self.compare(new)["confirmed"])
        self.assertFalse(self.compare(new, None)["confirmed"])
        with self.assertRaises(ValueError):
            self.compare(new, "a" * 40)
        for bad in (
            dict(repo="other/repo"),
            dict(synthetic=False),
            dict(branch="different"),
        ):
            with self.assertRaises(ValueError):
                self.compare({**new, **bad})

    def test_reject_reused_or_unrelated_runs(self):
        for bad in (
            dict(id=1),
            dict(status="queued"),
            dict(event="push"),
            dict(workflow_id=456),
            dict(run_attempt=2),
            dict(path="other.yml"),
            dict(jobs=[]),
            dict(created_at=self.one["created_at"]),
        ):
            new = self.followup()
            new["runs"][0].update(bad)
            with self.subTest(change=bad), self.assertRaises(ValueError):
                self.compare(new)

    def test_green_workflow_does_not_hide_coverage_changes(self):
        for bad, status in [
            (dict(name="Other"), "missing"),
            (dict(conclusion="skipped"), "not_passed"),
            (dict(passed_steps=[]), "unconfirmed"),
            (dict(conclusion="failure"), "failure"),
        ]:
            new = self.followup()
            new["runs"][0]["jobs"][1].update(bad)
            v = self.compare(new)
            self.assertFalse(v["confirmed"])
            self.assertEqual(v["checks"][0]["status"], status)
        new = self.followup()
        rows = new["runs"][0]["jobs"]
        rows.append(dict(rows[1], id=991))
        self.assertEqual(self.compare(new)["checks"][0]["status"], "ambiguous")

    def test_ambiguous_step_in_either_run_stays_unconfirmed(self):
        new = self.followup()
        passed = new["runs"][0]["jobs"][1]["passed_steps"]
        passed.append(passed[0])
        self.assertFalse(self.compare(new)["confirmed"])
        passed.pop()
        failed = self.one["jobs"][1]["failed_steps"]
        failed.append(dict(failed[0], number=999))
        self.assertFalse(self.compare(new)["confirmed"])

    def test_offline_full_cycle_is_local(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            new = self.followup()
            for n, v in [("base", self.snap), ("review", self.review), ("later", new)]:
                (folder / n).write_text(json.dumps(v))
            argv = [
                "replay",
                "--offline",
                str(folder / "base"),
                "--review",
                str(folder / "review"),
                "--verify",
                str(folder / "later"),
                "--expect-sha",
                "f" * 40,
                "--json",
            ]
            out = io.StringIO()
            with patch.object(sys, "argv", argv), patch(
                "replay.api"
            ) as api, redirect_stdout(out):
                r.main()
            api.assert_not_called()
            obj = json.loads(out.getvalue())
            self.assertTrue(
                next(iter(obj["workflows"].values()))["verification"]["confirmed"]
            )
