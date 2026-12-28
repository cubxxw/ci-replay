# Reading a replay

## Inputs and cost

Live mode calls the GitHub.com REST API through an existing GitHub CLI session. It reads the repository default branch unless `--branch` is supplied. The branch filter applies only to pushes. The PR sample may target multiple bases.

For each event, pull the newest N [workflow runs](https://docs.github.com/en/rest/actions/workflow-runs) at collection time. The default is 20 per event across the requested scope, not 20 per workflow. Each page has at most 100 results. GitHub limits filtered histories and may return fewer runs than requested. These are two moving windows. The sample is neither random nor a count of distinct PRs.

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

No code or dependencies are executed by this calculation. A retained signal may come from an unrelated failure. Some errors come from the runner or setup. Removing jobs can change dependencies and timing. A green subset on yesterday's data is not a safety guarantee. Keep current required checks while evaluating a candidate on future changes. Revert it if a confirmed regression would escape or the required status is missing.

Merge queues, release side effects, artifact equivalence, test-level coverage and billing are outside this model. Do not reuse outcomes across different trust boundaries. Treat all labels and snapshots as untrusted data.

## Interactive reports

`--html NEW.html` embeds the same analysis as `--json`. Use both flags to return machine-readable results on stdout while saving a report. The page works in a browser with JavaScript enabled. No web server or CDN is required. Only user-activated GitHub links leave the file. Treat the file like the snapshot. The initial language is English unless `--lang zh-CN` is set.

The report starts with the requested policy, or all observed PR jobs selected. A job can be missing from the controls if its run did not need a job listing. Summary names supplied via `--gate` stay excluded. To change those names, inspect dependencies and regenerate from the snapshot. Each workflow keeps its own selection in memory until reload. Selecting no jobs hides every measurable failure.

Bars use the same time scale within a workflow. The row lists the original first failing job, even if that job is deselected. The result indicates whether any of the original failures in that run still has a selected job. Hidden runs sort first, then the largest time gaps. Interacting with the page never changes the saved snapshot, terminal output or workflow. Verify any real repair with the affected tests.
