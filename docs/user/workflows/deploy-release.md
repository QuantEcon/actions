# deploy-release

> This describes `main`. For the version you pin, open the manual at that tag. Changes not yet released are under `[Unreleased]` in the [CHANGELOG](https://github.com/QuantEcon/actions/blob/main/CHANGELOG.md).

A reusable workflow that deploys one of the repository's releases to GitHub Pages: the site [`publish-gh-pages`](../actions/publish-gh-pages.md) attached to it as an archive, a checksum and a manifest. A repository calls it from a short workflow of its own, [`deploy-release.yml`](https://github.com/QuantEcon/actions/blob/main/templates/deploy-release.yml), which runs it in two cases:

- **A release is published** for a tag that starts with `publish-`: that release is deployed, through a run of its own. The release's run dispatches the caller's workflow on the default branch with the release's tag, waits for that run, and ends as it ended; see [A release deploys through a dispatch](#a-release-deploys-through-a-dispatch). A release for any other tag deploys nothing.
- **A dispatch names a tag:** that tag's release is deployed. Deploying an earlier release this way is the rollback, and every past publish is a point to roll back to.

Its jobs:

- **`dispatch`**, in a release's run only, makes that dispatch and waits. It holds `actions: write`, and nothing else.
- **`upload`** restores the release's site with [`restore-gh-pages`](../actions/restore-gh-pages.md), which checks the archive's SHA-256 before extracting it, writes a directory of marker files new to the run into it, and uploads it with `publish-gh-pages`' `mode: upload`. It has read access alone.
- **`deploy`** deploys that upload with `publish-gh-pages`' `mode: deploy`, in the `github-pages` environment, and does nothing else. If the deploy fails, **Re-run failed jobs** re-runs this job and `verify` after it, and finds the one upload, which is kept for a day; after that, dispatch the tag again.
- **`verify`** fetches one of the marker files from the deployed site on each try, and fails if the site does not serve them. It holds no permission.
- **`notebooks`**, only with `notebooks-repository`, in the run that deploys, after `verify`: restores the release again and makes the companion repository hold every `*.ipynb` under the site's `_notebooks/`, a README it writes and nothing else, pushing with the `notebooks-token` secret, which no other job receives. See [The notebooks](#the-notebooks).

None runs repository or notebook code.

## When to use it

Use it when the site is built somewhere else and reaches the repository as a release: once QuantEcon's lecture monorepo, QuantEcon/lectures, builds a lecture series, it creates the series repository's release with the built site, and this workflow serves it.

- **Not for a repository that builds its own site.** That one publishes with [`publish.yml`](https://github.com/QuantEcon/actions/blob/main/templates/publish.yml) and puts an earlier release back with [`restore.yml`](https://github.com/QuantEcon/actions/blob/main/templates/restore.yml), as [`restore-gh-pages`](../actions/restore-gh-pages.md) describes.
- **Not beside another deploy on the same tags.** A release creates its tag, so a `publish.yml` that runs on the push of a `publish*` tag would build the frozen source and could deploy over this workflow's deploy (at a commit the release has already deployed, Pages can drop it instead, [#379](https://github.com/QuantEcon/actions/issues/379)). Disable it first: removing the file protects only tags on later commits, since a tag made at an older commit still carries it.
- **A companion notebooks repository.** A series whose "Open in Colab" links open notebooks in a repository of their own, such as `QuantEcon/lecture-python-intro.notebooks`, names it in `notebooks-repository` and passes a token for it as `notebooks-token`, and each release then mirrors its notebooks there. A series with none passes neither.

## Requirements

- **Runner.** GitHub's hosted `ubuntu-latest`, which every job names. `restore-gh-pages` needs the GitHub CLI `gh`, which the QuantEcon images do not have.
- **Node.** None.
- **Permissions.** The calling job grants what the workflow's jobs may have, and a called workflow gets no more than that: `contents: read` to read the release, `actions: write` for the dispatch a release makes, and `pages: write` and `id-token: write` for the deploy. The template's job sets all four. A calling job that grants less fails every run at startup, with no job run, a rollback's too, since GitHub checks each called job's permissions before the run, even a job that would be skipped. [Security](../security.md#each-job-holds-only-what-it-needs) says what `actions: write` allows.
- **Secrets.** None, unless `notebooks-repository` is set: then `notebooks-token`, a token that can push to that repository, such as a fine-grained token with **Contents** read and write on it alone. The caller passes it by name, under `secrets:`, never with `secrets: inherit`. The release is read with each job's own token.
- **Files in your repository.** The caller, `.github/workflows/deploy-release.yml`, and releases that hold the site, as `publish-gh-pages`' `mode: release` makes them. The caller must be on the default branch, under the same name, with a `workflow_dispatch` input named `tag`, since a release dispatches it there, and at the commit each release's tag points at, since a release event starts the workflow from the tagged commit. With `notebooks-repository`, the site's notebooks are under `_notebooks/` in it, as `build-lectures`' `html-copy-notebooks` puts them.
- **A companion repository,** with `notebooks-repository`: one that exists and is public, as Colab needs. It may be empty, as a new one is: the first release fills its default branch. The job clones it without a token.
- **Repository settings.** Under **Settings**, **Pages**, **Source** is **GitHub Actions**. Every deploy runs on the default branch, which the `github-pages` environment admits by default, so it needs no tag pattern.
- **Who makes the release.** A release that a workflow creates with `GITHUB_TOKEN` starts no workflow, so the release must come from a person, a GitHub App or another token.
- **Setup outside GitHub.** None.

## Inputs

<!-- BEGIN GENERATED: inputs. scripts/generate-docs.py writes this from .github/workflows/deploy-release.yml: edit that, not this. -->

| Input | Required | Default | Description |
|---|---|---|---|
| `tag` | no | `''` | The tag of the release to deploy, such as `publish-2026-11-27`, which a dispatch must give. A run started by a release event ignores it: it dispatches the caller's workflow on the default branch with the release's own tag as that workflow's `tag` input, and the dispatched run passes it here. A release whose tag does not start with `publish-` deploys nothing. Only letters, digits, `.`, `_` and `-`, starting with a letter or a digit: any other tag, this input's or the release's, fails the job before anything is downloaded or dispatched. |
| `asset-name` | no | `''` | The start of the release's asset names, as `restore-gh-pages` takes it. Empty, the default, takes the release's one archive for the tag. |
| `notebooks-repository` | no | `''` | A companion repository that serves the site's notebooks to Colab, as `owner/name`, such as `QuantEcon/lecture-python-intro.notebooks`. It must exist and be public, and may be empty. After the deploy, the `notebooks` job makes its default branch hold every `*.ipynb` under the release's `_notebooks/`, at the same path from its root, and a README the job writes, and nothing else: a notebook the release no longer has, and any other file, is deleted. It needs the `notebooks-token` secret. Empty, the default, pushes no notebooks, and the job is skipped. Any value that is not `owner/name` fails the job. |

<!-- END GENERATED -->

## Secrets

<!-- BEGIN GENERATED: secrets. scripts/generate-docs.py writes this from .github/workflows/deploy-release.yml: edit that, not this. -->

| Secret | Required | Description |
|---|---|---|
| `notebooks-token` | no | A token that can push to `notebooks-repository`: an organisation token that can push there works, and a fine-grained token with Contents read and write on that repository alone is the narrower choice. Only the `notebooks` job receives it. Required with `notebooks-repository`, and not used without it. |

<!-- END GENERATED -->

## Outputs

<!-- BEGIN GENERATED: outputs. scripts/generate-docs.py writes this from .github/workflows/deploy-release.yml: edit that, not this. -->

| Output | Description |
|---|---|
| `page-url` | The URL of the deployed site, as GitHub Pages reports it. Empty in a run started by a release event, which deploys through the run it dispatches: that run's is the URL. |
| `commit` | The full SHA of the commit the deployed site was built from, as the release's manifest records it. Empty when the manifest gives none, and in a run started by a release event, which deploys through the run it dispatches. |

<!-- END GENERATED -->

## Examples

### Minimal

```yaml
name: Deploy Release

on:
  release:
    types: [published]
  workflow_dispatch:
    inputs:
      tag:
        description: 'The tag of the release to deploy'
        required: true
        type: string

jobs:
  deploy:
    permissions:
      contents: read
      actions: write
      pages: write
      id-token: write
    uses: quantecon/actions/.github/workflows/deploy-release.yml@v0
    with:
      tag: ${{ inputs.tag }}
```

On a release event `inputs.tag` is empty: the workflow dispatches this file with the release's tag, and the dispatched run passes it on as `inputs.tag`.

### With a companion notebooks repository

```yaml
name: Deploy Release

on:
  release:
    types: [published]
  workflow_dispatch:
    inputs:
      tag:
        description: 'The tag of the release to deploy'
        required: true
        type: string

jobs:
  deploy:
    permissions:
      contents: read
      actions: write
      pages: write
      id-token: write
    uses: quantecon/actions/.github/workflows/deploy-release.yml@v0
    with:
      tag: ${{ inputs.tag }}
      notebooks-repository: QuantEcon/lecture-python-intro.notebooks
    secrets:
      notebooks-token: ${{ secrets.QUANTECON_SERVICES_PAT }}
```

The calling job's `contents: read` covers the `notebooks` job, which reads the release and needs nothing more: it pushes with the secret. An organisation token that can push to the companion repository, as here, works; a fine-grained token with **Contents** read and write on that repository alone is the narrower choice.

### In the templates

[`deploy-release.yml`](https://github.com/QuantEcon/actions/blob/main/templates/deploy-release.yml) is the caller to copy, with its prerequisites in its header.

## Behaviour

### A release deploys through a dispatch

`actions/deploy-pages` names each Pages deployment after the run's commit, `GITHUB_SHA`, and has no input to change that. On a `release` event at a commit already deployed, which is every release after the first in a series whose site is built elsewhere, its deploy can report success and change nothing ([#366](https://github.com/QuantEcon/actions/issues/366), `actions/deploy-pages#383`). A deploy started by a dispatch at such a commit lands. So a release's run does not deploy:

1. **The tag.** It checks the release's tag, as `upload` does.
2. **The caller's file.** It finds the workflow file that called it, from the runs API's record of the run, or from `GITHUB_WORKFLOW_REF` if that gives none.
3. **The dispatch.** It dispatches that file on the default branch, with the release's tag as its `tag` input. GitHub's API answers with the new run's id.
4. **The wait.** It waits for that run, for up to 55 minutes, and ends as it ended: green only if the deploy and its check passed, and, with `notebooks-repository`, the `notebooks` job too. So a red release run can come from the notebooks, after the site deployed and was read back: the dispatched run's jobs say which. The dispatched run's link is in the log and in the run's summary.

The release's run is in no concurrency group. The dispatched run's deploy waits its turn in `pages`, and the release's run waits for it outside the group.

The release's run deploys nothing itself, so its `page-url` and `commit` outputs are empty; the dispatched run's are the deploy's.

### The deploy is read back

`upload` writes a directory into the site, `deploy-release-<run>-<attempt>/` at its root, holding `1.txt` to `12.txt`, each holding the tag and the run, as [`publish-gh-pages`' read-back](../actions/publish-gh-pages.md#behaviour) does. `verify` then makes up to 12 tries, 10 seconds apart: try *n* fetches `<page-url>/deploy-release-<run>-<attempt>/<n>.txt` with `curl`, following redirects, and the first that gets a 200 with the marker's content, exactly, passes. Each try asks for a path no earlier try asked for, and the directory's name is new to each run and attempt, since the Pages CDN keeps a 404, and ignores a query string, so a try made before the deploy is served would otherwise answer the later ones with it.

A site that never serves it fails the run, a deploy GitHub reports as a success but that changed nothing included, with one of two errors. A 404 to the last try means the site does not serve this deploy. Any other last answer, a 200 with other content, as a sign-in page would be, another status, or none, means the site could not be read, and the error gives the status or `curl`'s error and the URL `curl` ended at, never the content. Both errors name the last try's URL, and where a redirect took `curl` when it went elsewhere, and count every try's answer, as in `Answers over all tries: 503 (11), 404 (1).`. The files stay on the site until the next deploy replaces the site.

### The actions it runs are the latest release

Inside a called workflow, `./` paths name the caller's checkout, so this workflow names its actions as `quantecon/actions/<action>@v0`. Whatever ref a caller names for the workflow, `@v0` or `@v0.N.0`, the workflow's own jobs are that version's, and the actions they run are the latest release. A change that needs both a new action and a new workflow ships the action first, and the workflow after `v0` has moved.

### The notebooks

With `notebooks-repository`, the `notebooks` job runs in the run that deploys, once `verify` has found the site serving this deploy, so the companion repository's notebooks never run ahead of a site that did not land. On a release event that is the dispatched run: the release's own run only dispatches, and skips the job. It restores the release again with `restore-gh-pages`, with its checksum check, and then:

1. **Mirrors the notebooks.** In a shallow clone of the companion repository's default branch, everything but `.git` goes. Then every `*.ipynb` under the site's `_notebooks/` comes in, at the same path from the repository's root, which is where the theme's "Open in Colab" links look. Nothing else from the site reaches the repository. So a notebook the release no longer has is deleted there, and so is any other file: the first mirror of a repository that holds an `environment.yml` or a Binder README beside its notebooks deletes them.
2. **Writes a README:** the repository's name, the site's address (the `deploy` job's `page-url`), the release's tag and repository, the commit the site was built from (the manifest's, which names no repository, since a site built elsewhere was built in another one), and a line saying that each release replaces all of it, so an edit made there is lost at the next.
3. **Commits only if something changed,** as `github-actions[bot]`, with the message `Notebooks of <tag>, built from commit <commit>`, and logs how many notebooks were added, changed and deleted, and any other file it added or deleted.
4. **Pushes** to the default branch with `notebooks-token`, without `--force`.

The README names the tag, so every new release makes a commit, even when its notebooks are unchanged: the repository's history records each release. Only a re-run for the same tag finds nothing to push.

- **A rollback** dispatches an earlier tag, and its notebooks go back with the site.
- **A release with no notebook** under `_notebooks/` fails the job before anything is pushed, since a mirror of it would empty the repository. By then the site has deployed and been read back, while the companion repository keeps the last notebooks pushed.
- **The token** reaches git on the push alone, through that command's environment, so it is in no file, on no command line and in no other step.

### Concurrency

The deploy job joins the `pages` concurrency group, without cancelling, the group `publish.yml` and `restore.yml` use, so no two deploys overlap. A caller should not use that group itself, at its top level or on the calling job: GitHub's documentation says that a called workflow and its caller sharing a group with `cancel-in-progress: true` cancels the run already going, and does not say what the same group does without it. Nor should a caller set a concurrency group of its own, at its top level or on the calling job. A release's run and the run it dispatches are two runs of the same caller, so they would share the group. Without cancelling, the dispatched run would wait for the release's run, which waits for it, until the 55 minutes run out. With cancelling, the dispatched run would cancel the release's run. The template sets none.

The `notebooks` job joins `deploy-release-notebooks-<notebooks-repository>`, without cancelling, so two releases' pushes to one repository never overlap, and a caller should not use that group either. One run waits while another pushes; a third run that joins then cancels the waiting one, so the latest run wins, a rollback's included, which is right for a mirror, and the cancelled run shows as cancelled. The group keeps this workflow's own pushes apart, but a push from outside it can still land first: then this job's push fails, with its own error, rather than overwrite it.

## Troubleshooting

- **A release was published and nothing deployed.** Check that its tag starts with `publish-`, that whoever created it was not a workflow's `GITHUB_TOKEN`, and that `deploy-release.yml` exists at the commit the tag points at: a release event runs the caller from the tagged commit. If the release's run did start, its summary links the run it dispatched, which is the deploy.
- **Every run fails at startup, with no job run, a rollback's too.** The calling job does not grant a permission the workflow's jobs ask for: add `actions: write` beside `contents: read`, `pages: write` and `id-token: write`, as the template has them.
- **`… has no workflow_dispatch trigger`, or `… takes no 'tag' input`.** A release dispatches the caller on the default branch, and the copy there lacks the trigger or the input: add `workflow_dispatch` with an input named `tag`, as in the template.
- **`… is not a workflow GitHub knows in this repository`.** The caller is not on the default branch under the name the release's run has: put it there.
- **`the deploy run was cancelled`.** A deploy that waits in the `pages` concurrency group is cancelled when a newer one joins, so a later deploy took its place. Check which release the site now serves, and dispatch the tag if it should be this one. With `notebooks-repository`, a notebooks push that waits in its own group is cancelled the same way, after the site deployed: the dispatched run's jobs say which was cancelled.
- **`the deploy reported success, but the site does not serve this run's marker: … answered 404`.** GitHub reported the deploy as a success, but the last try was answered 404. Either the deploy changed nothing, as [#366](https://github.com/QuantEcon/actions/issues/366) describes, or a later deploy, another release's say, has replaced the site since. Check which release the site serves first: dispatching this tag again would put it back over a newer one. When the error says `redirected to`, check that the redirect is the site's own. Its count of every try's answer shows whether the tries before the last were 404s too.
- **`the site could not be read back, so this deploy cannot be confirmed`.** The last try was not answered 404, so `verify` cannot say the deploy changed nothing, but it got no marker either. The error gives the last answer, a 200 whose content is not the marker, another HTTP status, or no answer with `curl`'s error, and counts every try's answer. A GitHub Pages outage gives this, and so does a site that answers with a sign-in page. Check the site by hand: the deploy may have landed.
- **The deploy job is rejected by environment protection.** The `github-pages` environment does not admit the default branch: under **Settings**, **Environments**, `github-pages`, **Deployment branches and tags**, add it.
- **The `notebooks` job fails with "holds no notebook under `_notebooks/`".** The release's site has no notebooks: build them, and copy them in with `build-lectures`' `html-copy-notebooks`, before the release is made. The site itself is deployed.
- **The `notebooks` job fails with "no notebooks-token secret".** The calling job sets `notebooks-repository` and passes no `notebooks-token` under `secrets:`, or passes a secret the repository doesn't have, which reads as empty.
- **The clone fails with "could not clone … without a token".** The companion repository does not exist, or is private: create it, empty and public, or make it public.
- **`the push to … was refused`.** A 403 means `notebooks-token` cannot write to the companion repository; branch protection, or a rule requiring signed commits, on its default branch refuses it too. A rejected non-fast-forward means a push from outside this workflow landed first: re-running the job mirrors the release over it.
- **`restore-gh-pages` finds no archive, or two.** See its [troubleshooting](../actions/restore-gh-pages.md#troubleshooting); `asset-name` picks one of two archives.
