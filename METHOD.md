# Reading a replay

## Inputs and cost

Live mode calls the GitHub.com REST API through an existing GitHub CLI session. It reads the repository default branch unless `--branch` is supplied. The branch filter applies only to pushes. The PR sample may target multiple bases.

For each event, pull the newest N [workflow runs](https://docs.github.com/en/rest/actions/workflow-runs) at collection time. The default is 20 per event across the requested scope, not 20 per workflow. Each page has at most 100 results. GitHub limits filtered histories and may return fewer runs than requested. These are two moving windows. The sample is neither random nor a count of distinct PRs.

Each workflow lists `unfinished_runs` from the same [run records](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-repository). Each item carries the run ID, event, attempt and status at capture. Unrecognized active states appear as `unknown`. These entries need no job requests and do not enter failure timing, completed reruns or paired comparisons. The link opens the run on GitHub, where a later attempt may already have finished. Inspect individual jobs before attributing a delay to runner capacity.

Read [first-attempt jobs](https://docs.github.com/en/rest/actions/workflow-jobs) sequentially for single-attempt failed PR runs, completed PR reruns and successful or failed runs in eligible pairs. Each run adds one request per job page. The number of included jobs is checked against the endpoint total. Errors abort collection rather than silently filling in an empty history. A stale or interrupted live query can be repeated. Save once with `--save FILE` to avoid repeat reads while comparing policies. An existing file is never overwritten.

## Evidence and exclusions

| Measure | Unit and rule |
| --- | --- |
| Failure sample | Completed PR runs with run_attempt 1 and conclusion failure. A measurable run needs a failed job outside declared gates and valid completion times for non-skipped jobs. |
| First failure | Earliest measured job failure completion minus run creation. Tied failures count together. Step offsets are relative to run creation and may be absent. |
| Last completion | Last non-skipped job completion minus run creation, including selected summary gates and cancelled jobs. |
| Gap | Last completion minus first failure for each run, then median across runs. This is not a difference of medians. |
| Before start | Time from run creation to job start. This includes upstream dependencies and scheduling. It is not pure runner queue time. |
| Reruns | For completed retried PR runs, count attempts beyond the first and report observed first-attempt job signals separately from the final run status. Intermediate attempts are not inspected. |
| Same-head pairs | Within one repository, exactly one PR and one push with the same workflow ID, path and head SHA in the window. Both must be completed single attempts. Only successful or failed runs with uniquely named matching success/failure jobs contribute comparisons. Declared gates are excluded. |

A successful CLI exit means analysis completed. It does not indicate that CI passed. A missing history can return an empty workflows object. Requests with an unknown job name or an ambiguous workflow scope fail with a nonzero exit. Errors do not produce a successful JSON report. JSON reports and snapshots are different files. Use the snapshot written by `--save` with `--offline`.

## Counterfactual

For each measurable run, form the set of failed job names after removing declared summary-only names. A policy loses the run's signal if this set has no retained name. A gate-only failure is reported separately. If a job name was reused for different responsibilities across revisions, split the sample or inspect those revisions before assigning a role. Use exact display names, including platform and version. Selection applies to all jobs sharing a display name. Duplicate names are excluded from pair comparisons.

For each eligible pair, read `uncompared` before `differences`. A name recorded on just one side is `pr_only` or `push_only`. A skipped job on the other side is present and has its own outcome. Repeated names on either side are `ambiguous`. Shared names without two pass/fail results have reason `outcome`. If the snapshot omits a job list, `missing_job_lists` identifies the side and no names are inferred to be absent. `incomplete_pairs` counts pairs with either kind of gap, including pairs with zero comparable jobs. It can overlap with the disagreement count.

Declared summaries appear separately in `excluded_gates` and do not create a gap. A declaration applies to the exact name on both events. Check the dependencies, conditions and steps before reusing a review. A reviewed revision records what was inspected. It cannot detect a change in job responsibilities. For failed first-attempt PRs where every recorded failure is a declared summary, `isolated_gate_failures` lists the run and job IDs, job name and recorded failed step names. This is a prompt to recheck the exclusion. Other jobs may have been skipped or cancelled. It does not establish that the job changed roles.

The underlying counts stay separate. Runs with complete timing in this group remain in `gate_only`. Runs without usable timing remain in `missing`. Neither group enters the replay denominator. Check the workflow and invoked scripts for both events when names, dependencies, conditions or commands change, or when only the excluded jobs fail. If uncertain, replay without `--review` or `--gate` and inspect the difference.

No code or dependencies are executed by this calculation. A retained signal may come from an unrelated failure. Some errors come from the runner or setup. Removing jobs can change dependencies and timing. A green subset on yesterday's data is not a safety guarantee. Keep current required checks while evaluating a candidate on future changes. Revert it if a confirmed regression would escape or the required status is missing.

Merge queues, release side effects, artifact equivalence, test-level coverage and billing are outside this model. Do not reuse outcomes across different trust boundaries. Treat all labels and snapshots as untrusted data.

## Interactive reports

`--html NEW.html` embeds the same analysis as `--json`. Use both flags to return machine-readable results on stdout while saving a report. The page works in a browser with JavaScript enabled. No web server or CDN is required. Only user-activated GitHub links leave the file. Treat the file like the snapshot. The initial language is English unless `--lang zh-CN` is set.

The report starts with the requested policy, or all observed PR jobs selected. A job can be missing from the controls if its run did not need a job listing. Summary names supplied via `--gate` stay excluded. To change those names, inspect dependencies and regenerate from the snapshot. Each workflow keeps its own selection in memory until reload. Selecting no jobs hides every measurable failure.

Bars use the same time scale within a workflow. The row lists the original first failing job, even if that job is deselected. The result indicates whether any of the original failures in that run still has a selected job. Hidden runs sort first, then the largest time gaps. Interacting with the page never changes the saved snapshot, terminal output or workflow. Verify any real repair with the affected tests.

## Review and verification

The default sample contains up to 20 runs per event across the requested scope. Fewer than three measurable failures prompts a larger sample. This is a display rule, not a statistical confidence estimate. The headline prioritizes the job name with the most sole failures, breaking ties by name. A checkout or job setup label prompts inspection. It cannot establish a root cause. Optional `--check-runners` reads check annotations on cancelled jobs only when a single-attempt PR failed without a failed job. It retains a flag for an explicit platform acquisition message. Missing evidence stays unknown.

Pass a private review with `--offline BASE --review review.json` instead of `--gate`. The report shows the source revision so another person can inspect it. This is an attestation by the reviewer, not automatic YAML analysis. Use the exact repository, workflow ID, path and display names in the snapshot.

```json
{
  "repo": "example/project",
  "workflow_id": 123,
  "path": ".github/workflows/ci.yml",
  "revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "reviewer": "agent",
  "gates": [],
  "needs": {"Build": ["Schema"]},
  "unassigned_jobs": []
}
```

- Omit the review and gate flags when dependencies are unknown. An empty reviewed gate list means the reviewer found no pure summaries. A nonempty list removes those names from independent signals. Never infer these roles from labels.
- Optional `reviewer` records whether a human (`human`) or agent (`agent`) reviewed the source. It is self-reported.
- Optional `needs` lists **all** confirmed direct prerequisites for a job. Use it only for consistent dependencies across revisions. The interval runs from the last uniquely identified successful prerequisite completion to job start. It includes scheduling overhead. Missing, duplicated, skipped or overlapping prerequisites yield no estimate.
- Optional `unassigned_jobs` lists cancelled PR job IDs independently confirmed by GitHub annotations. It only explains missing observations. It cannot change the loss denominator.
- Timing cards use per-run intervals and show each sample size. For the highlighted signal they require a single independent failing job instance. The first failed step end to that job end is potential diagnostic lead time. The first failed job end to workflow completion uses all measurable failures. Both can coexist with a long wait before startup. Neither measures when a human saw an error.

### Comparing a repair

`--run ID --save AFTER` reads a single completed PR and its first-attempt jobs, including successful step labels for verification. It rejects reruns. `--verify AFTER` uses a separate offline snapshot. It requires the same repository, push branch scope, workflow ID and path, a distinct PR run created after the baseline window and capture time, and matching synthetic status. Push branch scope does not establish a PR's base. Supply the independently obtained full head SHA with `--expect-sha`. Without it verification remains provisional.

The comparison checks the formerly failed job names, their successful conclusions and the names of originally failing steps. It includes independent failures even without usable timestamps and checks name uniqueness against all sibling jobs and steps, including skipped ones. Old snapshots without step uniqueness metadata remain replayable but cannot confirm a repair. A missing step list, skipped, renamed or ambiguous match requires review. A workflow may be green without confirming the original failures. A confirmation covers these labels only. Compare actual checkout, commands, step conditions, test counts and environments separately. A new run stays outside historical medians and counts. Both snapshots and the review remain private. Copied plans use fixed instructions and evidence links, never raw step text.
