# publish-gh-pages

> This describes `main`. For the version you pin, open the manual at that tag. Changes not yet released are under `[Unreleased]` in the [CHANGELOG](https://github.com/QuantEcon/actions/blob/main/CHANGELOG.md).

Publishes a built site to the repository's GitHub Pages site, through GitHub's own Pages deploy: [configure-pages](https://github.com/actions/configure-pages), [upload-pages-artifact](https://github.com/actions/upload-pages-artifact) and [deploy-pages](https://github.com/actions/deploy-pages). The site goes to Pages as an artifact of the run, so there is no `gh-pages` branch, and the repository does not grow with every publish.

On a run triggered by a tag it can also attach the site to that tag's GitHub release, as an archive, its SHA-256 checksum and a manifest. Their format is described in [Release assets](#release-assets), and is a contract that other tools can rely on. From any run, it can instead create a tag and a release in another repository and attach the site there, for a repository whose site is built elsewhere: see [Into another repository's release](#into-another-repositorys-release).

In one job, it then reads the deploy back: it fetches a marker file from the site, and fails the job if the site does not serve it. GitHub Pages can report a deploy a success and leave the site as it was ([#379](https://github.com/QuantEcon/actions/issues/379)), and without the check the run would be green. `verify-deploy: 'false'` turns it off. See [Behaviour](#behaviour).

The publish can run in one job, or in up to three, one for each of its parts, chosen by `mode`:

| `mode` | What it does | Permissions the job needs |
|---|---|---|
| `all`, the default | the upload, the deploy, and the release assets with `create-release-assets: 'true'`, in one job | `pages: write` and `id-token: write`, and `contents: write` for release assets |
| `upload` | uploads `build-dir` as the run's `github-pages` artifact | none beyond `contents: read` for `actions/checkout` |
| `deploy` | deploys the `github-pages` artifact that an earlier job's `upload` made | `pages: write` and `id-token: write` |
| `release` | attaches `build-dir` to the tag's release, or with `release-repository` to a new release in that repository | `contents: write`; with `release-repository`, none of its own, since `github-token` writes the other repository |

Building the lectures runs code the repository does not fully control: notebook cells, packages installed at build time, and network fetches. Code that runs earlier in a job can reach anything the job holds. So run `upload` at the end of the build job, which then needs only read access, and `deploy` in a job of its own that runs nothing else, as [`publish.yml`](https://github.com/QuantEcon/actions/blob/main/templates/publish.yml) does: see [A build job and a deploy job](#a-build-job-and-a-deploy-job). The split does not protect the site's content, which the build produces either way. It keeps the Pages permissions, and the OIDC token they come with, away from code that runs at build time.

## When to use it

Use it to publish a public site, after [`build-lectures`](build-lectures.md), as [`publish.yml`](https://github.com/QuantEcon/actions/blob/main/templates/publish.yml) does for each push to `main`.

- **Not for pull requests.** [`preview-netlify`](preview-netlify.md) or [`preview-cloudflare`](preview-cloudflare.md) gives each pull request a preview of its own.
- **Not for a site only members may see.** Every GitHub Pages site is public, unless the organisation is on GitHub Enterprise Cloud. [`deploy-cloudflare`](deploy-cloudflare.md) publishes behind a login instead.

## Requirements

- **Runner.** Any. A `deploy` or `release` job needs no container, and no GPU where the build needs one. With `release-repository`, the runner needs [gh](https://cli.github.com/) on its `PATH`, as GitHub's hosted runners have it. With `mode: all` and `verify-deploy: 'true'`, the default, it needs `curl`, as GitHub's hosted runners and QuantEcon's container images have it, and must reach the site without signing in.
- **Node.** None.
- **Permissions.** As the table above gives them for each `mode`. With `mode: all`, the job needs `pages: write` and `id-token: write` for the deploy, and `contents: read` for `actions/checkout`, or `contents: write` with `create-release-assets: 'true'`, for the release.
- **Secrets.** None. The deploy authenticates with the job's own token and its OIDC token, and the release upload with the `github-token` you pass, which can be the job's own `GITHUB_TOKEN`. With `release-repository`, `github-token` must be able to write that repository's contents, which the job's own token cannot: a GitHub App's installation token for it, say, which needs the App's client ID and private key as secrets.
- **Files in your repository.** None beyond the built site.
- **Repository settings.**
  - Under **Settings**, **Pages**, set **Source** to **GitHub Actions**, not **Deploy from a branch**.
  - Run the job that deploys, with `mode: all` or `deploy`, in the `github-pages` environment, with `environment: github-pages`, as the templates do. The environment's protection rules decide which branches and tags may deploy, and by default only the default branch may.
  - A custom domain is set under **Settings**, **Pages**, **Custom domain**; see [Custom domain](#custom-domain).
- **Setup outside GitHub.** Only for a custom domain: its DNS records, at the domain's provider.

## Inputs

<!-- BEGIN GENERATED: inputs. scripts/generate-docs.py writes this from publish-gh-pages/action.yml: edit that, not this. -->

| Input | Required | Default | Description |
|---|---|---|---|
| `mode` | no | `all` | Which part of the publish this step does. `all`, the default, does all of it in one job: the upload, the deploy, and the release assets when `create-release-assets` is `'true'`. The other three split it across jobs, so that only the job that deploys holds the Pages permissions. `upload` uploads `build-dir` as the run's `github-pages` artifact, and needs no permission beyond `contents: read`. `deploy` deploys the `github-pages` artifact an earlier job's `upload` made, takes no `build-dir` or `cname`, and needs `pages: write` and `id-token: write`. `release` makes the release assets from `build-dir`, whatever `create-release-assets` says, and needs `contents: write`, or with `release-repository` a token for that repository in `github-token` instead. Any other value fails the job, as does `create-release-assets: 'true'` with `upload` or `deploy`. |
| `build-dir` | no | `''` | The directory that holds the built site, such as `_build/html`, which `build-lectures` gives in its `build-path` output. Required in every `mode` but `deploy`, which fails if it is given. The job fails if it does not exist. |
| `cname` | no | `''` | A domain to write into `build-dir` as a `CNAME` file, which also lands in the release archive. It does not set the site's custom domain, and a warning says so: a GitHub Actions Pages deploy ignores `CNAME` files, so set the domain under Settings, Pages. Empty, the default, writes no file. `mode: deploy` fails if it is given. |
| `create-release-assets` | no | `false` | `'true'` also attaches the site to the GitHub release of the tag the run was triggered by, creating the release if there is none: an archive, its SHA-256 checksum and a manifest. It needs `github-token`, and a run triggered by a tag: any other run skips it, with a warning. `'false'`, the default, attaches nothing. It applies to `mode: all`; `mode: release` always makes them. |
| `asset-name` | no | `''` | With `create-release-assets: 'true'` or `mode: release`: the start of each asset's file name. Empty, the default, uses the name of the repository that gets the release followed by `-html`, as in `<repository>-html`: this repository's, or `release-repository`'s when that is given. Only letters, digits, `.`, `_` and `-`: any other character fails the job before anything runs, in every mode, since a name with a backslash, say, would give a checksum file that `sha256sum --check` cannot read. |
| `release-repository` | no | `''` | With `mode: release`: another repository, as `owner/name`, to attach the site to, such as the repository of a lecture series whose site is built elsewhere. The action creates `release-tag` there at the head of its default branch, and a release of that tag with the three assets, and fails if the tag already exists there. The run need not be triggered by a tag. Creating the tag is a push to that repository, so it starts any workflow there that runs on the push of such a tag. It needs `release-tag`, and a `github-token` that can write that repository's contents. Empty, the default, attaches the site to this repository's release of the tag the run was triggered by. Any other `mode` fails if it is given. |
| `release-tag` | no | `''` | With `release-repository`: the tag to create there, such as `publish-2026-11-27`. Letters, digits, `.`, `_` and `-`, starting with a letter or a digit, as `restore-gh-pages` reads a tag, with no `..` and not ending in `.` or `.lock`, which git refuses; any other value fails the job before anything runs. Give both inputs or neither: either one alone fails, as does either with a `mode` other than `release`. |
| `github-token` | no | `''` | With `create-release-assets: 'true'` or `mode: release`: a token that can write the releases of the repository that gets them, such as `secrets.GITHUB_TOKEN` in a job with `contents: write`. On a run triggered by a tag, the job fails if it is empty. With `release-repository`, it must be able to write that repository's contents, which the job's own `GITHUB_TOKEN` cannot, and the job fails before anything runs if it is empty. The Pages deploy does not use it. |
| `verify-deploy` | no | `true` | With `mode: all`: `'true'`, the default, checks that the site serves the build this run deployed, after the deploy and after the release assets, so a deploy that did not land still gets its release. The action writes a directory of marker files, `publish-gh-pages-<run>-<attempt>/`, into the site it uploads, and takes it out of `build-dir` again straight after the upload, so it is not in the release archive. Then it fetches one of them from `page-url` on each try, for about two minutes. The job fails if the last try is answered 404, as when GitHub Pages drops a deploy at a commit it already serves (#379), or if the site cannot be read: it needs `curl` on the runner, and a site the runner can reach without signing in. `'false'` writes and checks nothing. The other modes ignore it. Any value but `'true'` or `'false'` fails the job before anything runs, in every mode. |

<!-- END GENERATED -->

## Outputs

<!-- BEGIN GENERATED: outputs. scripts/generate-docs.py writes this from publish-gh-pages/action.yml: edit that, not this. -->

| Output | Description |
|---|---|
| `page-url` | The URL of the published site, as GitHub Pages reports it, such as `https://<owner>.github.io/<repository>/`, or the custom domain's. Set once the deploy succeeds, by `mode: all` or `deploy`. |
| `mode` | The `mode` the step ran in, set once the inputs have passed the action's checks. Empty when they did not, and then nothing was uploaded, deployed or released. |

<!-- END GENERATED -->

## Examples

### A build job and a deploy job

Publishes each push to `main`, one run at a time. The build job runs the notebooks with read access alone, and ends by uploading the site. The deploy job holds the Pages permissions and runs nothing but the deploy: no checkout, no container.

```yaml
name: Publish
on:
  push:
    branches: [main]

concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    container:
      image: ghcr.io/quantecon/quantecon:latest
    permissions:
      contents: read
      packages: read    # the image pull, as the templates grant it
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0   # each page's "Last changed" date comes from git log
          persist-credentials: false
      - uses: quantecon/actions/setup-environment@v0
      - uses: quantecon/actions/build-lectures@v0
        id: build
      - uses: quantecon/actions/publish-gh-pages@v0
        with:
          mode: upload
          build-dir: ${{ steps.build.outputs.build-path }}

  deploy:
    needs: build
    runs-on: ubuntu-latest
    permissions:
      pages: write      # the Pages deploy
      id-token: write   # the Pages deploy's OIDC token
    environment:
      name: github-pages
      url: ${{ steps.publish.outputs.page-url }}
    steps:
      - uses: quantecon/actions/publish-gh-pages@v0
        id: publish
        with:
          mode: deploy
```

`cancel-in-progress: false` lets a publish that has started finish, while a newer one waits its turn. The deploy job is skipped when the build fails.

### In one job

`mode: all`, the default, uploads and deploys in the same job, as the action did before it had `mode`, and then reads the deploy back from the site, which the split modes do not. That job holds the Pages permissions while it builds:

```yaml
- uses: quantecon/actions/publish-gh-pages@v0
  id: publish
  with:
    build-dir: ${{ steps.build.outputs.build-path }}
```

### With release assets

Publishes on each tag that starts with `publish`, and attaches the site to the tag's release from a third job, the only one with `contents: write`. In the workflow above, trigger on the tags:

```yaml
on:
  push:
    tags: ['publish*']
```

In the build job, upload the site for the release before the Pages upload, so that the release job gets the site as the build left it, hidden files and all:

```yaml
- uses: actions/upload-artifact@v7
  with:
    name: html
    path: ${{ steps.build.outputs.build-path }}
    include-hidden-files: true
    if-no-files-found: error
- uses: quantecon/actions/publish-gh-pages@v0
  with:
    mode: upload
    build-dir: ${{ steps.build.outputs.build-path }}
```

And add the release job:

```yaml
release-assets:
  needs: [build, deploy]
  runs-on: ubuntu-latest
  permissions:
    contents: write   # the release assets
  steps:
    - uses: actions/download-artifact@v8
      with:
        name: html
        path: _build/html
    - uses: quantecon/actions/publish-gh-pages@v0
      with:
        mode: release
        build-dir: _build/html
        github-token: ${{ secrets.GITHUB_TOKEN }}
```

The `github-pages` environment must also allow the tags to deploy: under **Settings**, **Environments**, **github-pages**, **Deployment branches and tags**, add the pattern `publish*`. A site that passes `cname` to the upload passes it to the release too, so that the archive holds the `CNAME` file. In one job, `create-release-assets: 'true'` and `github-token` with `mode: all`, and `contents: write` beside the Pages permissions, do the same.

### Into another repository's release

A repository that builds the site of another, as QuantEcon/lectures builds a lecture series' site, attaches it to a new release in that repository, which then deploys the release itself, as [`deploy-release`](../workflows/deploy-release.md) does. The job needs a token that can write the other repository's contents. Here a GitHub App installed on it makes one, scoped to that repository alone:

```yaml
release:
  needs: build
  runs-on: ubuntu-latest
  permissions:
    contents: read
  steps:
    - uses: actions/create-github-app-token@v3
      id: app
      with:
        client-id: ${{ secrets.APP_CLIENT_ID }}
        private-key: ${{ secrets.APP_PRIVATE_KEY }}
        owner: QuantEcon
        repositories: lecture-dp
        permission-contents: write
    - uses: actions/download-artifact@v8
      with:
        name: html
        path: _build/html
    - uses: quantecon/actions/publish-gh-pages@v0
      with:
        mode: release
        build-dir: _build/html
        release-repository: QuantEcon/lecture-dp
        release-tag: ${{ needs.build.outputs.tag }}
        github-token: ${{ steps.app.outputs.token }}
```

The action creates `release-tag` in `release-repository`, at the head of its default branch, and a release of it with the three assets, named for that repository (`lecture-dp-html-<tag>.tar.gz` and so on), so that [`restore-gh-pages`](restore-gh-pages.md) finds them there as it finds a series' own. The release is published only once its assets are attached, so a workflow there that runs on a published release finds the site. The run need not be triggered by a tag, and the tag must be new there: the action fails if it exists, and never moves a tag or adds to another publish's release. So the caller chooses a tag that is not yet taken, such as `publish-2026-11-27`, then `publish-2026-11-27b` for a second publish that day. If the release cannot be made once the tag is, the action deletes the tag again, so a re-run of the job can take the same tag. The manifest's `commit` and `repository` are the run's, the source the site was built from, not the repository that holds the release.

**Creating the tag is a push to that repository**, and a token other than its own `GITHUB_TOKEN` starts the workflows there that run on such a push. A lecture series' own `publish.yml` runs on the push of a `publish*` tag: left enabled, it would build the repository's frozen source and deploy it over the release's site. Disable every such workflow there before the first release, as [`deploy-release`](../workflows/deploy-release.md#when-to-use-it) says.

### In the templates

[`publish.yml`](https://github.com/QuantEcon/actions/blob/main/templates/publish.yml) publishes each push to `main`, and runs on manual dispatch too, as in [A build job and a deploy job](#a-build-job-and-a-deploy-job): its build job restores the execution cache, builds the site and uploads it, and its deploy job deploys it. The release assets are there as comments: a hand-off step in the build job and a `release-assets` job, with the other changes a workflow needs before it can make them, a tag trigger and the tag pattern allowed in the `github-pages` environment.

## Behaviour

1. **Inputs.** Before anything else, the action checks that `mode` is `all`, `upload`, `deploy` or `release`; that `build-dir` is given in every mode but `deploy`, and that `deploy` is given neither `build-dir` nor `cname`; that `create-release-assets: 'true'` does not come with `upload` or `deploy`, whose jobs should not hold `contents: write`; that `asset-name`, if given, holds only letters, digits, `.`, `_` and `-`; and that `release-repository` and `release-tag` come together, with `mode: release` alone, as an `owner/name` and a tag that git and `restore-gh-pages` accept, with a `github-token`; and that `verify-deploy` is `true` or `false`, in every mode. Any of these fails the job with nothing uploaded, deployed or released, and leaves the `mode` output empty.
2. **Checks**, in every mode but `deploy`. `build-dir` must exist. The action prints how many files it holds and its size.
3. **`cname`**, in every mode but `deploy`. When set, the domain is written to `<build-dir>/CNAME`, with a warning that the deploy ignores it.
4. **The upload**, with `all` or `upload`. upload-pages-artifact packs `build-dir` as an artifact of the run. It leaves out files and directories whose names start with a dot, as it always has. With `upload` the artifact is named `github-pages`, the name a later job's `deploy` looks for. With `all` it is named for the run attempt, as in `github-pages-1`, so that a re-run of the job deploys its own upload: deploy-pages refuses a name that two uploads in the run share.
   - With `all` and `verify-deploy: 'true'`, the read-back's marker goes into `build-dir` just before the upload: a directory, `publish-gh-pages-<run>-<attempt>/`, holding `1.txt` to `12.txt`, each holding the commit and the run. It is taken out of `build-dir` again right after the upload, whether the upload succeeded or not. So it reaches the site, but not the release archive, which is made from `build-dir` later, and the steps after the action find `build-dir` as they gave it, so an artifact they upload from `build-dir` holds no marker either. On the site its twelve files are public, like the rest of the site, at `<page-url>/publish-gh-pages-<run>-<attempt>/1.txt` to `12.txt`, until the next deploy replaces the site. Its name starts with no dot, which the upload would leave out. If `build-dir` already holds a directory of that name, or the job's user cannot write to `build-dir`, the job fails before the upload, with an error that says which: see [Troubleshooting](#troubleshooting). The other modes write no marker: `mode: upload`'s artifact, and its `build-dir`, hold none.
5. **The deploy**, with `all` or `deploy`. configure-pages reads the repository's Pages settings, and deploy-pages publishes the artifact and reports the URL in `page-url`. With `deploy`, that artifact is the `github-pages` artifact an earlier job's `upload` made, in the same run, and a deploy with none fails.
   - deploy-pages looks the artifact up once, in a list of the run's artifacts that can lag the upload by seconds (`actions/deploy-pages#451`). So a deploy that fails before it has created a deployment is tried again after 15 seconds, and then after 60 more. When a later attempt succeeds, a warning says which, and the errors of the attempts before it stay in the log.
   - A deploy that created a deployment, which then failed, is not tried again, so nothing deploys twice.
   - When no attempt succeeds, the job fails here, before the release assets. A deploy that fails before creating a deployment for another reason, such as a missing `id-token: write`, is tried three times too, so it fails about 75 seconds later than it would have.
6. **Release assets**, with `mode: all` and `create-release-assets: 'true'`, after the deploy, or with `mode: release`:
   - On a run not triggered by a tag, a warning says they are skipped, and the job carries on.
   - With `github-token` empty, the job fails.
   - Otherwise the action writes the three files in [Release assets](#release-assets), and uploads them with [action-gh-release](https://github.com/softprops/action-gh-release) to the tag's release. If the tag has no release, it creates one, named after the tag.
   - A tag whose name contains `/` fails here, after the site is live: the tag is part of the archive's file name, and the slash makes it a path that does not exist.
   - With `release-repository`, none of the above applies: the tag is `release-tag`, on any run. The action reads that repository's default branch and its head, creates `release-tag` there at that commit, and fails if the tag exists. Then it creates the tag's release with [gh](https://cli.github.com/), which makes it a draft, attaches the three files, and publishes it. If that fails, gh deletes its draft, and the action deletes the tag it made, so the repository is left as it was and a re-run can take the same tag. It keeps the tag when a release of it is still there, as a draft gh could not remove, or when it cannot list the releases to tell.
7. **The read-back**, with `all` and `verify-deploy: 'true'`, after the release assets, so a deploy that did not land still gets its release:
   - Try *n* fetches `<page-url>/publish-gh-pages-<run>-<attempt>/<n>.txt` with `curl`, following redirects: a path no earlier try asked for, since the GitHub Pages CDN keeps a 404 and would answer a later request for the same path with it. The tries are 10 seconds apart, up to 12 of them, and stop after about two minutes, however long each takes to answer. The first that gets a 200 with the marker's content, exactly, passes, and the log says which try it was. On a deploy that landed, that is usually the first.
   - **A 404 to the last try** means the site does not serve this deploy. On a tag ref, GitHub Pages most likely dropped it, as it can a deploy from a tag at a commit it already serves ([#379](https://github.com/QuantEcon/actions/issues/379)), though another deploy may also have replaced it since. A tag ref is a run's `GITHUB_REF_TYPE` of `tag`, which a tag's push has, and a dispatch on a tag or a `release` event too. On any other ref, where no drop has been seen so far, another deploy may have replaced it. The job fails, with an error that names #379, says where `curl` ended when a redirect took it elsewhere, gives the way to publish the site, and then says whether the release assets were attached: see [Troubleshooting](#troubleshooting).
   - **Any other last answer**, a 200 with other content, as a sign-in page at the end of a redirect would be, another status, or none, means the site could not be read, and so the deploy cannot be confirmed. The job fails, with an error that gives the status or `curl`'s error and the URL `curl` ended at, never the content.
   - The last answer alone decides which, but both errors also count every try's answer, as in `Answers over all tries: 404 (11), no answer (1).`, so the tries before the last show too: eleven 404s and then a timeout give the second error, and the count shows the 404s.
   - Without `curl` on the runner, the job fails here.
   - A failure here leaves the deploy and the release assets as they are. A caller's steps after the action do not run.
8. **Summary**, in `mode: all` once the read-back has passed. A "Deployment Summary" log group gives the page URL after a deploy, or says the site was uploaded for a later deploy, and gives the `CNAME` domain if any, and the release's URL if assets were uploaded, in this repository or in `release-repository`.

The site is live before the release assets are made, with `mode: all` or a release job that `needs:` the deploy job, so a failure in making or uploading them leaves the new site published. With `mode: all` the read-back comes after both.

## Release assets

With `create-release-assets: 'true'` and `mode: all`, or with `mode: release`, a run triggered by the tag `<tag>` attaches three files to that tag's release, where `<asset-name>` is the `asset-name` input or, when that is empty, `<repository>-html`. With `release-repository`, `<tag>` is `release-tag`, the release is that repository's, and `<repository>` is its name:

| File | Contents |
|---|---|
| `<asset-name>-<tag>.tar.gz` | The whole of `build-dir`, including any `CNAME` file, but never the read-back's marker, as a gzip-compressed tar whose paths are relative to `build-dir`, as in `./index.html`. |
| `<asset-name>-checksum.txt` | One line in `sha256sum`'s format: the archive's SHA-256 in hexadecimal, two spaces, and the archive's file name, with no directory. |
| `<asset-name>-manifest.json` | A JSON object that describes the archive, with the fields below. |

| Manifest field | Type | Value |
|---|---|---|
| `name` | string | `<asset-name>` |
| `tag` | string | `<tag>` |
| `commit` | string | The full SHA of the commit the run built, `GITHUB_SHA`. |
| `timestamp` | string | When the assets were made: ISO 8601 date and time to the second, with the UTC offset, as in `2026-09-28T10:04:05+00:00`. |
| `size_mb` | number | The disk space `build-dir` takes, in mebibytes, as `du -sm` reports it: a whole number, rounded up. |
| `file_count` | number | The number of files in `build-dir`. |
| `repository` | string | The repository the run built, `GITHUB_REPOSITORY`, as `<owner>/<repository>`. With `release-repository`, it is not the repository that holds the release. |

`size_mb` and `file_count` are measured before `cname` writes its `CNAME` file, which the archive then includes.

For example:

```json
{
  "name": "lecture-python-html",
  "tag": "publish-2026-09-28",
  "commit": "<the full commit SHA>",
  "timestamp": "2026-09-28T10:04:05+00:00",
  "size_mb": 164,
  "file_count": 1342,
  "repository": "<owner>/<repository>"
}
```

To check an archive, run `sha256sum` in the directory that holds both files:

```bash
sha256sum --check lecture-python-html-checksum.txt
```

[`restore-gh-pages`](restore-gh-pages.md) reads these files to put the site back as a release holds it, without a build.

This is the contract, and this repository's tests check each part of it on every change to the action. A release of this project that changes a file name, the archive's layout, the checksum's format, or a manifest field's name or meaning says so in its CHANGELOG entry. Read the manifest as JSON, and ignore any field you do not know, so that a field added later does no harm. The checksum's and the manifest's names do not carry the tag, so keep each release's files in a directory of their own. Tags must not contain `/`, as [Behaviour](#behaviour) explains.

## Custom domain

1. **Set the domain** under **Settings**, **Pages**, **Custom domain**. A GitHub Actions deploy reads it only from there, and ignores any `CNAME` file in the site, which is why `cname` has no effect on it.
2. **Point the domain's DNS at GitHub Pages**, at the domain's provider: for a subdomain such as `lectures.example.org`, a `CNAME` record pointing at `<owner>.github.io`. GitHub's [custom domain guide](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site) gives the records for an apex domain.
3. **Turn on Enforce HTTPS** in the same settings, once GitHub has issued the certificate, which can take a while after the DNS change.

While a domain is being set up or moved, and its DNS or certificate isn't ready, `mode: all`'s read-back may not be able to read the site, and fails the job: set `verify-deploy: 'false'` until the domain serves the site.

## Moving from a `gh-pages` branch

A repository that publishes by pushing to a branch, with peaceiris/actions-gh-pages or a similar action, moves over in six steps:

1. Under **Settings**, **Pages**, change **Source** from **Deploy from a branch** to **GitHub Actions**.
2. Give the job `pages: write` and `id-token: write`, and run it in the `github-pages` environment. It no longer needs `contents: write`, unless it makes release assets.
3. If the workflow publishes on tags, allow their pattern in that environment, under **Settings**, **Environments**, **github-pages**, **Deployment branches and tags**. By default only the default branch may deploy.
4. Replace the deploy step with this action, passing only `build-dir`. The deploy needs no token.
5. Set the custom domain under **Settings**, **Pages**: a `CNAME` file in the site no longer applies.
6. Once the new deploy is live, delete the `gh-pages` branch, if you like, to shrink the repository.

[Migrating an existing repository](../getting-started.md#migrating-an-existing-repository) moves a whole lecture repository onto these actions, publishing included.

## Troubleshooting

**`mode […] must be all, upload, deploy or release`.** Give one of the four, in lowercase.

**`build-dir is required with mode: …`.** Every mode but `deploy` publishes from `build-dir`: pass `build-lectures`' `build-path` output.

**`mode: deploy deploys the github-pages artifact that an earlier job's mode: upload made, so it takes no build-dir or cname`.** Move `build-dir` and `cname` to the `upload` step in the build job. The deploy job publishes whatever that step uploaded.

**`create-release-assets does nothing with mode: …`.** Release assets need `contents: write`, which neither the build job nor the deploy job should hold. Make them in a job of their own with `mode: release`: see [With release assets](#with-release-assets).

**`asset-name […] must be letters, digits, '.', '_' and '-' only`.** Every asset's file name starts with `asset-name`, and a name with a backslash, say, would give a checksum file that `sha256sum --check` cannot read. Use a name such as `lecture-python-html`.

**`No artifacts named "github-pages" were found`, or similar, from deploy-pages.** With `mode: deploy`, nothing in this run may have uploaded the site. Check that the build job ends with `mode: upload`, and that the deploy job `needs:` it. An artifact from an earlier run, or from another workflow, is not used. If the upload is there, or with `mode: all`, where the name is `github-pages-<attempt>`, the run's list of artifacts had not caught up with the upload by the third attempt, about 75 seconds after the first (`actions/deploy-pages#451`). Re-run it with **Re-run failed jobs**. With the split modes that re-runs the deploy job alone, which finds the upload already there. With `mode: all` the job uploads again, under a name of its own.

**`Multiple artifacts named "github-pages" were unexpectedly found`, from deploy-pages.** With `mode: upload` and `deploy` in two jobs, both jobs ran again in the same run, as **Re-run all jobs** does, and left two uploads of that name. deploy-pages looks at every attempt's artifacts, so no later attempt of this run can deploy, and the action's retries spend about 75 seconds before it fails. Start a new run, with a push or a dispatch. To keep it from happening, re-run a failed deploy with **Re-run failed jobs**, which re-runs only the deploy job. `mode: all` names its artifact for the run attempt, so it does not meet this.

**A warning that `The site deployed, on attempt 2 of 3`, or 3 of 3.** The site is published, and there is nothing to do. The earlier attempts failed before creating a deployment, usually because the run's list of artifacts had not yet caught up with the upload. Their error annotations stay in the log, and need no action.

**`the deploy reported success, but the site does not serve this run's marker: … answered 404`.** GitHub Pages can drop a deploy from a tag at a commit it has already deployed: deploy-pages reports success, and the site stays as it was ([#379](https://github.com/QuantEcon/actions/issues/379), `actions/deploy-pages#383`). Tagging a commit again to rebuild the site is the usual way to meet it. A deploy that another one replaced before the read-back gives a 404 too, so first check what the site serves: if it serves a later build, there is nothing to do. A `pages` concurrency group for the whole workflow, as `templates/publish.yml` has, leaves only deploys from outside it able to do that. The release assets, if asked for, are attached all the same, and the error says so. If the site still serves an earlier build, put a new commit on the default branch (`git commit --allow-empty` makes one with no changes) and tag that. A workflow whose deploy also runs on `workflow_dispatch` can instead be dispatched on the default branch, which deploys; that run skips the release assets, which the tag's run has already made. Re-running the failed run deploys the same tag at the same commit again, which Pages can drop the same way. A tag pushed again at a commit already deployed, with nothing new to publish, fails here too, and needs nothing done. On a run whose ref is not a tag, such as a dispatch of `restore.yml` on a branch, no drop has been seen so far, and the error says so: check what the site serves, since another deploy may have replaced this one, and if it still serves an earlier build, push a new commit to the default branch and publish from that. When a redirect took `curl` elsewhere, the error says where it ended, after `redirected to`: check that the redirect is the site's own, since a custom domain that points at another host gives a 404 there too (see [Custom domain](#custom-domain)). The error ends by counting every try's answer: if most were something other than a 404, the site may also have had trouble answering, as in the entry below.

**The run is green, but the site still shows the earlier build, after a tag at a commit already deployed.** With `verify-deploy: 'false'`, or in the split modes, which do not read the site back, a deploy GitHub Pages dropped leaves the run green. It is the drop in the entry above: publish the site as it says.

**`the site could not be read back, so this deploy cannot be confirmed`.** The last try was not answered 404, so the read-back cannot say the deploy was dropped, as above, but it got no marker either. The error gives the last answer: a 200 whose content is not the marker, as a sign-in page at the end of a redirect would be; another HTTP status; or no answer, with `curl`'s error. Then it counts every try's answer, so tries answered 404 before a last one that got no answer show there. Check the site by hand. A site that needs a sign-in, or a runner that cannot reach it, cannot be read back: set `verify-deploy: 'false'` for it. A GitHub Pages outage gives this too.

**`verify-deploy needs curl on the runner's PATH`.** Install `curl` in the job before the action, or set `verify-deploy: 'false'`.

**`verify-deploy […] must be 'true' or 'false'`.** Give one of the two, in lowercase, quoted. It is checked in every mode, though only `mode: all` reads it.

**`build-dir already holds publish-gh-pages-…`.** The read-back's marker is a directory of that name, which the action writes and takes out again, so one already there came from somewhere else. Remove it from `build-dir`.

**`could not write the read-back's marker, publish-gh-pages-…/, into build-dir`**, after a `mkdir` error with `Permission denied` or `Read-only file system`. With `mode: all` and `verify-deploy: 'true'`, the action writes the read-back's marker into `build-dir` before the upload, and the job's user cannot write there: `build-dir` is on a read-only file system, or belongs to another user and is not writable by the job's. The job fails before the upload, with nothing uploaded, deployed or released, so the site stays as it was. Make `build-dir` writable by the job's user, or pass a writable copy of the site, or set `verify-deploy: 'false'`, with which the action writes nothing into `build-dir` but the `CNAME` file that `cname` asks for.

**`❌ Error: Build directory not found: …`.** `build-dir` is wrong, or the build did not run. Pass `build-lectures`' `build-path` output. In a release job, check the artifact's download `path`.

**`Get Pages site failed`, from configure-pages.** GitHub Pages is not enabled with the GitHub Actions source. Set **Settings**, **Pages**, **Source** to **GitHub Actions**.

**The deploy fails asking for `id-token: write`, or for `pages: write`.** A `permissions:` block drops every scope it does not list: add both, to the job that deploys.

**`Tag "…" is not allowed to deploy to github-pages due to environment protection rules`.** Allow the tag pattern under **Settings**, **Environments**, **github-pages**, **Deployment branches and tags**. A branch other than the default is refused the same way.

**`create-release-assets is enabled but this run was not triggered by a tag …; skipping release assets`, or `mode is release but …`.** Release assets need a tag trigger, such as `tags: ['publish*']` under `on.push`.

**`Cannot open: No such file or directory`, when making the release assets.** The tag's name contains `/`. Use a tag without one, such as `publish-2026-09-28`.

**`create-release-assets is enabled but 'github-token' is empty`.** Pass `github-token: ${{ secrets.GITHUB_TOKEN }}`.

**`release-repository and release-tag apply to mode: release alone`, or `release-repository and release-tag go together`.** Give both, in a job of its own with `mode: release`: see [Into another repository's release](#into-another-repositorys-release).

**`release-repository […] must be owner/name`, or `release-tag […] must be letters, digits, '.', '_' and '-' only`.** Give the repository as `owner/name`, such as `QuantEcon/lecture-dp`, and a tag such as `publish-2026-11-27`.

**`release-repository is …, and github-token is empty`.** Pass a token that can write that repository's contents. The job's own `GITHUB_TOKEN` cannot write another repository.

**`release-tag […] is not a name git allows for a tag`.** Drop the `..`, or the `.` or `.lock` at the end.

**`release-repository needs gh, the GitHub CLI, on the runner's PATH`.** Run the release job on a GitHub-hosted runner, which has gh, or install gh in the container the job runs in.

**`could not create the tag … in …`.** If gh's message above it says `Reference already exists`, a publish has taken that tag: publish again under the next free tag, such as `publish-2026-11-27b`. A 403 or 404 means the token cannot write that repository's contents, or the name is wrong.

**`the release of … could not be made in …. The tag … is deleted again`.** gh's message above it says why, often a transient upload error. The repository is as it was: re-run the job.

**`the release of … could not be made in …, and a release of … is still there`.** gh could not remove its draft, so the tag stays. Delete the draft and the tag in that repository, under **Releases** and **Tags**, then re-run, or publish under the next free tag.

**`… and its releases could not be listed`, or `… and deleting the tag … failed`.** The tag stays there. Delete it with `gh api -X DELETE repos/<owner>/<name>/git/refs/tags/<tag>`, with a token that can write that repository's contents, or publish under the next free tag.

**The release upload fails with `Resource not accessible by integration`, or a 403.** The job lacks `contents: write`.

**A warning that `cname has no effect on the GitHub Pages deployment`.** Set the domain under **Settings**, **Pages**, and drop `cname`, unless you want the `CNAME` file in the release archive.

**The site answers 404.** Check that the Pages source is **GitHub Actions**, and that `build-dir` has an `index.html` at its top. A new site can take a minute or two to appear.

**The custom domain does not resolve.** Check the DNS records, and allow for DNS to propagate, which can take up to a day. The domain must be set under **Settings**, **Pages**.

**`<input> must be a single line`.** Every input but `github-token` is one value, and a line break would end the line that prints it, and the runner reads a next line that starts with `::` as a workflow command. So the action fails in its first step, before it has done anything. A YAML block scalar (`|`), or an expression whose value spans lines, puts one there: write the value on one line. See [Security](../security.md#what-the-actions-themselves-do).
