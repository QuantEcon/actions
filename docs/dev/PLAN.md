# Plan

Current priorities for `QuantEcon/actions`, the repositories that use the actions and how far each has moved onto them, and the dependency policy. What has been done is in the [CHANGELOG](../../CHANGELOG.md), the issues and git; the work plan in progress is #319.

## Current state

- **Actions (11) and a reusable workflow:** `setup-environment`, `setup-latex`, `build-lectures`, `build-jupyter-cache`, `restore-jupyter-cache`, `preview-netlify`, `preview-cloudflare`, `preview-workers`, `publish-gh-pages`, `restore-gh-pages`, `deploy-cloudflare`, and the reusable workflow `deploy-release`. Latest release **`v0.26.0`** (2026-12-21). `@v0` points to **`v0.26.0`**.
- **Containers (2):** `quantecon` (full) and `quantecon-build` (lean), on the Anaconda 2026.07 baseline, with the Ubuntu base pinned by digest. See the Dependency policy below, and [CONTAINERS.md](CONTAINERS.md).
- **Testing:** the action harness on every pull request, the container checks, and the canary repository; see [TESTING.md](TESTING.md). A release that changes what an action or a reusable workflow does passes the release gate, `gate.yml` in the canary, before `v0` moves, and anything the gate does not reach is staged there by hand ([CONTRIBUTING.md](../../CONTRIBUTING.md#staged-releases)).

## Consumers in production

| Repo | Actions used | Version |
|---|---|---|
| `lecture-dp` | `deploy-release` (`deploy-release.yml`), which serves the site that `lectures` builds and releases here. Its `ci.yml` and `cache.yml`, which called `restore-jupyter-cache`, `build-lectures` and `build-jupyter-cache`, are disabled since `dp`'s cutover | `@v0` |
| `test-lecture-dp` | `deploy-release` (`deploy-release.yml`): the test double that `lectures` released `dp` into for its publishing rehearsal, before `dp`'s cutover | `@v0` |
| `lecture-python.myst` | `preview-netlify` (ci.yml), `publish-gh-pages` | `@v0` |
| `test-actions-lecture-intro` | Full chain, with three previews: `preview-netlify`, and `preview-cloudflare` in Pages mode and in Workers mode (both `qe-preview-canary`): the canary | `@v0` |
| `test-lecture-theme-sphinx` | `build-lectures` (`ci.yml`, `publish.yml`), `build-jupyter-cache` (`cache.yml`, weekly on Sunday at 03:00 UTC), `preview-netlify`, `publish-gh-pages`: a test corpus for the lecture theme | `@v0` |
| `lectures` | `setup-environment` (on its full-image legs, `dp`, `intro` and `advanced`), `build-lectures` and `preview-cloudflare` (`site-build.yml`; `preview-cloudflare` in `shadow.yml` too), and `publish-gh-pages` (`publish.yml`, in `mode: release` with `release-repository`): builds each published site from the shared lecture sources, on pushes, pull requests and twice a week. It builds six sites so far (`dp`, `intro`, `advanced`, `programming`, `intermediate` and `jax`), and publishes `dp` on dispatch, through a release in `lecture-dp` | `@v0` |
| `lecture-jax` | `preview-netlify`, `publish-gh-pages` | `@v0` |
| `lecture-python-intro` | `publish-gh-pages` | `@v0` |
| `lecture-python-advanced.myst` | `publish-gh-pages` | `@v0` |
| `lecture-python-programming` | `publish-gh-pages` | `@v0` |
| `lecture-python-programming.fr` | `preview-netlify` (ci.yml), `publish-gh-pages` | `@v0` |
| `lecture-julia.myst` | `publish-gh-pages` | `@v0` |
| `continuous_time_mcs` | `publish-gh-pages` | `@v0` |
| `book-networks.myst` | `build-lectures` (`engine: mystmd`), `preview-cloudflare` in Workers mode, and `publish-gh-pages` in `mode: all` on each push to `main` (`deploy.yml`): a book edition | `@v0` |
| `book-econometric-theory.myst` | `build-lectures` (`engine: mystmd`), `preview-cloudflare` in Workers mode, and `publish-gh-pages` in `mode: all` on each push to `main` (`deploy.yml`): a book edition | `@v0` |
| `iuj_feb_2026` | `preview-netlify` (`ci.yml`): a workshop's repository | `@main` |

All eight lecture repositories that use `publish-gh-pages` pass `create-release-assets: 'true'`, so each tagged publish leaves a release that `restore-gh-pages` can put back. The two book editions publish on each push to `main`, with no release. `lectures` releases `dp` into `lecture-dp` in `mode: release`, which always attaches the site.

Every consumer but one names `@v0`. `iuj_feb_2026` calls `preview-netlify` at `@main`, so its pull requests' previews run whatever `main` holds, released or not.

The canary meets a release on each of its paths a day ahead of the consumers' Monday builds: on Sunday its `cache.yml` runs at 00:00 UTC, `ci.yml` at 01:00 and `publish.yml` at 02:00, and the last two fail unless their deploys serve their own build (QuantEcon/test-actions-lecture-intro#94). `canary-watch.yml`, here, reports a scheduled run of any of the three that is red, missing or disabled, and a workflow that has drifted from `templates/` at `v0` (#302). The canary's workflows name `@v0`, the tag a release moves, so a candidate is tested by the release gate instead (P0 below).

Lecture repositories are tracked centrally in [QuantEcon/meta#321](https://github.com/QuantEcon/meta/issues/321), and the preview rollout in [QuantEcon/meta#327](https://github.com/QuantEcon/meta/issues/327).

## Priorities

The numbered items keep the numbers the July 2026 review gave them, which issues cite.

### P0: release gating

The release gate is `gate.yml` in the canary. It tests a checkout of the candidate on a frozen fixture in the canary's `gate/` before `v0` moves (#135, #136, decided on #143), and [TESTING.md](TESTING.md#the-release-gate) describes it. Its two self-tests turn it red, and a red run from `main` assigns a `release-gate` issue in the canary to whoever dispatched it, which reaches their GitHub notifications. The gate does not test how consumers fetch the actions through `@v0`: the canary's Sunday runs do, a day ahead of the consumers' builds, and `canary-watch.yml` reads them (above). No P0 item is open.

### Backlog

| # | Item | Refs |
|---|---|---|
| 11 | **Composite action or reusable workflow.** A short decision rule, in CONTRIBUTING.md or ARCHITECTURE.md, so new CI lands at the right level | #29 |
| 12 | **Environment manifest v1.** The publish-time manifest holds name, tag, commit and size. Define a versioned schema, record the effective environment (the resolved `conda list` and `pip freeze`, the container digest), and send it to `status-lectures` by `repository_dispatch` | #30, meta#321 |

## Dependency policy

The lean image pins every package in its `environment.yml` that the `anaconda` metapackage also pins, at the metapackage's version, currently `anaconda=2026.07`. Drifting a package ahead of that baseline is what broke lecture execution in #28 and plotly export in #222. Packages the metapackage does not contain, transitive dependencies and the pip layer's `>=` floors still float.

- **The stack moves as one coordinated change:** both images together, only when the lecture repositories adopt a new Anaconda baseline, validated by the lecture matrix.
- **Dependabot handles everything else,** minors and patches grouped per ecosystem and majors grouped for review. Every baseline-pinned conda package is under `ignore` in `.github/dependabot.yml`, so it is never proposed past the baseline.
- **An urgent security fix** may move a single package, with the deviation noted in `environment.yml`.
- **No scheduled rebuilds** (#234). Both Dockerfiles pin the `ubuntu:24.04` base by digest, and Dependabot proposes each new 24.04 digest as one pull request for both images, which builds and smoke-tests them before `:latest` moves. A schedule would republish an unchanged image when the base had not moved, and re-resolve the floating packages with no pull request when it had. `validate-containers.yml` checks on every harness run that both images pin the same digest. The lecture matrix runs weekly against `:latest` on its own, so drift in the lecture repositories is still caught. What the pin does not make reproducible is #129.

## Open issues

| Area | Issues | Where it stands |
|---|---|---|
| Testing | #413 | Stage 1, the harness, the canary and the release gate are live. #413 is the weekly lecture matrix's failure alert, open until a weekly run is green |
| Previews | #402, #299, #389 | #402 shipped `preview-cloudflare`'s Workers mode and the preview actions' `engine` input in v0.25.0, and its follow-ups 1–8 in v0.26.0 (#424). What it has left: follow-up 9, which renames a step in the canary's `ci.yml` and rewords that file's header, with the step's two entries in this repository's `.github/canary-drift.yml` renamed together; QuantEcon/lectures' move to Workers mode; the template's live preview switching to Workers once #299 is answered; and `preview-workers`' removal once nothing calls it. #299, the pilot checks, now for `preview-cloudflare`'s Workers mode rather than `preview-workers`, takes most of its answers from the two book editions' trial; its check 1 needs a lecture site's build, from QuantEcon/lectures, and the Dependabot half of its check 4 a repository with Dependabot. #389 proposes previews for pull requests from forks, deployed from a `workflow_run` job that runs no pull-request code |
| Building | #330, #364, #361, #390, #433 | #330 reports Python warnings in cell outputs, as `warning-outputs` beside `error-outputs`. On mystmd, #364 fails `build-lectures` on execution errors, and #361 adds a Jupyter Book 2 engine. #390 proposes reporting what a pull request changed in each lecture's outputs. #433 replaces `build-lectures`' shallow-clone warning on a mystmd-based engine, where nothing in use reads the git history it warns about |
| Images | #349, #353, #425, #150 | #349 (plotly's default font, Open Sans) and #353 (the `lmodern` TeX font) go in one image PR, #349's option A, with #425: the fontconfig cache directory is mode 777 in the full image and 755 in the lean one. #150 proposes zstd layers for `quantecon-build`, and a `tag` input for `test-container.yml`. An image PR merges after the full lecture matrix on its candidate images |
| Publishing | #392, #411, #363 | #392 is an open design question: whether `publish-gh-pages` should read the deploy back in its split modes, and how. #411 is another: a shared job that opens a book's publish pull request in its edition repository, and where it should live. #363 runs `deploy-release`'s actions at the caller's pinned version |
| Upstream | #327 | An UPSTREAM candidate: on a cache hit, myst-nb writes the notebook without the cached outputs. Nothing is filed upstream without the maintainer's review |
| Preview speed | #154 | HTML-only previews are decided (#146), and the PDF check that goes with them is in `templates/ci.yml`. #154 proposes a freshness warning and a `cache-age-days` output for `restore-jupyter-cache` |
| Environment and reproducibility | #401, #30, #129, #18, #2 | #401 is an open question: whether this repository should publish the general `quantecon` environment that contributors install, which QuantEcon/.github keeps by hand. #30 is backlog item 12; #129 is parked as a discussion; #18, container-mode caching, can now be measured in QuantEcon/lectures' `site-build.yml`, which passes `environment-update`; #2 is exploratory |
| New actions and decisions | #185 | #185 proposes a shared Colab check that runs the built notebooks in Colab's image, and waits for #2 |
| Docs | #29, #432 | #29 is backlog item 11; #432 holds #430's review's small follow-ups to `docs.yml`, the workflow that builds and deploys the manual's site |
| Work plan | #319 | The next release and the next wave |

## Rollout status

### Phase 1: `lecture-dp` — complete

`lecture-dp` ran the full chain in production at `@v0`. Its site is now built in `lectures` and served by `deploy-release` (Consumers, above).

### Phase 2: the other lecture repositories

Previews first ([meta#327](https://github.com/QuantEcon/meta/issues/327)), then CPU full chains, GPU last. `publish-gh-pages` is already at 8/8 across the lecture repositories that publish their own sites, all on `@v0`, and `lectures` publishes `dp` with it (Consumers, above); this table is about the full chain.

| # | Repository | Runner | Status |
|---|---|---|---|
| 1 | `lecture-python.myst` (previews) | GPU | Live, on `preview-netlify@v0` |
| 2 | Remaining python repos (previews) | Container | `lecture-jax` and `lecture-python-programming.fr` are done (`@v0`); four repos are still on `nwtgck/actions-netlify` (meta#327, QuantEcon/workspace-lectures#2) |
| 3 | `lecture-python-intro` (full chain) | Container | Planned |
| 4 | `lecture-python-programming` (full chain) | Container | Planned |
| 5 | `lecture-python-advanced.myst` (full chain) | Container | Planned |
| 6 | `lecture-python.myst` (full chain) | RunsOn GPU | Planned |

`lecture-jax` is the suggested full-chain pilot: it is the smallest of the five native pipelines that QuantEcon/meta#348 migrates.

Each repository follows the user manual's [Migrating an existing repository](../user/getting-started.md#migrating-an-existing-repository): cache first, then the pull-request workflow, then publishing. What differs by repository:

- **`lecture-python.myst`** builds on RunsOn GPU runners (`runs-on: "runs-on=${{ github.run_id }}/family=g4dn.2xlarge/image=quantecon_ubuntu2404/volume=80gb/spot=false"`), whose machine image carries the QuantEcon marker file, so `setup-environment` runs in container mode there. Its ML libraries (JAX, PyTorch, numpyro) come from the repository's own environment files, through `environment-update`. Its `collab.yml` runs in Google Colab's container and stays a standalone workflow.
- **`lecture-python-intro`, `lecture-python-programming` and `lecture-python-advanced.myst`** build on CPU in a container, as the templates do, with LaTeX for the PDF and Netlify previews. They need nothing the templates lack, and nothing here blocks any of them. The templates need no step in place of the `rm -r _build/.doctrees` that intro's and advanced's pipelines run before `html` (#98).

The two things `lecture-python.myst`'s full chain needed on RunsOn's self-hosted GPU runners both work there. `actions/cache` saves and restores: `lectures`' GPU builds keep their execution cache with it. And `actions/deploy-pages`' OIDC token flow: `lecture-python.myst`'s own tag publishes deploy through `publish-gh-pages` on those runners.

Settled: the `.notebooks` repositories give way to notebooks on gh-pages with theme-generated Colab URLs ([quantecon-book-theme#359](https://github.com/QuantEcon/quantecon-book-theme/issues/359)), and until that lands, a series whose site is built elsewhere keeps its companion repository in step with each release through `deploy-release`'s `notebooks` job (#356), as the other series do in their own publish workflows; the notebook zip stays an inline workflow step; `collab.yml` and `linkcheck.yml` stay standalone workflows (#194); the shared link checker is `QuantEcon/action-link-checker`, in its own repository, and lychee stays in `lecture-dp` and `lecture-python.myst` until that action checks links within a site, root-relative ones included ([action-link-checker#11](https://github.com/QuantEcon/action-link-checker/issues/11)); a shared Colab check waits for #2 (#185); and the HTML recovery tool (#27) is built here as a restore action, with no off-GitHub copy of the release archives, since the sources are the backup.
