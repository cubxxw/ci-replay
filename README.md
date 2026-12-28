# CI Replay

**Which past failures would disappear if you dropped a CI job?**

Replay GitHub Actions history before changing the test matrix. Get the affected runs, the first failed step reported for a job, and the time between the first failed job and the last completion. Use it from a terminal or as an [Agent Skill](https://agentskills.io/specification).

[中文说明](README.zh-CN.md) · [How it counts](METHOD.md) · [Releases](https://github.com/cubxxw/ci-replay/releases)

## Try it offline

Python 3.9+ with the standard library. No account, daemon, pip install or API key for the demo.

```sh
git clone https://github.com/cubxxw/ci-replay.git
cd ci-replay
python3 skills/ci-replay/scripts/replay.py --demo --drop Windows --gate 'Merge gate'
```

The example has three failed PR runs with one attempt each. Moving Windows out of PR checks would have hidden the only failing test in run 1.

```text
DROP ["Windows"]: retained a failure in 2/3. Lost signal in 1/3.
  Lost: demo run 1
```

Run it again without `--gate 'Merge gate'`. The raw result changes to 3/3 retained. The catch is that the gate only repeated a Windows failure. **Check the workflow's dependencies before interpreting the result.** CI Replay keeps that decision explicit because a summary job can also perform independent work.

## Install as a skill

From the project where you want to use the skill, run the [Skills CLI](https://github.com/vercel-labs/skills) and choose your agent.

```sh
npx skills add cubxxw/ci-replay --skill ci-replay
```

Alternatively, copy [skills/ci-replay](skills/ci-replay) into your agent's skills folder, including the scripts and assets. The [release ZIP](https://github.com/cubxxw/ci-replay/releases/latest) contains that folder. Node is only needed for the optional installer.

Ask the agent:

> Use ci-replay to check whether moving Windows tests to nightly would have hidden any recent PR failures. Verify summary jobs in the workflow, link one concrete run and tell me what you could not measure. Do not edit CI.

## Read a repository

Install [GitHub CLI](https://cli.github.com/) and use an authorized session with Actions read access on github.com. Replace OWNER/REPO and the workflow filename. For a repository-wide first look, omit `--workflow`.

```sh
python3 skills/ci-replay/scripts/replay.py --repo OWNER/REPO --workflow ci.yml --sample 40 --save local.snapshot.json
```

Use exact **job display names**, including matrix values. The JSON report lists `observed_pr_jobs` from the PR job lists actually fetched. Replaying a snapshot makes no API calls.

```sh
python3 skills/ci-replay/scripts/replay.py --offline local.snapshot.json --json
python3 skills/ci-replay/scripts/replay.py --offline local.snapshot.json --drop Windows --gate 'Merge gate'
python3 skills/ci-replay/scripts/replay.py --offline local.snapshot.json --keep Linux --keep Windows
```

- **Earlier feedback.** A job may fail while other platforms are still running. Investigate early and let the remaining checks finish. The gap is elapsed time, not a cost estimate.
- **Reruns.** Look at first-attempt job outcomes separately from final run status. A cancelled first attempt that later passes does not prove flakiness.
- **Possible duplicates.** Compare PR and push runs with the same workflow and head SHA. A differing result is a reason to inspect the inputs. The [actual checkout](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) can differ.
- **No data.** An empty history, missing job details or only a failed summary is not evidence that a check is redundant.

## A real example

In [Vite run 52217584784](https://github.com/vitejs/vite/actions/runs/52217584784), the lint job failed 45 seconds after creation. A macOS job failed at 188 seconds. The last job ended at 296 seconds. Investigating at the first signal could start 251 seconds earlier than waiting for the end. Cancelling at that moment would also lose the later signal. These are timestamps, not measured productivity gains. The bundled fixture is synthetic and remains usable if GitHub expires a run.

## Scope and privacy

Online mode uses read-only GitHub REST requests via `gh`. No log downloads, workflow edits, retries, uploads or built-in telemetry. Only `--save` writes a snapshot. Reports and snapshots can contain private repository names, SHAs, paths, job labels, failed step labels and IDs. Keep them out of commits and public issues. The optional Skills CLI has its own [telemetry controls](https://github.com/vercel-labs/skills#telemetry).

The comparison is historical. It does not model a new dependency graph, guarantee coverage, estimate bills or authorize removing required checks. See [METHOD.md](METHOD.md) for sampling, exclusions, interpretation and usage limits.

## Development

```sh
python3 -B -m unittest discover -s tests
```

The tests run offline. For a contribution, add a small synthetic regression case and include the expected result. Please keep real logs, credentials and private snapshots out of patches and issue reports.

[MIT](LICENSE)
