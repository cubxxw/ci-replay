"""Behavioral regressions over entirely synthetic data."""

import contextlib
import io
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / "skills" / "ci-replay"
sys.path.insert(0, str(SKILL / "scripts"))
import replay as r  # noqa: E402


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.s = json.loads((SKILL / "assets/demo.json").read_text())
        self.one = self.s["runs"][0]

    def report(self, **kw):
        return next(iter(r.analyze(self.s, **kw).values()))

    def test_downstream_gate_masks_loss(self):
        self.assertEqual(self.report(drop=["Windows"])["what_if"]["retained"], 3)
        z = self.report(drop=["Windows"], gates=["Merge gate"])
        self.assertEqual(z["what_if"]["lost_runs"], [1])
        self.assertEqual(z["what_if"]["verdict"], "counterexample")
        self.assertEqual(z["sole_failure_runs"], {"Linux": [2], "Windows": [1]})
        self.assertEqual(z["later_red"], 1)
        self.assertEqual(z["compared_jobs"], 2)
        self.assertEqual(z["discordant_jobs"], 1)
        self.assertEqual(z["pairs"][0]["differences"][0]["name"], "Windows")

    def test_missing_windows_is_not_agreement(self):
        push = self.s["runs"][3]
        push["jobs"] = push["jobs"][:1]
        report = self.report(gates=["Merge gate"])
        pair, = report["pairs"]
        self.assertEqual((pair["compared"], pair["differences"]), (1, []))
        self.assertEqual(report["incomplete_pairs"], 1)
        self.assertEqual(report["sole_failure_runs"]["Windows"], [1])
        self.assertEqual(pair["uncompared"], [
            dict(name="Windows", reason="pr_only", pr_result="failure", push_result=None)
        ])
        self.assertEqual(pair["excluded_gates"], [
            dict(name="Merge gate", pr_result="failure", push_result=None)
        ])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            r.render(self.s, {"workflow": report})
        self.assertIn('PR only: "Windows"', out.getvalue())
        self.assertIn("demo run 4", out.getvalue())

    def test_one_sided_gate_does_not_mask_gate_only_failure(self):
        self.s["runs"][3]["jobs"].pop()
        self.one["jobs"][1]["conclusion"] = "success"
        z = self.report(gates=["Merge gate"])
        self.assertEqual(z["incomplete_pairs"], 0)
        self.assertEqual(z["gate_only"], [1])
        self.assertEqual(z["pairs"][0]["excluded_gates"][0]["name"], "Merge gate")
        self.assertEqual(self.report()["pairs"][0]["uncompared"][0]["reason"], "pr_only")

    def test_noncomparable_results_are_not_missing_jobs(self):
        push = self.s["runs"][3]
        linux, windows, gate = push["jobs"]
        windows["conclusion"] = "skipped"
        push["jobs"].append(dict(linux, id=991))
        push["jobs"].append(dict(linux, id=992, name="Deploy check"))
        z = self.report(gates=["Merge gate"])
        pair, = z["pairs"]
        self.assertEqual((z["comparable_pairs"], z["incomplete_pairs"]), (0, 1))
        self.assertEqual([(x["name"], x["reason"], x["push_result"])
                          for x in pair["uncompared"]], [
            ("Deploy check", "push_only", "success"),
            ("Linux", "ambiguous", "ambiguous"),
            ("Windows", "outcome", "skipped"),
        ])

    def test_missing_job_list_is_unknown(self):
        del self.s["runs"][3]["jobs"]
        z = self.report()
        pair, = z["pairs"]
        self.assertEqual(pair["missing_job_lists"], ["push"])
        self.assertEqual((pair["uncompared"], pair["compared"]), ([], 0))
        self.assertEqual(z["incomplete_pairs"], 1)

    def test_selection_symmetry(self):
        w = self.report(keep=["Linux"], gates=["Merge gate"])["what_if"]
        self.assertEqual((w["retained"], w["lost_runs"]), (2, [1]))

    def test_job_intervals(self):
        t = self.report(gates=["Merge gate"])["timelines"][0]
        self.assertEqual(t["failures"][0]["before_start_s"], 10)
        self.assertEqual(t["failures"][0]["elapsed_s"], 150)
        self.assertEqual(t["gap_s"], 10)

    def test_aggregate_only_is_not_an_independent_red(self):
        self.one["jobs"][1]["conclusion"] = "success"
        z = self.report(gates=["Merge gate"])
        self.assertEqual(z["gate_only"], [1])
        self.assertEqual(z["measurable"], 2)

    def test_unmeasured_with_cancellations(self):
        self.one["jobs"] = self.one["jobs"][:2]
        self.one["jobs"][1]["conclusion"] = "cancelled"
        z = self.report()
        self.assertEqual(z["missing_reasons"], {"1": "cancelled_without_failed_job"})

    def test_no_evidence_when_no_failures(self):
        self.s["runs"] = self.s["runs"][-1:]
        z = self.report(keep=["Linux"])
        self.assertEqual(z["measurable"], 0)
        self.assertEqual(z["what_if"]["verdict"], "insufficient_data")
        self.assertIsNone(z["medians"]["gap_s"])

    def test_rerun_is_not_a_flake(self):
        retry = self.s["runs"][-1]
        retry["run_attempt"] = 6
        z = self.report()
        self.assertEqual(z["first_attempt_observations"], {"cancellation_observed": 1})
        self.assertEqual(z["extra_attempts"], 5)
        self.assertEqual(z["reruns"][0]["final"], "success")
        retry["jobs"][0]["conclusion"] = "failure"
        self.assertEqual(
            self.report()["first_attempt_observations"], {"failure_observed": 1}
        )
        del retry["jobs"]
        self.assertEqual(
            self.report()["first_attempt_observations"], {"unavailable": 1}
        )

    def test_unknown_names_and_conflicting_roles(self):
        for params in [
            dict(drop=["Win"]),
            dict(keep=["Linux"], drop=["Windows"]),
            dict(gates=["Windows"], keep=["Windows"]),
            dict(gates=["???"]),
        ]:
            with self.assertRaises(ValueError):
                self.report(**params)

    def test_multiple_workflows_need_explicit_scope(self):
        self.one["path"] = ".github/workflows/two.yml"
        self.one["workflow_id"] = 222
        with self.assertRaises(ValueError):
            self.report(drop=["Linux"])
        self.assertEqual(self.report(drop=["Linux"], workflow="two.yml")["pr"], 1)
        self.assertEqual(self.report(workflow="100")["pr"], 3)
        with self.assertRaises(ValueError):
            self.report(workflow="missing.yml")

    def test_wrong_ids_and_schema(self):
        with self.assertRaises(ValueError):
            r.analyze(dict(self.s, schema=2))
        self.one["id"] = -1
        with self.assertRaises(ValueError):
            self.report()

    def test_page_mismatch(self):
        row = dict(self.one, repository={"full_name": "example/synthetic"})
        with (
            patch(
                "replay.api",
                side_effect=[
                    {"workflow_runs": [row]},
                    {"workflow_runs": []},
                    [{"jobs": [], "total_count": 1}],
                ],
            ),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            with self.assertRaises(ValueError):
                r.collect("example/synthetic", None, "main", 1)

    def test_live_first_attempt_and_field_filter(self):
        pr = dict(
            self.s["runs"][-1],
            repository={"full_name": "example/synthetic"},
            display_title="PRIVATE",
        )
        rows = [dict(j, steps=["PRIVATE"]) for j in pr["jobs"]]
        with (
            patch(
                "replay.api",
                side_effect=[
                    {"workflow_runs": [pr]},
                    {"workflow_runs": []},
                    [{"jobs": rows, "total_count": len(rows)}],
                ],
            ) as mock,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            sample = r.collect("example/synthetic", None, "main", 1)
            self.assertIn("/attempts/1/jobs?", mock.call_args.args[0])
            self.assertNotIn("PRIVATE", json.dumps(sample))

    def test_demo_no_network(self):
        out = io.StringIO()
        with (
            patch.object(
                sys,
                "argv",
                [
                    "replay.py",
                    "--demo",
                    "--drop",
                    "Windows",
                    "--gate",
                    "Merge gate",
                    "--json",
                ],
            ),
            patch("replay.api") as network,
            contextlib.redirect_stdout(out),
        ):
            r.main()
            network.assert_not_called()
        self.assertTrue(json.loads(out.getvalue())["synthetic"])

    def test_private_snapshot_permissions_and_exclusive_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "only.snapshot.json"
            with (
                patch.object(
                    sys,
                    "argv",
                    ["replay.py", "--repo", "example/synthetic", "--save", str(p)],
                ),
                patch("replay.collect", return_value=self.s) as collect,
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                r.main()
                if os.name == "posix":
                    self.assertEqual(p.stat().st_mode & 0o077, 0)
                with self.assertRaises(SystemExit):
                    r.main()
                self.assertEqual(collect.call_count, 1)
                self.assertEqual(json.loads(p.read_text()), self.s)

    def test_cli_rejects_broken_data_without_success_output(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "bad.json"
            report.write_text('{"runs":null}')
            p = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SKILL / "scripts/replay.py"),
                    "--offline",
                    str(report),
                    "--json",
                ],
                capture_output=True,
            )
            self.assertNotEqual(p.returncode, 0)
            self.assertFalse(p.stdout)

    def test_cli_demo_from_unrelated_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            out = subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    str(SKILL / "scripts/replay.py"),
                    "--demo",
                    "--drop",
                    "Windows",
                    "--gate",
                    "Merge gate",
                    "--json",
                ],
                cwd=folder,
            )
            self.assertEqual(
                next(iter(json.loads(out)["workflows"].values()))["what_if"][
                    "lost_runs"
                ],
                [1],
            )

    def test_failed_step_is_evidence_not_a_log(self):
        job = dict(
            self.one["jobs"][1],
            steps=[
                dict(number=1, name="PRIVATE", conclusion="success"),
                dict(
                    number=2,
                    name="Checkout",
                    conclusion="failure",
                    completed_at="2026-01-01T12:02:00Z",
                    detail="PRIVATE",
                ),
            ],
        )
        with patch("replay.api", return_value=[dict(jobs=[job], total_count=1)]):
            data = r.read_jobs("example/synthetic", 1)
        self.assertNotIn("PRIVATE", json.dumps(data))
        steps = r.timeline(dict(self.one, jobs=data))["failures"][0]["failed_steps"]
        self.assertEqual(steps, [dict(name="Checkout", number=2, at_s=120)])

    def test_step_after_job_does_not_change_measured_time(self):
        self.one["jobs"][1]["failed_steps"][0]["completed_at"] = "2026-01-09T12:00:00Z"
        t = r.timeline(self.one)
        self.assertEqual(t["first_s"], 160)
        self.assertIsNone(t["failures"][0]["failed_steps"][0]["at_s"])

    def test_empty_snapshot_is_inconclusive(self):
        self.assertEqual(r.analyze(dict(runs=[])), {})

    def test_other_branch_cannot_be_mixed_into_push_comparison(self):
        with patch(
            "replay.api",
            side_effect=[
                {"workflow_runs": []},
                {
                    "workflow_runs": [
                        dict(
                            self.s["runs"][3],
                            repository={"full_name": "example/synthetic"},
                            head_branch="other",
                        )
                    ]
                },
            ],
        ):
            with self.assertRaises(ValueError):
                r.collect("example/synthetic", None, "main", 1)
