#!/usr/bin/env python3
"""Check that every job of the action harness is in the needs: of the job that certifies it.

The harness is test-actions.yml and the five workflows it calls by area, test-actions-<area>.yml
(#415). Each area's file ends with a `certify` job, run if: always(), which fails unless every job
in its needs: succeeded, and so fails its caller; harness-summary, the one required check, does the
same for the jobs in test-actions.yml, the callers included. Neither sees a job left out of its
needs:. A caller reports success when jobs in the file it calls were skipped, so such a job in an
area's file passes unseen when it is skipped, and one in test-actions.yml even when it fails (#417).

So this fails, naming the file and the job, when:

  - a job in test-actions.yml is not in harness-summary's needs:;
  - a job in a workflow that the harness calls, as `uses: ./.github/workflows/<file>` from a job, is
    not in that file's certify job's needs:, or the file has no certify job. A workflow called
    from such a file is read the same way;

apart from the jobs in LEFT_OUT, which must be skipped, and the workflows in NOT_CERTIFIED. An entry
in LEFT_OUT that names a file this does not read, a job its file does not have, or a job that is in
needs: fails too, and so does one in NOT_CERTIFIED that the harness does not call, so neither list
can hide a renamed job or file. And it fails when it reads no area's file, or a file with no job to
certify, so it cannot pass by reading nothing.

Usage:

  python3 scripts/check-harness-needs.py              check .github/workflows/
  python3 scripts/check-harness-needs.py --self-test  check the check, on small made-up harnesses

The gate in test-actions.yml runs both, after actionlint, which reports a malformed workflow or a
needs: naming no job first. Needs PyYAML (scripts/requirements.txt).
"""

import copy
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
HARNESS = "test-actions.yml"
SUMMARY = "harness-summary"
CERTIFY = "certify"
LOCAL = "./.github/workflows/"

# The jobs left out of their file's certify needs:, or harness-summary's, and why. Both fail a job
# that was skipped, so a job that must be skipped stays out of them, and another job checks that it
# was skipped.
LEFT_OUT = {
    ("test-actions-latex.yml", "pdf-check-switch-off-job"):
        "stands in for templates/ci.yml's pdf-check job under PDF_CHECK 'false', so it must be "
        "skipped; pdf-check-switch-verify checks that it was",
}

# The workflows the harness calls that have no certify job, and why. A workflow they call is not
# read either.
NOT_CERTIFIED = {
    "validate-containers.yml":
        "container-images calls it, and its jobs skip by design: build and smoke when no image "
        "changed, cleanup and notify-failure on every call, since they run only on its own "
        "pull_request closed trigger",
}


def needs_of(job):
    needs = job.get("needs") if isinstance(job, dict) else None
    if isinstance(needs, str):
        return {needs}
    return set(needs) if isinstance(needs, list) else set()


def check(load, left_out, not_certified):
    """Return each finding as (file, message), and the numbers of files and jobs checked.

    load(name) returns the parsed workflow .github/workflows/<name>, or raises.
    """
    findings = []
    read = {}  # file: (its jobs but its anchor, its anchor's needs:)
    seen, queue, called_not_certified = set(), [HARNESS], set()
    while queue:
        name = queue.pop(0)
        if name in seen:
            continue
        seen.add(name)
        anchor = SUMMARY if name == HARNESS else CERTIFY
        try:
            doc = load(name)
        except (OSError, yaml.YAMLError) as e:
            findings.append((name, f"cannot be read, so its jobs cannot be checked: {e}"))
            continue
        jobs = doc.get("jobs") if isinstance(doc, dict) else None
        if not isinstance(jobs, dict) or not jobs:
            findings.append((name, "has no jobs, so this checked nothing in it"))
            continue
        for job in jobs.values():
            uses = job.get("uses") if isinstance(job, dict) else None
            if isinstance(uses, str) and uses.startswith(LOCAL):
                called = uses[len(LOCAL):]
                if called in not_certified:
                    called_not_certified.add(called)
                else:
                    queue.append(called)
        if anchor not in jobs:
            findings.append((name, f"has no {anchor} job, so nothing fails when one of its jobs is "
                                   f"skipped: end it with one, as each test-actions-<area>.yml does, "
                                   f"or add the file to NOT_CERTIFIED in scripts/check-harness-needs.py, "
                                   f"saying why"))
            continue
        others = [j for j in jobs if j != anchor]
        if not others:
            findings.append((name, f"has no job but {anchor}, so this checked nothing in it"))
            continue
        needs = needs_of(jobs[anchor])
        read[name] = (set(others), needs)
        unseen = "fails" if name == HARNESS else "is skipped"
        for job_id in others:
            if job_id not in needs and (name, job_id) not in left_out:
                findings.append((name, f"job {job_id} is not in {anchor}'s needs:, so nothing sees it "
                                       f"when it {unseen}. Add it there; or, if it must be skipped, "
                                       f"add it to LEFT_OUT in scripts/check-harness-needs.py, saying "
                                       f"why, and check its skip from another job"))

    if HARNESS in read and len(read) == 1:
        findings.append((HARNESS, f"calls no workflow that has a {CERTIFY} job, so this checked no "
                                  f"area's file"))
    for (name, job_id) in left_out:
        anchor = SUMMARY if name == HARNESS else CERTIFY
        if name not in seen:
            findings.append((name, f"LEFT_OUT names it, with job {job_id}, but the harness does not "
                                   f"call it: drop the entry from scripts/check-harness-needs.py"))
        elif name not in read:
            continue  # reported above
        elif job_id not in read[name][0]:
            findings.append((name, f"LEFT_OUT names job {job_id}, which this file does not have: "
                                   f"drop the entry from scripts/check-harness-needs.py, or rename it"))
        elif job_id in read[name][1]:
            findings.append((name, f"LEFT_OUT names job {job_id}, which is in {anchor}'s needs:, so "
                                   f"it is not left out: drop the entry from "
                                   f"scripts/check-harness-needs.py"))
    for name in not_certified:
        if name not in called_not_certified:
            findings.append((name, "NOT_CERTIFIED names it, but the harness does not call it: drop "
                                   "the entry from scripts/check-harness-needs.py"))
    return findings, len(read), sum(len(jobs) for jobs, _ in read.values())


def load_file(name):
    with open(WORKFLOWS / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def report(findings):
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for name, message in findings:
        path = f".github/workflows/{name}"
        if in_actions:
            text = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print(f"::error file={path}::{path}: {text}")
        else:
            print(f"{path}: {message}", file=sys.stderr)


def main():
    findings, files, jobs = check(load_file, LEFT_OUT, NOT_CERTIFIED)
    if findings:
        report(findings)
        return 1
    print(f"✅ each of the {jobs} jobs in the harness's {files} files is in its file's {CERTIFY} "
          f"job's needs:, or {SUMMARY}'s, apart from the {len(LEFT_OUT)} in LEFT_OUT")
    return 0


# A small harness, complete: an area's file with a job left out, and a called workflow that is
# not certified.
BASE = {
    HARNESS: {"jobs": {
        "gate": {},
        "every-action": {"needs": "gate"},
        "area": {"needs": "gate", "uses": LOCAL + "test-actions-area.yml"},
        "images": {"needs": "gate", "uses": LOCAL + "validate.yml"},
        SUMMARY: {"needs": ["gate", "every-action", "area", "images"]},
    }},
    "test-actions-area.yml": {"jobs": {
        "one": {},
        "two": {"needs": "one"},
        "must-skip": {"needs": "one"},
        CERTIFY: {"needs": ["one", "two"]},
    }},
    "validate.yml": {"jobs": {"build": {}, "cleanup": {}}},
}
BASE_LEFT_OUT = {("test-actions-area.yml", "must-skip"): "a reason"}
BASE_NOT_CERTIFIED = {"validate.yml": "a reason"}


def case_jobs(files, name):
    return files[name]["jobs"]


# Each case: its name; what it changes in a copy of BASE and its lists; and None if it must pass,
# else the file and a phrase that one of its findings must name.
CASES = [
    ("complete", lambda f, lo, nc: None, None),
    ("certify misses a job",
     lambda f, lo, nc: case_jobs(f, "test-actions-area.yml")[CERTIFY]["needs"].remove("two"),
     ("test-actions-area.yml", "job two is not in certify's needs:")),
    ("harness-summary misses a job",
     lambda f, lo, nc: case_jobs(f, HARNESS)[SUMMARY]["needs"].remove("every-action"),
     (HARNESS, "job every-action is not in harness-summary's needs:")),
    ("harness-summary misses a caller",
     lambda f, lo, nc: case_jobs(f, HARNESS)[SUMMARY]["needs"].remove("area"),
     (HARNESS, "job area is not in harness-summary's needs:")),
    ("needs: as one name",
     lambda f, lo, nc: (case_jobs(f, "test-actions-area.yml").pop("two"),
                        case_jobs(f, "test-actions-area.yml")[CERTIFY].update(needs="one")),
     None),
    ("an area's file with no certify job",
     lambda f, lo, nc: case_jobs(f, "test-actions-area.yml").pop(CERTIFY),
     ("test-actions-area.yml", "has no certify job")),
    ("an area's file with no job but certify",
     lambda f, lo, nc: (f["test-actions-area.yml"].update(jobs={CERTIFY: {"needs": []}}), lo.clear()),
     ("test-actions-area.yml", "has no job but certify")),
    ("a called workflow left off NOT_CERTIFIED",
     lambda f, lo, nc: nc.clear(),
     ("validate.yml", "has no certify job")),
    ("a workflow called from an area's file",
     lambda f, lo, nc: (case_jobs(f, "test-actions-area.yml").update(
                            nested={"uses": LOCAL + "nested.yml"}),
                        case_jobs(f, "test-actions-area.yml")[CERTIFY]["needs"].append("nested"),
                        f.update({"nested.yml": {"jobs": {"inner": {}}}})),
     ("nested.yml", "has no certify job")),
    ("a called workflow that is missing",
     lambda f, lo, nc: case_jobs(f, HARNESS)["area"].update(uses=LOCAL + "test-actions-gone.yml"),
     ("test-actions-gone.yml", "cannot be read")),
    ("no area's file",
     lambda f, lo, nc: (case_jobs(f, HARNESS).pop("area"),
                        case_jobs(f, HARNESS)[SUMMARY]["needs"].remove("area"), lo.clear()),
     (HARNESS, "checked no area's file")),
    ("no jobs at all",
     lambda f, lo, nc: f[HARNESS].update(jobs={}),
     (HARNESS, "has no jobs")),
    ("LEFT_OUT names a job the file does not have",
     lambda f, lo, nc: lo.update({("test-actions-area.yml", "renamed"): "a reason"}),
     ("test-actions-area.yml", "LEFT_OUT names job renamed, which this file does not have")),
    ("LEFT_OUT names a job that is in needs:",
     lambda f, lo, nc: case_jobs(f, "test-actions-area.yml")[CERTIFY]["needs"].append("must-skip"),
     ("test-actions-area.yml", "LEFT_OUT names job must-skip, which is in certify's needs:")),
    ("LEFT_OUT names a file the harness does not call",
     lambda f, lo, nc: lo.update({("test-actions-other.yml", "x"): "a reason"}),
     ("test-actions-other.yml", "the harness does not call it")),
    ("NOT_CERTIFIED names a file the harness does not call",
     lambda f, lo, nc: nc.update({"other.yml": "a reason"}),
     ("other.yml", "NOT_CERTIFIED names it")),
]


def self_test():
    failures = 0
    for name, change, want in CASES:
        files = copy.deepcopy(BASE)
        left_out, not_certified = dict(BASE_LEFT_OUT), dict(BASE_NOT_CERTIFIED)
        change(files, left_out, not_certified)

        def load(n, files=files):
            if n not in files:
                raise FileNotFoundError(f"no such file: {n}")
            return files[n]

        findings, _, _ = check(load, left_out, not_certified)
        if want is None:
            ok = not findings
        else:
            ok = any(f == want[0] and want[1] in m for f, m in findings)
        if ok:
            print(f"✓ {name}: {'fail' if findings else 'pass'}")
        else:
            failures += 1
            expected = "pass" if want is None else f"a finding in {want[0]} naming [{want[1]}]"
            print(f"::error::check-harness-needs self-test, case [{name}]: expected {expected}, got "
                  f"{findings or 'none'}")
    if failures:
        print(f"::error::check-harness-needs self-test: {failures} of {len(CASES)} cases failed")
        return 1
    print(f"check-harness-needs self-test passed ({len(CASES)} cases)")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        sys.exit(self_test())
    if sys.argv[1:]:
        sys.exit("usage: scripts/check-harness-needs.py [--self-test]")
    sys.exit(main())
