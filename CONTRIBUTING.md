# Contributing to QuantEcon Actions

## Development Workflow

1. **Create a feature branch** from `main`
   ```bash
   git checkout -b feature/your-feature
   ```

2. **Make changes** and test locally where possible

3. **Submit a PR** with clear description of changes

4. **Review and merge** - PRs require approval before merging

## Release Process

### Version Strategy

**Current phase:** 0.x development (pre-1.0.0)
- Breaking changes are allowed in minor versions (0.x.0)
- Patch releases for bug fixes (0.x.y)
- Version 1.0.0 will be released when all lecture repos are successfully migrated

**After 1.0.0 release:**
- We'll use floating major tags (`v1`, `v2`, etc.)
- Breaking changes require major version bumps

### Version Tags

We use semantic versioning:

| Reference | Purpose |
|-----------|---------|
| `@v0` | Latest `0.x` release — floating tag, force-moved to each new release (recommended) |
| `@v0.x.y` | A specific pinned release (maximum reproducibility) |
| `@main` | Latest development (testing only) |

During `0.x`, `@v0` is the floating reference. Because minor releases (`0.x.0`) may include
breaking changes, `@v0` can move across a breaking change — consumers needing strict stability
should pin an exact `v0.x.y` tag. After the 1.0.0 release, we'll add floating major tags
(`v1`, `v2`) for stable references.

### Creating a Release

1. **Update CHANGELOG.md**
   - Move `[Unreleased]` items to new `[X.Y.Z]` section
   - Add release date
   - For breaking changes in 0.x, mark with ⚠️ **BREAKING**

2. **Create and push the version tag:**
   ```bash
   git tag -a v0.x.y -m "Release v0.x.y - Description"
   git push origin v0.x.y
   ```

3. **Move the floating `v0` tag to this release** so `@v0` consumers pick it up. If the release
   changes action behaviour, hold this step until the release gate passes: see
   [Staged Releases](#staged-releases). The `^{}` peels the annotated tag so `v0` points at the
   release **commit** directly (a lightweight tag), not at the `v0.x.y` tag object:
   ```bash
   git tag -f v0 "v0.x.y^{}"
   git push origin v0 --force
   ```

4. **Create GitHub Release** at https://github.com/QuantEcon/actions/releases/new
   - Copy changelog entry as release notes
   - Attach any relevant artifacts

5. **Drop any `@v0` workarounds the release makes obsolete.** `build-jupyter-cache` calls
   `setup-environment` and `build-lectures` at the pinned `@v0` ref (GitHub forbids expressions
   in `uses:`), so a fix to a sibling action only reaches that chain when `v0` moves in step 3.
   The action harness carries explicit workarounds for that window; grep its files,
   `.github/workflows/test-actions*.yml`, for `@v0` and remove any that this release resolves.
   Currently outstanding: none. Add an entry here whenever you introduce one — a workaround with
   no entry is one a future releaser will not find.

### Staged Releases

A release that changes what an action or a reusable workflow does, not just its docs, is staged: hold step 3 until the
candidate has passed the release gate. Merging to `main` reaches no consumer, but moving `v0`
reaches every `@v0` consumer on its next run. The gate is `gate.yml` in the canary,
`QuantEcon/test-actions-lecture-intro`. It checks the candidate out and runs the actions from that
checkout on a fixture in which nothing else moves between runs: an image pinned by digest, no
network reads at build time, nothing Dependabot updates. It runs `build-jupyter-cache` with all
three builders, restores its caches both ways, and deploys the previews, `preview-netlify` and
`preview-cloudflare` in both its modes, and GitHub Pages. The canary's `gate/README.md` gives the
fixture's rules.

1. Do steps 1, 2 and 4: the `vX.Y.Z` tag and its Release exist, and `v0` has not moved.
2. Dispatch the gate on the canary's `main`, and wait for it. `gh workflow run` prints the new
   run's URL, and the number at its end is the run id that `gh run watch` takes; with
   `--exit-status`, a red run fails the command:
   ```bash
   gh workflow run gate.yml --repo QuantEcon/test-actions-lecture-intro --ref main -f candidate=vX.Y.Z
   gh run watch <run id> --repo QuantEcon/test-actions-lecture-intro --exit-status
   ```
   If no URL is printed, this prints the newest run's id:
   ```bash
   gh run list --repo QuantEcon/test-actions-lecture-intro --workflow gate.yml --limit 1 --json databaseId --jq '.[0].databaseId'
   ```
   A red run from `main` also opens or comments on a `release-gate` issue in the canary, assigned
   to whoever dispatched it. Dispatch it outside Sunday 00:00 to 03:00 UTC, while the canary's
   own schedules run: the gate's deploy and the canary's `publish.yml` share the `pages`
   concurrency group, so one waits on the other, and a third run that joins the group cancels
   whichever is waiting.
3. If the release changes what a build reports, such as a check that can fail a build or a warning
   it raises, dispatch the lecture matrix at the candidate as well. It builds four lecture
   repositories with the actions from the candidate's checkout, and takes about four to five
   hours:
   ```bash
   gh workflow run test-containers-lectures.yml --repo QuantEcon/actions --ref vX.Y.Z
   gh run watch <run id> --repo QuantEcon/actions --exit-status
   ```
   A dispatched run files no issue, and a leg can be red for its lecture repository's own reasons.
   Read each red leg's log, and say in the release PR why it is not the candidate's, or hold the
   release.
4. If the release changes something the gate does not reach (below), stage that by hand on the
   canary too, and say which in the release PR.
5. Move `v0` (step 3 above) only when the gate, the lecture matrix if it ran, and anything staged
   by hand are green, or each red matrix leg is explained. Link their runs in the release PR.
6. Once `v0` has moved, dispatch the canary's `cache.yml` on its `main`, and when it is green, its
   `ci.yml` and `publish.yml`, which restore the cache it builds. They fetch the actions through
   `@v0` as a consumer does, which the gate does not, and the canary watcher reads only their
   scheduled runs, on Sunday. Link the runs in the release PR. A red one may be the release's:
   read it, and roll back as below if it is.
   ```bash
   gh workflow run cache.yml --repo QuantEcon/test-actions-lecture-intro --ref main
   gh workflow run ci.yml --repo QuantEcon/test-actions-lecture-intro --ref main
   gh workflow run publish.yml --repo QuantEcon/test-actions-lecture-intro --ref main
   ```

The gate does not reach:

- a preview action's pull-request half: the `pr-<N>` alias, change detection and the comment.
  Stage it with a PR from a branch of the canary repository itself (the preview actions skip
  fork PRs) with every `quantecon/actions/...@v0` in its `ci.yml` changed to `@vX.Y.Z`;
- `setup-environment` outside a container, `setup-latex`, `deploy-cloudflare` and
  `preview-workers`, since the gate builds in a container, and deploys `preview-cloudflare` in
  both its modes (Workers mode from a v0.25.0 candidate on) but never `preview-workers`; nor how
  a Workers preview answers a page it does not have, since the gate checks only that each
  preview serves the build. Stage them with a throwaway workflow on a canary branch, or for a
  Workers preview a canary PR as above, placeholder and deploy both: with `preview-cloudflare`'s
  Workers mode, a page the site does not have answers with the site's `404.html` and a 404;
  with `preview-workers`, which sets no `not_found_handling`, it answers a plain 404;
- `build-lectures` with `engine: mystmd`. The gate, the canary's `ci.yml`, `cache.yml` and
  `publish.yml`, and the lecture matrix all build with `jb1`, and the canary's sources hold no
  `myst.yml`, so there is no canary build to stage it on. The action harness's
  `build-engine-inputs`, against a stand-in `myst`, and `build-mystmd`, a real `myst build` of a
  small site in the lean image, are its only tests. So too for the preview actions'
  `engine: mystmd`, whose links `build-mystmd` checks against the pages of a mystmd build;
- `publish-gh-pages`' read-back, which runs only in `mode: all`, while the gate and the canary's
  `publish.yml` deploy in the split modes. Stage it with the canary's `restore.yml`, whose
  `publish-gh-pages` step runs in `mode: all`, pinned to `@vX.Y.Z` on its `main`. If the release
  also stages a tag publish, push that tag at the new `main` first: `restore.yml` deploys that
  commit, and a tag push at a commit already deployed can deploy nothing (#379). Then dispatch
  `restore.yml` with an older release's tag, and re-run it once, so that the second attempt reads
  its own marker directory. Check the read-back's log line, a later marker file fetched by hand,
  and files of the restored site that nobody has requested yet;
- `publish-gh-pages`' release upload, in `mode: release` without `release-repository` or in
  `mode: all` with `create-release-assets: 'true'`, since the gate makes no release. Stage it with
  the canary `publish.yml`'s `release-assets` step pinned to `@vX.Y.Z` on its `main`, and both its
  paths. First a tag publish: push a `publish-<date>` tag at that `main` before anything deploys
  its commit (#379); its run creates the release, with three assets: the archive, its checksum and
  its manifest. Then the path the lecture sites take, assets attached to a release a person has
  already published: set that release's notes by hand with `gh release edit`, and re-run only its
  `release-assets` job, the same day, since the `html` artifact is kept for one day. Check that
  the release keeps its id and the notes and stays published, that it has exactly three assets,
  replaced rather than added, and that the downloaded archive passes `sha256sum --check` against
  the checksum file;
- the `deploy-release` reusable workflow, which the gate does not call. Stage it with a caller on
  the canary's `main` pinned to `quantecon/actions/.github/workflows/deploy-release.yml@vX.Y.Z`,
  whose calling job grants `actions: write` beside `contents: read`, `pages: write` and
  `id-token: write`: without it every run fails at startup, a rollback's too. A dispatch on `main`
  tests the rollback, and needs the workflow on the default branch. A release that a person
  publishes, or re-publishes, tests the release event, if its tag's commit has the same pinned
  caller. Re-publish a release whose tag exists already, such as the one a tag push to `publish.yml`
  made: a release published on a new `publish*` tag creates the tag, whose push also starts the
  canary's `publish.yml`, and the release holds no site until that run attaches one. Push that tag
  before anything deploys its commit from `main`: a tag push at a commit already deployed can report
  success and deploy nothing (#379), and its run then makes no release. The release's run deploys
  nothing itself: it dispatches the caller on `main` with the tag and waits, and the dispatched
  run's `verify` reads that deploy's marker back from the site. So a green release run is a deploy
  that landed, at a commit already deployed included, which a re-published release in the canary
  usually is (#366). The canary's caller sets `notebooks-repository`, so each deploy also mirrors
  the release's notebooks into `QuantEcon/test-actions-lecture-intro.notebooks`. Check, and report
  in the release PR:
  1. two release-event publishes on one day at the same commit: each release run green, each
     dispatched run's `verify` passing, and the site serving the second, read by a file nobody
     has requested yet, since the Pages CDN ignores a query string;
  2. a rollback dispatch that deploys in its own run, with its `dispatch` job skipped, and `verify`
     passing;
  3. a release for a tag that does not start with `publish-`, whose run skips every job;
  4. each deploy's `notebooks` job: what it pushed to the companion, or that it found nothing to
     push, since the release's notebooks were there already;
  5. optionally, the caller without `actions: write`, which fails at startup with no job run.

  While the caller is pinned, the canary's drift check is red on it, and a scheduled watch reports
  that, so keep the pinned window short. Once `v0` has moved, move the caller's pin to `@v0`, and
  run it once through `@v0`: a dispatch on `main`, or a re-publish, whose release run dispatches
  the caller on `main`. Then let step 6's `publish.yml` leave the site on a marked build.
  Its actions still run at `v0`, so a release that also changes an action ships the action first;
- `publish-gh-pages`' `release-repository` and `release-tag`, which create a tag and a release in
  another repository, and which the gate does not pass. Stage them with a throwaway workflow on a
  canary branch that deploys nothing: it restores one of the canary's releases with
  `restore-gh-pages`, and passes that site to `publish-gh-pages@vX.Y.Z` with `mode: release`,
  `release-repository: QuantEcon/test-lecture-dp`, a `release-tag` that is new there, and a
  `github-token` that can write that repository's contents, the canary's `QUANTECON_SERVICES_PAT`.
  Before the release, check that the token's account can push there, that the tag does not exist
  yet, and which workflows QuantEcon/test-lecture-dp holds: creating the tag is a push there, which
  starts them. A stand-in workflow there on `release: published`, added for the proof and removed
  after it, shows that the release is published with its three assets already attached. Then read
  the release back with `gh release download`, since `restore-gh-pages` reads only its own
  repository's releases: `sha256sum --check` on its checksum, the manifest's `commit` and
  `repository` the run's own, and the archive equal to the site the workflow restored. Afterwards,
  delete the canary branch, and the release and its tag in QuantEcon/test-lecture-dp;
- a scenario of the release's own, such as a cache restored across several pushes;
- how consumers fetch the actions by tag. The gate runs them from a checkout, and rewrites
  `build-jupyter-cache`'s four nested `@v0` calls to that checkout, so its siblings run at the
  candidate, but not in the action exactly as shipped. Step 6 runs both, once `v0` has moved,
  when only a rollback undoes them.

Known limits:

- The gate tests the actions, not the images: its image moves only by hand, after a promotion to
  `:latest` that the lecture matrix has passed, as the canary's `gate/README.md` describes. Its
  digest is in `.github/container-pins.txt`, so it is never pruned.
- Repositories pinned to an exact tag get a Dependabot bump PR on each repository's own
  Dependabot schedule, not when the tag is pushed; merging it stays a human decision.
- Container images do not stage through the canary. A pull request that changes an image
  builds it as a `:pr-<N>` candidate and smoke-tests it before merge. The merge's own build, and
  any dispatch of `build-containers.yml`, pushes candidates and smoke-tests them again, and
  moves `:latest` only when every smoke test passes (#142). The lecture matrix runs only after
  `:latest` has moved, so a regression that only a lecture build shows reaches consumers before
  it is seen: roll back as below. The workflow has no schedule since #235: a move of the pinned
  `ubuntu:24.04` base arrives as a Dependabot pull request and is tested like any other image
  change.

**Rollback:** point `v0` back at the previous release and force-push it.

```bash
git tag -f v0 "v0.x.w^{}"   # v0.x.w = the previous release
git push origin v0 --force
```

**Rolling back a container image:** every `build-containers.yml` run that promotes writes to
its `promote` job's step summary the digest it promoted, the digest `:latest` held before it, and
the command that restores the latter. Each build is also tagged `main-<YYYYMMDD>-<HHMMSS>-<sha>`,
so an earlier image can be found by date in GHCR as well, among the newest 10 builds and every
build of the last 90 days, which `prune-images.yml` keeps (see
[CONTAINERS.md](docs/dev/CONTAINERS.md#which-versions-are-kept)). With a token that can write the package (`docker login ghcr.io`),
point `:latest` back at the previous digest:

```bash
docker buildx imagetools create --tag ghcr.io/quantecon/<image>:latest \
  ghcr.io/quantecon/<image>@sha256:<previous digest>
```

This moves the tag without rebuilding, so consumers get back the exact image they had. Check it
with `docker buildx imagetools inspect ghcr.io/quantecon/<image>:latest`. The next build that
passes its smoke test moves `:latest` again, from a merge touching `containers/**` or
`build-containers.yml`, or a dispatch from `main`, so revert or fix the change before then.

## CI

**Do not add a `paths:` filter to `.github/workflows/test-actions.yml`.** A path filter suppresses
creation of the workflow *run*, so no check run is published for that commit and a required
`Action harness: all checks` waits forever — GitHub's own guidance is to avoid requiring workflows
that can be skipped. Relevance is decided by the `gate` job instead, which skips the jobs (a
skipped job reports success to a required check). If the harness should ignore a new kind of path,
extend `IGNORED` in that job; it is an ignore list, so anything unrecognised runs the harness
rather than silently passing. The harness's jobs are in `test-actions.yml` and five files it
calls by area, `test-actions-*.yml`, which run only through it and take no trigger of their
own; [TESTING.md](docs/dev/TESTING.md#the-action-harness) lists them, and says where a new job
goes.

The `gate` job also checks the user manual, so a docs-only PR is checked too. Every action has a
chapter in `docs/user/actions/`, and every reusable workflow a lecture repository calls one in
`docs/user/workflows/`. The chapters' tables, the action and workflow tables in
`docs/user/README.md` and every action's README are generated from each `action.yml` and each
workflow's `on.workflow_call` by `scripts/generate-docs.py`, and the gate fails when a committed
copy no longer matches, or when an action or such a workflow has no chapter: run the script and
commit what it writes. It also checks every example in
`docs/user` and `templates/` against the `action.yml` files and each reusable workflow's
`on.workflow_call`, for `permissions:`, and with
actionlint. [docs/dev/CHAPTER-TEMPLATE.md](docs/dev/CHAPTER-TEMPLATE.md)
lists the checks and how to run them locally. The gate also lints `.github/workflows/` with
actionlint, and the actions' `run:` scripts and `scripts/*.sh` with `scripts/lint-shell.py`,
which also fails on any `${{ }}` in a `run:` script, an action's or a workflow's. Fix what they report.
And it fails any workflow file over 460,000 bytes, short of GitHub's 500 KB limit, past which
no run starts and the required check is never reported: split the file, as
[TESTING.md](docs/dev/TESTING.md#the-gate) describes. It fails a harness job that is in neither
its file's `certify` job's `needs:` nor `harness-summary`'s, through
`scripts/check-harness-needs.py`, whose `LEFT_OUT` list holds the jobs that must be skipped: see
[Adding a job](docs/dev/TESTING.md#adding-a-job). A shellcheck
finding that is wrong for one command takes a `# shellcheck disable=SC<code> # <reason>` line
just before that command; any other actionlint ignore goes in `.github/actionlint.yaml`, limited
to its file, with the reason.

`docs.yml` checks a pull request that changes `docs/user/**` or itself as well: it builds the
manual's site with mystmd, and fails on any warning mystmd writes, such as a link to a heading
that the page lacks on the site. The check is advisory, not required, so it cannot hold up a pull
request, but fix what it reports. Its `manual-html` artifact is the built site, which
`python3 -m http.server` serves from the artifact's folder. On each push to `main` the workflow
deploys the site to https://quantecon.github.io/actions/, and a failed deploy files an issue: see
[ARCHITECTURE.md](docs/dev/ARCHITECTURE.md#the-manuals-site-dogfoods-two-actions).

### Breaking Changes

**During 0.x phase (current):**
- Breaking changes are allowed and increment minor version (0.x.0)
- Mark as ⚠️ **BREAKING** in CHANGELOG with migration notes

**After 1.0.0 release:**
- Removing inputs/outputs
- Changing default behavior
- Renaming actions

## Action Development Guidelines

### Inputs

- Use descriptive names with clear defaults
- Write each `description:` for a reader, with the values it accepts: it is copied into the user manual (see [Documentation](#documentation))
- Prefer `'false'` as default for optional features

### Outputs

- Provide useful outputs for downstream steps
- Say in each `description:` when the output is set, and what it holds when it is not

### Error Handling

- Use `::warning::` and `::error::` annotations
- Provide actionable error messages
- Consider `upload-failure-reports` pattern for debugging

## Testing

Test changes in a lecture repository before merging:

1. Reference your branch: `quantecon/actions/action-name@feature/your-branch`
2. Run workflow and verify behavior
3. Check outputs and error handling

## Documentation

Update these docs when adding features:

| Doc | Update When |
|-----|-------------|
| The action's `action.yml` descriptions, then run `python3 scripts/generate-docs.py` | Any input or output change |
| The action's chapter, `docs/user/actions/<action>.md` | A change in what the action does |
| A chapter for it, from `docs/dev/CHAPTER-TEMPLATE.md`, and its place in `ORDER` in `scripts/generate-docs.py` | A new action |
| A chapter for it in `docs/user/workflows/`, and its place in `WORKFLOW_ORDER` in `scripts/generate-docs.py`; or, if only this repository's own workflows call it, an entry in `INTERNAL_WORKFLOWS` and no chapter | A new reusable workflow (`on: workflow_call`) |
| `docs/user/getting-started.md` | A template changes: its triggers, jobs, permissions or secrets, or how to adopt it |
| `docs/user/composition.md` | What one action hands to the next changes, or a new action joins the chain |
| `docs/user/containers.md` | What an image holds, or when and how it is rebuilt |
| `docs/user/versioning.md` | The release process, or how a release reaches the repositories that use it |
| `docs/user/security.md` | What a job or an action can reach: its permissions, its secrets, the events it runs on |
| `docs/dev/PLAN.md` | A backlog item or tracked issue opens, closes or changes scope; a consumer changes the ref it pins |
| `docs/dev/TESTING.md` | A harness job is added or removed, or a test workflow changes what it covers |
| `docs/dev/ARCHITECTURE.md` | A design decision changes: how the actions compose, cache, pin, isolate credentials or alert |

## Questions?

Open an issue or discussion at https://github.com/QuantEcon/actions
