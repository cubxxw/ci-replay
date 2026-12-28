import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/ci-replay/scripts")
)
import replay as r


def run(i, push=False, **kw):
    d = dict(
        id=i,
        event="push" if push else "pull_request",
        workflow_id=10,
        path="ci.yml",
        head_sha="f" * 40,
        run_attempt=1,
        status="completed",
        created_at="2026-12-01T00:00:00Z",
        conclusion="failure",
        jobs=[],
    )
    return dict(d, **kw)


def job(i, rid, name, result, seconds):
    return dict(
        run_id=rid,
        id=i,
        name=name,
        conclusion=result,
        run_attempt=1,
        status="completed",
        completed_at=f"2026-12-01T00:00:{seconds:02}Z",
    )


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.a = run(
            1,
            jobs=[
                job(3, 1, "aggregate", "skipped", 59),
                job(1, 1, "lint", "failure", 5),
                job(2, 1, "test", "failure", 35),
                job(4, 1, "end", "success", 40),
            ],
        )
        self.b = run(
            2,
            True,
            jobs=[job(5, 2, "lint", "success", 20), job(6, 2, "test", "failure", 45)],
        )

    def test_early_red(self):
        t = r.timeline(self.a)
        self.assertEqual(
            (t["gap_s"], t["first_s"], t["last_s"], t["later_red"]), (35, 5, 40, True)
        )

    def test_simultaneous(self):
        self.a["jobs"][2]["completed_at"] = self.a["jobs"][1]["completed_at"]
        t = r.timeline(self.a)
        self.assertEqual(set(t["first_jobs"]), {"lint", "test"})
        self.assertFalse(t["later_red"])

    def test_outcomes(self):
        t = r.summary([self.a, self.b], [])
        self.assertEqual(
            (t["comparable_pairs"], t["discordant_jobs"], t["compared_jobs"]), (1, 1, 2)
        )
        self.assertEqual(t["pairs"][0]["differences"][0]["pr_job"], 1)

    def test_missing(self):
        z = r.summary([run(1), run(2, True)], ["lint"])
        self.assertEqual(z["missing"], [1])
        self.assertEqual(z["what_if"]["lost_runs"], [])
        self.assertIsNone(z["medians"]["first_s"])

    def test_reruns_ambiguous_cross_workflows(self):
        for runs in [
            [self.a, self.b, run(99)],
            [self.a, dict(self.b, run_attempt=2)],
            [self.a, dict(self.b, path="other")],
            [self.a, dict(self.b, workflow_id=1)],
            [self.a, dict(self.b, head_sha="x")],
        ]:
            self.assertFalse(list(r.pairs(runs)))

    def test_cancelled_is_not_failure(self):
        z = r.summary([dict(self.a, conclusion="cancelled"), self.b], [])
        self.assertEqual((z["measurable"], z["comparable_pairs"]), (0, 0))

    def test_ambiguous_names(self):
        self.b["jobs"].append(job(80, 2, "lint", "success", 2))
        self.assertFalse(r.matched(self.a, self.b)["differences"])

    def test_what_if(self):
        self.assertEqual(r.summary([self.a], ["end"])["what_if"]["lost_runs"], [1])
        self.assertEqual(r.summary([self.a], ["test"])["what_if"]["retained"], 1)

    def test_ignore_incomplete(self):
        self.a["jobs"][2]["completed_at"] = None
        self.assertIsNone(r.timeline(self.a))

    def test_reject_mixed_attempt(self):
        self.a["jobs"][2]["run_attempt"] = 2
        with self.assertRaises(ValueError):
            r.timeline(self.a)

    def test_reject_duplicate_run(self):
        with self.assertRaises(ValueError):
            r.analyze(dict(runs=[self.a, self.a]))

    def test_readonly(self):
        with patch("replay.subprocess.check_output", return_value=b"{}") as mock:
            r.api("repos/owner/repo")
            cmd = mock.call_args[0][0]
            self.assertEqual(cmd[cmd.index("--method") + 1], "GET")

    def test_input_scope(self):
        with patch("replay.api") as mock:
            with self.assertRaises(ValueError):
                r.collect("../foo", "ci.yml", "main", 3)
            mock.assert_not_called()

    def test_pagination(self):
        def wrap(x):
            return dict(x, repository={"full_name": "o/r"}, head_branch="main")

        pages = [
            {"total_count": 4, "jobs": self.a["jobs"][:2]},
            {"total_count": 4, "jobs": self.a["jobs"][2:]},
        ]
        with (
            patch(
                "replay.api",
                side_effect=[
                    {"workflow_runs": [wrap(self.a)]},
                    {"workflow_runs": []},
                    pages,
                ],
            ),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            snap = r.collect("o/r", "ci.yml", "main", 3)
            self.assertEqual(r.timeline(snap["runs"][0])["gap_s"], 35)


if __name__ == "__main__":
    unittest.main()
