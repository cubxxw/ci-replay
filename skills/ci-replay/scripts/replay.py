#!/usr/bin/env python3
"""Read-only GitHub Actions comparisons. Python 3.9+, no dependencies."""

import argparse
import base64
import hashlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
from urllib.parse import urlencode, quote

RUN = "id event workflow_id path head_sha created_at run_attempt status conclusion".split()
JOB = "id run_id run_attempt name started_at completed_at status conclusion".split()


def fields(row, keys):
    return {k: row.get(k) for k in keys}


def api(path, pages=False):
    cmd = ["gh", "api", "--hostname", "github.com", "--method", "GET", path]
    if pages:
        cmd += ["--paginate", "--slurp"]
    try:
        return json.loads(subprocess.check_output(cmd, timeout=120))
    except FileNotFoundError:
        raise ValueError(
            "Install GitHub CLI (gh) for --repo, or use --offline / --demo"
        ) from None
    except subprocess.CalledProcessError:
        raise ValueError(
            "GitHub read failed. Check gh authentication, Actions read access, workflow and rate limits."
        ) from None


def stamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not dt.tzinfo:
        raise ValueError("timestamps must include timezone")
    return dt.timestamp()


def single(r):
    return r["status"] == "completed" and r["run_attempt"] == 1


def failed(r):
    return single(r) and r["event"] == "pull_request" and r["conclusion"] == "failure"


def retried(r):
    return (
        r["event"] == "pull_request"
        and r["run_attempt"] > 1
        and r["status"] == "completed"
    )


def pairs(runs):
    groups = defaultdict(lambda: defaultdict(list))
    for r in runs:
        if r["head_sha"] and r["workflow_id"] and r["path"]:
            groups[(r["workflow_id"], r["path"], r["head_sha"])][r["event"]].append(r)
    for by in groups.values():
        if len(by["pull_request"]) == len(by["push"]) == 1:
            a, b = by["pull_request"][0], by["push"][0]
            if single(a) and single(b):
                yield a, b


def comparable(a, b):
    return all(r["conclusion"] in ("success", "failure") for r in (a, b))


def check_repo(repo):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII) or any(
        s in (".", "..") for s in repo.split("/")
    ):
        raise ValueError("Use OWNER/REPO on github.com")


def collect(repo, workflow, branch, sample):
    check_repo(repo)
    base = "repos/" + repo
    branch = branch or api(base)["default_branch"]
    route = base + "/actions/"
    if workflow:
        if "/" in workflow or workflow in (".", ".."):
            raise ValueError("Use a workflow file name or ID")
        route += "workflows/" + quote(workflow, safe="") + "/"
    runs = []
    for event in ("pull_request", "push"):
        page_size = min(100, sample)
        for page in range(1, (sample + page_size - 1) // page_size + 1):
            q = dict(event=event, per_page=page_size, page=page)
            if event == "push":
                q["branch"] = branch
            batch = api(route + "runs?" + urlencode(q))["workflow_runs"]
            for r in batch[: sample - (page - 1) * page_size]:
                if (
                    r["repository"]["full_name"].lower() != repo.lower()
                    or r["event"] != event
                    or (event == "push" and r["head_branch"] != branch)
                ):
                    raise ValueError("Unexpected run scope")
                runs.append(fields(r, RUN))
            if len(batch) < page_size:
                break
    wanted = {r["id"] for r in runs if failed(r) or retried(r)}
    for a, b in pairs(runs):
        if comparable(a, b):
            wanted.update([a["id"], b["id"]])
    print(
        f"Reading job metadata for {len(wanted)} runs, sequentially.", file=sys.stderr
    )
    for r in runs:
        rid = r["id"]
        if rid not in wanted:
            continue
        r["jobs"] = read_jobs(repo, rid)
    return dict(
        schema=1,
        repo=repo,
        branch=branch,
        runs=runs,
        fetched=datetime.now(timezone.utc).isoformat(),
    )


def read_jobs(repo, rid):
    check_repo(repo)
    if type(rid) is not int or rid <= 0:
        raise ValueError("Invalid run ID")
    parts = api(f"repos/{repo}/actions/runs/{rid}/attempts/1/jobs?per_page=100", True)
    rows = []
    for page in parts:
        for j in page["jobs"]:
            record = fields(j, JOB)
            if j["conclusion"] == "failure":
                record["failed_steps"] = [
                    fields(step, ("number", "name", "completed_at"))
                    for step in j.get("steps", [])
                    if step.get("conclusion") == "failure"
                ]
            rows.append(record)
    if len(rows) != parts[0]["total_count"]:
        raise ValueError(f"Incomplete job list for {rid}")
    return rows


def jobs(r):
    data = r.get("jobs", [])
    if len({j["id"] for j in data}) != len(data) or any(
        j["run_id"] != r["id"] or j["run_attempt"] != 1 or j["status"] != "completed"
        for j in data
    ):
        raise ValueError(f"Ambiguous job identity in run {r['id']}")
    return data


def timeline(r, gates=()):
    data = [j for j in jobs(r) if j["conclusion"] != "skipped"]
    if not data or not all(j["completed_at"] for j in data):
        return None

    def end(j):
        return stamp(j["completed_at"])

    red = sorted(
        (j for j in data if j["conclusion"] == "failure" and j["name"] not in gates),
        key=end,
    )
    start = stamp(r["created_at"])
    if not red or any(end(j) < start for j in data):
        return None

    def failure(j):
        started = stamp(j["started_at"]) if j.get("started_at") else None
        valid = started is not None and start <= started <= end(j)
        failed_steps = []
        for step in j.get("failed_steps", []):
            done = stamp(step["completed_at"]) if step.get("completed_at") else None
            usable = done is not None and (started if valid else start) <= done <= end(
                j
            )
            failed_steps.append(
                dict(
                    name=step["name"],
                    number=step["number"],
                    at_s=done - start if usable else None,
                )
            )
        return dict(
            failed_steps=failed_steps,
            name=j["name"],
            job=j["id"],
            at_s=end(j) - start,
            before_start_s=started - start if valid else None,
            elapsed_s=end(j) - started if valid else None,
        )

    first, last = end(red[0]), max(map(end, data))
    return dict(
        run=r["id"],
        first_s=first - start,
        last_s=last - start,
        gap_s=last - first,
        first_jobs=[j["name"] for j in red if end(j) == first],
        later_red=any(end(j) > first for j in red),
        failures=[failure(j) for j in red],
    )


def matched(a, b, gates=()):
    def index(r):
        names = Counter(j["name"] for j in jobs(r))
        return {
            j["name"]: j
            for j in jobs(r)
            if j["name"] not in gates
            and names[j["name"]] == 1
            and j["conclusion"] in ("success", "failure")
        }

    left, right = index(a), index(b)
    names = sorted(left.keys() & right.keys())
    diffs = [
        dict(
            name=n,
            pr_job=left[n]["id"],
            push_job=right[n]["id"],
            pr_result=left[n]["conclusion"],
            push_result=right[n]["conclusion"],
        )
        for n in names
        if left[n]["conclusion"] != right[n]["conclusion"]
    ]
    return dict(
        pr=a["id"],
        push=b["id"],
        sha=a["head_sha"],
        compared=len(names),
        differences=diffs,
    )


def retry_record(r, gates):
    """Keep first-attempt observations separate from the final run status."""
    data = jobs(r)
    red = [
        j["name"]
        for j in data
        if j["conclusion"] == "failure" and j["name"] not in gates
    ]
    if not data:
        state = "unavailable"
    elif red:
        state = "failure_observed"
    elif any(j["conclusion"] == "failure" for j in data):
        state = "gate_only"
    elif any(j["conclusion"] == "cancelled" for j in data):
        state = "cancellation_observed"
    else:
        state = "no_failure_observed"
    return dict(
        run=r["id"],
        attempts=r["run_attempt"],
        final=r["conclusion"],
        first_attempt=state,
        first_failed_jobs=red,
    )


def summary(runs, keep=(), drop=(), gates=()):
    prs = [r for r in runs if r["event"] == "pull_request"]
    bad = [r for r in prs if failed(r)]
    times, missing, gate_only = [], [], []
    incomplete = {}
    for r in bad:
        t = timeline(r, gates)
        if t:
            times.append(t)
        elif gates and timeline(r):
            gate_only.append(r["id"])
        else:
            missing.append(r["id"])
            rows = jobs(r)
            if not rows:
                reason = "no_jobs"
            elif not any(j["conclusion"] == "failure" for j in rows):
                reason = (
                    "cancelled_without_failed_job"
                    if any(j["conclusion"] == "cancelled" for j in rows)
                    else "no_failed_job"
                )
            else:
                reason = "incomplete_timing"
            incomplete[str(r["id"])] = reason
    retries = [retry_record(r, gates) for r in prs if retried(r)]
    links = list(pairs(runs))
    checked = [matched(a, b, gates) for a, b in links if comparable(a, b)]
    unique = defaultdict(list)
    for t in times:
        names = {j["name"] for j in t["failures"]}
        if len(names) == 1:
            unique[next(iter(names))].append(t["run"])
    result = dict(
        pr=len(prs),
        push=len(runs) - len(prs),
        pr_outcomes=dict(Counter(str(r["conclusion"] or "unfinished") for r in prs)),
        failed_once=len(bad),
        missing=missing,
        missing_reasons=incomplete,
        observed_pr_jobs=sorted({j["name"] for r in prs for j in jobs(r)}),
        gate_only=gate_only,
        measurable=len(times),
        later_red=sum(t["later_red"] for t in times),
        sole_failure_runs=dict(unique),
        reruns=retries,
        extra_attempts=sum(t["attempts"] - 1 for t in retries),
        first_attempt_observations=dict(Counter(t["first_attempt"] for t in retries)),
        medians={
            k: median(t[k] for t in times) if times else None
            for k in ("first_s", "last_s", "gap_s")
        },
        paired=len(links),
        comparable_pairs=sum(bool(c["compared"]) for c in checked),
        discordant_pairs=sum(bool(c["differences"]) for c in checked),
        compared_jobs=sum(c["compared"] for c in checked),
        discordant_jobs=sum(len(c["differences"]) for c in checked),
        pairs=checked,
        timelines=times,
    )
    if keep or drop:

        def visible(t):
            return any(
                (j["name"] in keep if keep else j["name"] not in drop)
                for j in t["failures"]
            )

        lost = [t["run"] for t in times if not visible(t)]
        result["what_if"] = dict(
            mode="keep" if keep else "drop",
            names=sorted(keep or drop),
            retained=len(times) - len(lost),
            lost_runs=lost,
            verdict="counterexample"
            if lost
            else "no_counterexample_observed"
            if times
            else "insufficient_data",
        )
    return result


def analyze(snap, keep=(), drop=(), gates=(), workflow=None):
    if snap.get("schema", 1) != 1:
        raise ValueError("Unsupported snapshot format")
    runs = snap["runs"]
    if not isinstance(runs, list) or len({r["id"] for r in runs}) != len(runs):
        raise ValueError("Invalid or duplicate run IDs, refresh snapshot")
    by = defaultdict(list)
    for r in runs:
        if r["event"] not in ("push", "pull_request"):
            raise ValueError("Unexpected event")
        for key in ("id", "workflow_id", "run_attempt"):
            if type(r[key]) is not int or r[key] < 1:
                raise ValueError("Invalid numeric identifier")
        if workflow and workflow not in (
            str(r["workflow_id"]),
            r["path"],
            r["path"].split("/")[-1],
        ):
            continue
        if "jobs" in r:
            for j in jobs(r):
                if (
                    not isinstance(j["name"], str)
                    or not j["name"]
                    or type(j["id"]) is not int
                    or j["id"] <= 0
                ):
                    raise ValueError("Invalid job name or ID")
        by[str(r["workflow_id"]) + " " + r["path"]].append(r)
    if workflow and runs and not by:
        raise ValueError("No such workflow in this snapshot")
    if keep and drop:
        raise ValueError("Choose keep or drop")
    selected = set(keep or drop)
    if selected.intersection(gates):
        raise ValueError("A summary gate cannot be selected as evidence")
    if (selected or gates) and len(by) > 1:
        raise ValueError("Choose --workflow before comparing names across workflows")
    if selected or gates:
        seen = {
            j["name"]
            for group in by.values()
            for r in group
            if r["event"] == "pull_request"
            for j in jobs(r)
        }
        unknown = (selected | set(gates)) - seen
        if unknown:
            raise ValueError(
                "No observed PR job with exact name(s): " + json.dumps(sorted(unknown))
            )
    return {k: summary(v, keep, drop, gates) for k, v in sorted(by.items())}


def render(snap, reports):
    def evidence(rid):
        if snap.get("synthetic"):
            return f"demo run {rid}"
        return f"https://github.com/{snap['repo']}/actions/runs/{rid}"

    print(
        "CI Replay",
        json.dumps(snap["repo"]),
        "PR vs push to",
        json.dumps(snap["branch"]),
    )
    if snap.get("synthetic"):
        print("Synthetic example. No requests made.")
    if not reports:
        print("No matching runs. Insufficient data. Keep the current checks.")
    for key, z in reports.items():
        print("\n" + json.dumps(key), f"PR {z['pr']}, push {z['push']}")
        print("PR outcomes:", json.dumps(z["pr_outcomes"], sort_keys=True))
        if z["reruns"]:
            print(
                f"Retried PR runs: {len(z['reruns'])}, extra attempts: {z['extra_attempts']}.",
                "First attempt:",
                json.dumps(z["first_attempt_observations"], sort_keys=True),
            )
        n = z["measurable"]
        print(
            f"Single-attempt PR failures: {z['failed_once']}. Measured: {n}. "
            f"Missing: {len(z['missing'])}. Gate-only: {len(z['gate_only'])}. Later red: {z['later_red']}."
        )
        if z["missing_reasons"]:
            print(
                "Unmeasured:", json.dumps(dict(Counter(z["missing_reasons"].values())))
            )
        if n:
            m = z["medians"]
            print(
                f"Medians: first failure {m['first_s']:g}s, last completion {m['last_s']:g}s, "
                f"per-run gap {m['gap_s']:g}s."
            )
            t = max(z["timelines"], key=lambda t: t["gap_s"])
            print(
                f"Largest gap {t['gap_s']:g}s",
                evidence(t["run"]),
                "first",
                json.dumps(t["first_jobs"]),
            )
            signal = t["failures"][0]
            if signal["before_start_s"] is not None:
                print(
                    f"  First failing job: {signal['before_start_s']:g}s before start, "
                    f"{signal['elapsed_s']:g}s elapsed. Before-start includes dependencies."
                )
            for step in signal["failed_steps"]:
                when = f" at +{step['at_s']:g}s" if step["at_s"] is not None else ""
                print("  Failed step" + when + ":", json.dumps(step["name"]))
            for name, ids in sorted(
                z["sole_failure_runs"].items(), key=lambda it: -len(it[1])
            ):
                print(
                    "Only observed failing name:",
                    json.dumps(name),
                    f"in {len(ids)} run(s). Example:",
                    evidence(ids[0]),
                )
        else:
            print("Insufficient failure history for a timing or selection estimate.")
        if z["paired"]:
            print(
                f"Same-head pairs: {z['paired']}. With comparable jobs: {z['comparable_pairs']}. "
                f"With disagreement: {z['discordant_pairs']}."
            )
            for c in z["pairs"]:
                if c["differences"]:
                    print(
                        "Example pair with different results:",
                        evidence(c["pr"]),
                        evidence(c["push"]),
                    )
                    for diff in c["differences"]:
                        print(
                            " ",
                            json.dumps(diff["name"]),
                            diff["pr_result"],
                            "vs",
                            diff["push_result"],
                        )
                    break
        if "what_if" in z:
            w = z["what_if"]
            if n:
                print(
                    f"{w['mode'].upper()} {json.dumps(w['names'])}: retained a failure in {w['retained']}/{n}. "
                    f"Lost signal in {len(w['lost_runs'])}/{n}."
                )
                for rid in w["lost_runs"]:
                    print("  Lost:", evidence(rid))
                if not w["lost_runs"]:
                    print(
                        "No counterexample in this sample. This does not establish coverage."
                    )
    print(
        "\nJob outcomes only. Check summary gates, dependencies and setup errors. "
        "No savings, cause or safe skips inferred."
    )


def write_new(path, content):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(content)


def html_report(payload, language):
    """Keep all snapshot text in a non-executable JSON data block."""
    template = Path(__file__).resolve().parents[1] / "assets" / "report.html"
    data = json.dumps(payload, allow_nan=False, ensure_ascii=True).replace(
        "<", r"\u003c"
    )
    document = template.read_text(encoding="utf-8")
    script = document.split("<script>", 1)[1].split("</script>", 1)[0]
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return (
        document.replace("__SCRIPT_HASH__", digest)
        .replace('lang="en"', f'lang="{language}"', 1)
        .replace("<!--REPORT_DATA-->", data, 1)
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--repo", help="OWNER/REPO on GitHub.com (requires gh)")
    g.add_argument(
        "--offline", type=Path, help="Replay a saved snapshot without network access"
    )
    g.add_argument(
        "--demo",
        action="store_true",
        help="Use bundled synthetic data without network access",
    )
    p.add_argument(
        "--workflow", help="Workflow filename or ID, also filters offline data"
    )
    p.add_argument(
        "--branch", help="Push comparison branch (default: repository default)"
    )
    p.add_argument(
        "--sample", type=int, help="Runs per event, newest first (default 20)"
    )
    p.add_argument(
        "--save", type=Path, help="Write metadata snapshot to a NEW local file"
    )
    selection = p.add_mutually_exclusive_group()
    selection.add_argument(
        "--keep", action="append", help="Only keep this exact job name (repeatable)"
    )
    selection.add_argument(
        "--drop", action="append", help="Exclude this exact job name (repeatable)"
    )
    p.add_argument(
        "--gate",
        action="append",
        help="Ignore a verified summary job as independent evidence (repeatable)",
    )
    p.add_argument(
        "--json", action="store_true", help="Include full comparisons and timelines"
    )
    p.add_argument(
        "--html", type=Path, help="Write an interactive report to a NEW local HTML file"
    )
    p.add_argument(
        "--lang",
        choices=("en", "zh-CN"),
        help="Initial language for --html (default en)",
    )
    a = p.parse_args()
    if a.lang and not a.html:
        p.error("--lang requires --html")
    if a.html and a.html.exists():
        p.error("Refusing to overwrite a report")
    if a.html and a.save and a.html.resolve() == a.save.resolve():
        p.error("Choose separate report and snapshot paths")
    if not a.repo and (a.branch or a.sample is not None or a.save):
        p.error("Branch, sample and save require --repo")
    if a.sample is not None and a.sample < 1:
        p.error("Choose a positive sample size")
    if a.save and a.save.exists():
        p.error("Refusing to overwrite a snapshot")
    if a.repo:
        snap = collect(a.repo, a.workflow, a.branch, a.sample or 20)
    else:
        source = (
            Path(__file__).resolve().parents[1] / "assets" / "demo.json"
            if a.demo
            else a.offline
        )
        snap = json.loads(source.read_text(encoding="utf-8"))
    check_repo(snap["repo"])
    if not isinstance(snap["branch"], str) or not snap["branch"]:
        raise ValueError("Missing branch")
    reports = analyze(
        snap,
        a.keep or (),
        a.drop or (),
        a.gate or (),
        a.workflow if not a.repo else None,
    )
    payload = dict(
        schema=1,
        repo=snap["repo"],
        branch=snap["branch"],
        synthetic=bool(snap.get("synthetic")),
        fetched=snap.get("fetched"),
        gates=a.gate or [],
        workflows=reports,
    )
    if a.html:
        page = html_report(payload, a.lang or "en")
    if a.save:
        write_new(a.save, json.dumps(snap, allow_nan=False))
    if a.html:
        write_new(a.html, page)
        print("Local HTML report:", ascii(str(a.html.resolve())), file=sys.stderr)
    if (a.drop or a.keep) and not a.gate and not a.json:
        print(
            "No summary jobs excluded. Verify dependencies before trusting retained signals."
        )
    if a.json:
        print(json.dumps(payload, allow_nan=False))
    else:
        render(snap, reports)


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
    ) as exc:
        sys.exit("No verdict: " + ascii(str(exc)))
