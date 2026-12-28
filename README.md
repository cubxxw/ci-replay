# CI Replay

**Paste this into your coding agent** · [简体中文](README.zh-CN.md)

```text
Install ci-replay from https://github.com/cubxxw/ci-replay for this project,
read its SKILL.md, diagnose our GitHub Actions failures and delays, show me
an interactive local report, then make and test evidence-backed local fixes
without weakening checks, pushing changes or triggering CI.
```

**Which failures would you miss if you moved a check out of pull requests?** Switch off Windows in the demo and one of three failures disappears. Expand the row to see the exact step. Try the same change on your project before editing the workflow.

![Interactive report preview. Removing Windows hides run 1. The failed step tests paths with spaces.](docs/replay-en.png)

## Install

In the target repository, run the [Skills CLI](https://github.com/vercel-labs/skills) and choose your agent.

```sh
npx skills add cubxxw/ci-replay --skill ci-replay
```

For **Codex**, run this non-interactive project install.

```sh
npx -y skills add cubxxw/ci-replay --skill ci-replay -a codex --copy -y
```

**Without Node**, extract the [release ZIP](https://github.com/cubxxw/ci-replay/releases/latest) into your agent’s skills directory, keeping the whole `ci-replay/` folder. You can also copy [skills/ci-replay](skills/ci-replay) from a clone. If your agent needs a restart to discover skills, have it read the installed `SKILL.md` directly for this session. Run its scripts relative to that file.

Use Python 3.9+ with no pip dependencies. Live history needs [GitHub CLI](https://cli.github.com/) signed in to GitHub.com with Actions read access. The demo and saved snapshots work offline.

## Want a review without edits?

```text
Use ci-replay to review this repository's CI without editing it.
Check workflow dependencies and reruns, link the strongest example,
and give me a local HTML report and a reversible recommendation.
```

For a repair request, the agent follows the failing step to the workflow, script or application code, reproduces the issue where possible and tests the patch. Ask for the original evidence, changed files, checks actually run and any remaining live verification. The Python CLI itself only reads history and writes requested local files. Changes require an agent with workspace access and your permission.

## Try the interactive demo

[Download the standalone demo](https://github.com/cubxxw/ci-replay/releases/download/v0.2.0/ci-replay-demo.html) and open it in a browser with JavaScript enabled. Or build it locally from a clone.

```sh
git clone https://github.com/cubxxw/ci-replay.git
cd ci-replay
python3 skills/ci-replay/scripts/replay.py --demo --drop Windows --gate 'Merge gate' --html demo.html
```

Open `demo.html`. Select Windows again to recover the missing signal. Uncheck Linux to see a different run disappear. Toggle the language or expand a row to inspect job timing and failed steps. Nothing on the page changes your CI.

**Why the gate matters.** Run the demo again without `--gate 'Merge gate'`, choosing a new output file. All three failures appear detectable because a summary job repeats the Windows failure. Inspect the workflow’s dependencies before excluding a summary. A job that also performs independent checks must stay in the analysis.

## Investigate a real repository

From this source checkout, replace `OWNER/REPO` and the workflow filename. Use a private output directory outside the repository. Omit `--workflow` for a first pass across workflows.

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
- **Reruns.** Check first-attempt job outcomes separately from final status. Cancellation followed by success cannot establish flakiness.
- **Potential duplicates.** Inspect disagreements on matching head SHAs. The [actual checkout](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) can differ across events.
- **Limits.** The replay keeps job outcomes fixed. Other failures may be unrelated. No observed losses, missing records or an empty history cannot establish coverage, savings or a safe skip. See [how it counts](METHOD.md).

## Privacy and development

Reports are standalone files. They make no automatic network requests. Clicking a real run or job link opens GitHub. Reports, JSON and snapshots may contain private paths, job and step labels, IDs and commit SHAs. Keep them out of commits and public issues. The CLI refuses to overwrite files. It has no built-in telemetry and never downloads logs. The optional installer has its own [telemetry controls](https://github.com/vercel-labs/skills#telemetry).

```sh
python3 -B -m unittest discover -s tests
```

Tests run offline. Contributions should include a synthetic regression case with expected behavior.

[MIT](LICENSE) · [Agent instructions](skills/ci-replay/SKILL.md) · [Releases](https://github.com/cubxxw/ci-replay/releases)
