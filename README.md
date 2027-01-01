# CI Replay

[Try the interactive demo](https://cubxxw.github.io/ci-replay/) · [Get started](#try-it-on-your-project) · [简体中文](README.zh-CN.md) · [How it works](METHOD.md)

**If you moved Windows tests to a nightly build, which pull request would slip through?**

CI Replay is an agent skill and a Python CLI for GitHub Actions. Replay past failures, find slow feedback and see what changed on a later PR. Your workflows stay untouched.

[![In the example, leaving only Linux checked hides 1 of 3 failures. Open the interactive demo.](docs/replay-en.png)](https://cubxxw.github.io/ci-replay/)

**Try it without signing in.** [Open the example](https://cubxxw.github.io/ci-replay/) and check **Windows** to catch all three failures again. Now uncheck **Linux**. Run **#2** loses its only failure signal. The data is synthetic.

## Try it on your project

Paste this into your coding agent. If the skill is already installed, start with the second line.

```text
Install ci-replay in this project from https://github.com/cubxxw/ci-replay.
Use ci-replay to find why CI is slow or failing. Read only.
Save a local interactive report with the first fix to try and links to the runs.
```

Prefer the terminal? Run this in your repository and choose your agent.

```sh
npx skills add cubxxw/ci-replay --skill ci-replay
```

Live history requires Python 3.9+ and [GitHub CLI](https://cli.github.com/) signed in with Actions read access on GitHub.com. No pip packages needed. Saved snapshots work offline.

<details>
<summary>Install for Codex, copy without Node or run the example offline</summary>

For Codex, install a project copy without prompts.

```sh
npx -y skills add cubxxw/ci-replay --skill ci-replay -a codex --copy -y
```

Without Node, copy the entire [ci-replay folder](skills/ci-replay) into your agent’s skills directory. If needed, have the agent read the installed `SKILL.md` directly.

To try the CLI without a GitHub account, clone this repository and run the bundled example. Open `demo.html` in your browser.

```sh
git clone https://github.com/cubxxw/ci-replay.git
cd ci-replay
python3 skills/ci-replay/scripts/replay.py --demo --drop Windows --gate 'Merge gate' --html demo.html
```

</details>

## Why did run #1 disappear?

Choose **Hidden runs** in the original demo. Windows failed at **Test paths with spaces**. Linux passed. A second red job, `Merge gate`, only repeated the Windows result. Counting that summary as another test would make all three failures look detectable.

![Run 1 failed on Windows at 2m 40s. Run 2 failed on Linux with another five minutes until the last job finished.](docs/evidence-en.png)

**What to do next.** Keep Windows. For faster feedback, investigate run **#2** as soon as Linux fails. The striped five minutes show how long the remaining jobs ran after the failure. They do not establish potential savings.

In your project, read the workflow dependencies and scripts before excluding any summary. Keep jobs that perform their own checks. A replay holds other outcomes fixed. Even zero observed misses cannot prove that dropping a check is safe.

<details>
<summary>Both tests passed. Why did the merge gate fail?</summary>

In this variation of the example, Linux and Windows pass. The job still says `Merge gate`, but the failed step now says `Verify package contents`. The **Review failed steps** button appears only when a failed, single-attempt PR has failures confined to excluded jobs. The default demo has no such run.

![Run 1 failed only in the excluded Merge gate. Inspect the Verify package contents step.](docs/gate-en.png)

Open the job and read the command. If it checks the package itself, replay the same snapshot without `--gate` or `--review`. Keep that check in the comparison. A job name or step label alone cannot establish what ran.

Recheck both PR and push when the name, dependencies, conditions or scripts change. If the job changed roles during the sample, review the periods separately.

</details>

## From diagnosis to a verified fix

1. **Diagnose.** Check the sample and exclusions, open a failing step and save the baseline snapshot. Fewer than three measurable failures triggers a warning.
2. **Repair.** On a real report, copy the investigation or local repair request into your agent. The page only prepares the request. You can also use the prompt below.
3. **Verify.** After the PR runs, compare the baseline with the first attempt on the exact new commit. Check which failed jobs passed, changed names or never ran.

```text
Make and test the smallest local fix supported by the report. Keep all checks.
List changes, remaining verification and rollback steps. Do not push, trigger CI or deploy.
```

<details>
<summary>CLI walkthrough · save a baseline, replay checks and verify a PR</summary>

From a clone of this repository, replace `OWNER/REPO` and the workflow filename. Use a private output directory outside the repository. Omit `--workflow` for a first pass across workflows.

```sh
out=$(mktemp -d)
python3 skills/ci-replay/scripts/replay.py --repo OWNER/REPO --workflow ci.yml --sample 40 \
  --save "$out/history.snapshot.json" --html "$out/report.html"
```

Use exact job display names from the report or `observed_pr_jobs` in JSON. After confirming the summary job, replay a candidate on the same snapshot. Choose either `--drop` or `--keep`. Both flags are repeatable.

```sh
python3 skills/ci-replay/scripts/replay.py --offline "$out/history.snapshot.json" \
  --drop Windows --gate 'Merge gate' --html "$out/candidate.html" --json
```

- **Timing.** Each bar starts at run creation. The solid segment ends at the first measured job failure. Stripes extend to the last job completion. In [this Vite run](https://github.com/vitejs/vite/actions/runs/52217584784), lint failed at 45 seconds, macOS failed at 188 and the run finished at 296. Early investigation could see the first failure while preserving later evidence.
- **Still waiting?** Choose **Inspect sample** to see each unfinished PR or push, its attempt and its status at capture. Open the run number to check current jobs. A waiting run alone cannot tell you whether you need more runners.
- **Reruns.** Check first-attempt job outcomes separately from final status. Cancellation followed by success cannot establish flakiness.
- **PR vs push.** Imagine Windows fails on the PR but never runs on push. If Linux passes on both, the one shared job agrees. Open **PR vs push** and check **PR only** and **Push only** before counting mismatches. The [actual checkout](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) can differ across events.
- **Limits.** The replay keeps job outcomes fixed. Other failures may be unrelated. No observed losses, missing records or an empty history cannot establish coverage, savings or a safe skip. See [how it counts](METHOD.md).

<details>
<summary>Why hasn’t my queued second attempt been counted as a completed rerun?</summary>

In this synthetic snapshot, **#1** is queued for its second attempt, **#2** is in progress and **#4** is waiting. None has a final result. Check the current jobs on GitHub and take a fresh snapshot after the rerun finishes.

![PR 1 queued for attempt 2, PR 2 in progress, push 4 waiting at capture.](docs/waiting-en.png)

</details>

<details>
<summary>How can zero mismatches hide a Windows failure?</summary>

In this version of the synthetic example, we removed only the Windows job from push run #4. Linux passed on both runs. Windows failed on the PR, so dropping the PR trigger would lose that signal.

![PR run 1 vs push run 4. Linux agrees. Only the PR recorded a Windows failure. Merge gate is a declared summary.](docs/pair-en.png)

Before excluding a summary, inspect its dependencies, conditions and steps. The exact name applies to both events. If the push job with that name runs a real test, keep it. A run where only the summary fails still appears in `gate_only`.

</details>

## Verify a later PR

Inside the target checkout use `--here` in place of `--repo OWNER/REPO`. Add `--check-runners` to check annotations on failed PRs with cancellations but no failed jobs. Only a positive acquisition-failure flag is saved. Keep the baseline from `--save`. Analysis JSON is a different format.

Reuse the private directory above. Replace the run ID, full 40-character PR head SHA and verified summary name. With no summaries you can fill out the report’s review template and replace `--gate` with `--review review.json`.

```sh
python3 skills/ci-replay/scripts/replay.py --repo OWNER/REPO --run RUN_ID --save "$out/after.snapshot.json"
python3 skills/ci-replay/scripts/replay.py --offline "$out/history.snapshot.json" \
  --gate 'Merge gate' --verify "$out/after.snapshot.json" --expect-sha FULL_PR_HEAD_SHA \
  --html "$out/verified.html"
```

Compare one later completed first-attempt PR in the same repository and workflow. Renamed, skipped, missing or ambiguous jobs require inspection. Passing historical failure labels on a pinned head still requires checking commands and coverage. See [review format and limits](METHOD.md#review-and-verification).

</details>

## Privacy and development

Reports are standalone files. They make no automatic network requests. Following a run, job or reviewed workflow link opens GitHub. Reports, JSON and snapshots may contain private paths, job and step labels, IDs and commit SHAs. Keep them out of commits and public issues. The CLI refuses to overwrite files. It has no built-in telemetry and never downloads logs. The optional installer has its own [telemetry controls](https://github.com/vercel-labs/skills#telemetry).

```sh
python3 -B -m unittest discover -s tests
```

Tests run offline. Contributions should include a synthetic regression case with expected behavior.

[Refresh the demo and screenshots](tools/README.md) · [MIT](LICENSE) · [Agent instructions](skills/ci-replay/SKILL.md) · [Releases](https://github.com/cubxxw/ci-replay/releases)
