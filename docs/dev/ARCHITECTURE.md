# Architecture

How QuantEcon Actions is built, and why. Using the actions is the [user manual](../user/README.md); how they are tested is [TESTING.md](TESTING.md); priorities and rollout are [PLAN.md](PLAN.md).

## The parts

| Part | Where | What it is |
|---|---|---|
| Eleven composite actions | `<action>/action.yml` | The steps a lecture repository runs: `setup-environment`, `setup-latex`, `build-lectures`, `build-jupyter-cache`, `restore-jupyter-cache`, `preview-netlify`, `preview-cloudflare`, `preview-workers`, `publish-gh-pages`, `restore-gh-pages` and `deploy-cloudflare`. A workflow calls one as `quantecon/actions/<action>@v0`. An action that installs a CLI keeps its `package.json` and `package-lock.json` beside its `action.yml` |
| Shared scripts | `scripts/` | What more than one action, or an action and its tests, run: change detection, the preview deploy decision and comment, the wrangler config for a Worker, the Access gate probe, release-asset packaging, the cached LaTeX package install. Also the repository's own tooling: the manual's generator, and the container checks |
| Two container images | `containers/` | `quantecon` (full) and `quantecon-build` (lean), the environment most lecture builds run in. See [CONTAINERS.md](CONTAINERS.md) |
| Workflow templates | `templates/` | `cache.yml`, `ci.yml` and `publish.yml`, which each lecture repository copies, `restore.yml`, which puts the site back from a release, and `deploy-release.yml`, which calls the reusable workflow below |
| A reusable workflow | `.github/workflows/deploy-release.yml` | Deploys one of the repository's releases to GitHub Pages, or an earlier one to roll back, for a lecture repository whose site is built elsewhere and arrives as a release, and, in a job of its own, can mirror the release's notebooks into a companion repository. A lecture repository calls it as `quantecon/actions/.github/workflows/deploy-release.yml@v0`, from the template. Its inputs, secrets and outputs are described in its `on.workflow_call`, and the manual's tables generated from them |
| The user manual | `docs/user/` | A chapter per action, with input and output tables generated from each `action.yml`, and the guides. GitHub's copy is the canonical one; `docs.yml` also publishes it as a site, at https://quantecon.github.io/actions/ |
| This repository's workflows | `.github/workflows/` | The action harness, the container builds and tests, and `docs.yml`, the manual's site. See [TESTING.md](TESTING.md) |

## How a lecture build fits together

A weekly cache build on the default branch executes every lecture from scratch and saves the result. Every pull-request and publish build restores it, so Jupyter Book re-executes only the notebooks whose code changed, and then a separate job deploys the site. The user manual's [How the actions compose](../user/composition.md) follows that chain action by action, and [Getting started](../user/getting-started.md) shows the templates' jobs.

## Design decisions

### Composite actions, one job each

Each action is a composite action that does one thing: set up the environment, build, cache, restore, or deliver. Composite steps run inside the caller's job, so a lecture repository keeps its own runner (a container, a GPU machine), its permissions and its job layout, and the templates hold the layout the lecture repositories share. Separate actions keep each one testable on its own, and a failed step names the action that failed. They compose through files and outputs: the `_build` directory, a cache key, `build-path`.

One consequence: `build-jupyter-cache` runs `setup-environment` and `build-lectures` as steps of its own, at `@v0`, because GitHub does not allow an expression in `uses:`. Those two therefore run as the latest release inside it, whatever version a workflow names for `build-jupyter-cache` and however the harness calls it.

### Which actions live here

This repository holds the lecture pipeline: an action that a template calls, or one whose own inputs and outputs are tied to another QuantEcon action's, through the image, a cache key, `build-path` or the `_build` tree. The coupling is tested on the action's own interface, not on a caller's workflow. These actions are released together at `v0`, and a release that changes what one does passes the canary's release gate before `v0` moves.

- **Any other action called with `uses:`** lives in its own public `action-<name>` repository, the type [QEP-3](https://github.com/QuantEcon/qeps/blob/main/qeps/qep-0003-repository-naming-and-types.md) defines, with semver tags and one floating major tag. When in doubt, an action starts standalone. The [README](../../README.md#standalone-actions) lists them.
- **No action here calls a standalone action at a floating tag.** That tag can move with no release here, and the canary would not see it.
- **A reusable workflow** (`workflow_call`) belongs where its job's purpose belongs.
- **An action that moves** between this repository and its own is a QEP-3 succession, since every consumer's `uses:` path changes. It keeps a deprecation window in the old place.

### The environment is an image

LaTeX and the scientific stack take minutes to install, and installing them on every run is also where a build meets a package that moved. So most builds run in a container image that already holds Python, the Anaconda baseline, Jupyter Book with its extensions, TeX Live and Node, and `setup-environment` adds only each repository's extra packages, from its `environment-update` file.

- **One shared image, in two variants,** not one per lecture series. The lectures share their stack, and their LaTeX needs are the same. The full image carries the `anaconda` metapackage; the lean one an explicit list pinned to the same baseline.
- **Container mode is detected, not configured.** `setup-environment` looks for the marker file `/etc/quantecon-container`, so a self-hosted machine image that carries it, such as the RunsOn GPU image ([GPU-AMI-SETUP.md](GPU-AMI-SETUP.md)), works the same way.
- **Standard mode remains** for a repository that builds on a plain runner: `setup-environment` builds and caches a Conda environment, and installs LaTeX.
- **The images change only through reviewed pull requests**, which build and smoke-test them before `:latest` moves. The base is pinned by digest, and there is no scheduled rebuild: see the Dependency policy in [PLAN.md](PLAN.md#dependency-policy).

### Two caches: the image and the build

The image caches the environment; GitHub Actions' cache holds the build. `build-jupyter-cache` saves two caches, from scratch and only when every format built:

- **The execution cache**, `_build/.jupyter_cache` alone, which the templates restore. It is keyed on the environment files' hashes, then a hash of the lectures, with fallbacks that drop the lectures' hash but never the environment's. Jupyter Book checks each cached notebook against its code, so a cache made from other lectures is safe, but nothing checks the packages that executed it, so a pull request that changes the environment misses, and executes every lecture (#270). It is all a restore can usefully bring back: a fresh checkout gives every source file a new modification time, so Sphinx rewrites every page whatever else was restored.
- **The build cache**, the whole `_build` directory, keyed on the environment files' hashes and the run id, and restored by `restore-jupyter-cache`'s default. It is for a build that offers the PDF or the notebooks without building them. Restored, it brings back what the last cache build made, including what the source has deleted since, because a build writes over `_build` without removing anything. So `restore-jupyter-cache` removes the restored `_build/html` (#160), but `_build/jupyter` and `_build/latex` stay, as the source of those downloads, and can hold a removed lecture's notebook until the next cache build.

`restore-jupyter-cache` restores the newest by prefix, and is read-only by default, so a pull request cannot overwrite what `main` saved. The keys and their reasoning are in the [`restore-jupyter-cache` chapter](../user/actions/restore-jupyter-cache.md#why-the-keys-are-what-they-are).

### Credentials stay out of the jobs that run notebooks

Building the lectures runs code the repository does not fully control, and code that runs earlier in a job can reach what the job's later steps hold. So the templates build in one job and deploy from another: the build job has read access and no secrets, and only the deploy job holds the provider's token, or the Pages permissions. Every checkout sets `persist-credentials: false`. The preview actions deploy only on the events they allow, never on `pull_request_target`, and skip forks and Dependabot, whose runs get no secrets. The manual's [Security](../user/security.md) chapter has the details.

### What a run installs is pinned

- Third-party actions are pinned by commit SHA; GitHub's own `actions/*` by major version.
- The deploy CLIs, `netlify-cli` and `wrangler`, are installed with `npm ci` from each action's lockfile, so a Dependabot bump of a lockfile is the only way a new version arrives, and the harness runs it first.
- In the images, Miniconda and Node are checked against a SHA-256, the Ubuntu base is pinned by digest, and the science stack is pinned to the Anaconda baseline.

### Inputs reach scripts through the environment

A step passes its inputs and outputs to a script through `env:`, not by expanding `${{ }}` into the `run:` text, where a value would be read as shell. An input that is one value is refused in the action's first step if it holds a line break, since the runner reads a printed line that starts with `::` as a workflow command, and a value printed in an annotation is escaped. Both are done by `scripts/workflow-command.sh`, which each step sources. A step finds a script relative to `$GITHUB_ACTION_PATH`, never `${{ github.action_path }}`: in a container job the latter is the runner's path, which does not exist inside the container.

### Failures reach a person

An unattended cache build that fails files an issue, or comments on the open one, with `actions/github-script`, and then checks that it did. Every guard on that path tests a status for `!= 'true'`, never `== 'false'`: a run that stops before the builds leaves the status empty, and a guard written for the failure someone had in mind fails open on the one they did not. `build-lectures` prints failed notebooks' tracebacks, and fails a build whose executed notebooks hold an error output, which `-W` misses when the error is raised while a result is displayed.

### The manual is generated where it can drift

Each input's and output's description lives in its `action.yml`, which is what the action itself reports, and a reusable workflow's in its `on.workflow_call`. `scripts/generate-docs.py` copies them into the manual's tables, the manual's action and workflow index and each action's README, and the harness gate fails a pull request whose committed copies differ, whose examples pass an input an action does not declare, or whose action has no chapter. See [CHAPTER-TEMPLATE.md](CHAPTER-TEMPLATE.md).

### The manual's site dogfoods two actions

`docs.yml` builds `docs/user` with mystmd and QuantEcon's manual theme, from `docs/user/myst.yml`, and deploys it to this repository's GitHub Pages on every push to `main`. It runs `./build-lectures` with `engine: mystmd` and `./publish-gh-pages` in `mode: all`, as `main` holds them, in the shape of the book editions' deploy job, so each merge also runs a real mystmd build, a real Pages deploy and its read-back on unreleased code. It has no `paths:` filter for that reason, and a failed run files an issue. It builds and deploys in one job, which holds the Pages permissions while it builds: the manual has no code cells, and the job runs only what `main` holds. On a pull request that changes the manual, its job builds the site without deploying it and fails on any warning mystmd writes, which `--strict` does not. That check is advisory: it is not part of `Action harness: all checks`, since a required check with a `paths:` filter never reports on a pull request outside its paths.

### Releases

A release is a `vX.Y.Z` tag with a CHANGELOG section; `v0` is moved to each release, and lecture repositories that name `@v0` get it on their next run. A release that changes what an action does is staged first, on the canary repository, before `v0` moves: see [CONTRIBUTING.md](../../CONTRIBUTING.md#staged-releases).

## Repository layout

```text
quantecon/actions/
├── <action>/                  # One per action: action.yml, its README signpost, and any lockfile or helper
├── scripts/                   # Shared scripts, and the repository's tooling
├── templates/                 # cache.yml, ci.yml, publish.yml, restore.yml, deploy-release.yml, latex-requirements.txt
├── containers/
│   ├── quantecon/             # Full image: Dockerfile, environment.yml, tests/ (the smoke test)
│   └── quantecon-build/       # Lean image: Dockerfile, environment.yml
├── docs/
│   ├── user/                  # The user manual: the guides, actions/<action>.md, workflows/<workflow>.md, and myst.yml for its site
│   └── dev/                   # This file, testing, containers, the plan, the GPU image
├── tests/                     # Local scratch space; see tests/README.md
└── .github/
    ├── workflows/             # The action harness, the container workflows, the manual's site and the reusable deploy-release
    └── fixtures/              # The harness's fixtures
```
