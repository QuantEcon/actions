# preview-cloudflare

> This describes `main`. For the version you pin, open the manual at that tag. Changes not yet released are under `[Unreleased]` in the [CHANGELOG](https://github.com/QuantEcon/actions/blob/main/CHANGELOG.md).

Deploys a pull request's built site to a Cloudflare Pages project as a preview, on the branch `pr-<number>`, so the preview's URL, `https://pr-<number>.<project-name>.pages.dev` for a project served at its own name, stays the same for every push to the pull request. Each deployment also gets a URL of its own, which goes on showing that one push. The action then posts one comment on the pull request, and updates it on each later push, with:

- the preview URL and the commit it shows;
- under "Changed Lectures", a link to the page of each lecture that differs between the pull request and its base branch;
- under "Build Info", a link to the workflow run, and the URL of this push's own deployment.

With `placeholder: 'true'`, in a job of its own, it deploys nothing and posts that comment within seconds of a push instead, before the build has finished, and the deploy's comment later replaces it: see [Before the build](#before-the-build).

It deploys on `pull_request` events, and skips pull requests from forks and from Dependabot, whose runs get no secrets. With `dispatch-alias` set, it also deploys a `workflow_dispatch` or `schedule` run's build, on that branch and with no comment: see [Outside a pull request](#outside-a-pull-request). On any other event it deploys nothing, and says why in a notice. Its `deployed` output tells the workflow which happened. The project's production site is never touched.

## When to use it

Use it in a job of its own that deploys a pull request's build, in place of the Netlify step in [`ci.yml`](https://github.com/QuantEcon/actions/blob/main/templates/ci.yml)'s `deploy` job, which carries this step as a comment. The build job runs [`build-lectures`](build-lectures.md) and uploads the site as an artifact, and the deploy job downloads it and runs this action, so that only the deploy job, which runs no notebook code, holds the Cloudflare token: see [A build job and a deploy job](#a-build-job-and-a-deploy-job). The action also works as a step after `build-lectures` in the same job, as it always has.

- **Or on Netlify.** [`preview-netlify`](preview-netlify.md) does the same on Netlify, and is the one `ci.yml` uses. [Netlify or Cloudflare?](preview-netlify.md#netlify-or-cloudflare) compares the two.
- **Not to publish the site.** [`publish-gh-pages`](publish-gh-pages.md) publishes to GitHub Pages, and [`deploy-cloudflare`](deploy-cloudflare.md) publishes a site that only members may see.
- **To check the preview outside a pull request**, from a scheduled or dispatched run, set `dispatch-alias`: see [Outside a pull request](#outside-a-pull-request).

## Requirements

- **Runner.** Any, with `bash`, `git` and `npm`, as GitHub-hosted runners and the QuantEcon images have. The job must be able to reach `registry.npmjs.org`: `wrangler` is installed each run from the lockfile beside the action.
- **Node.** 22.12 or later, which the pinned `wrangler` needs. The QuantEcon images carry Node 24. On a standard runner, set it up before this action with `actions/setup-node`, as in [preview-netlify's example](preview-netlify.md#on-a-standard-runner).
- **Permissions.** `pull-requests: write`, for the comment. The job also needs `contents: read` for `actions/checkout`. A run outside a pull request posts no comment, so it needs only `contents: read`. A placeholder's job needs the same two, and no checkout: `pull-requests: write` for the comment and the pull request's changed files, and `contents: read` to look for `_toc.yml`, or to read `toc-file`.
- **Secrets.** `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, from [Setting up Cloudflare Pages](#setting-up-cloudflare-pages). A placeholder needs neither, only `project-name`.
- **Files in your repository.** None beyond the built site. The comment's lecture links compare the pull request's head with the commit where it branched off its base branch. A checkout with `fetch-depth: 0` has that commit, and nothing is fetched. From a shallow checkout, such as `actions/checkout`'s default of one commit, the action fetches history until it finds it, up to 1,024 commits behind the pull request's base and head: see [preview-netlify's Behaviour](preview-netlify.md#behaviour). That fetch uses whatever credentials `actions/checkout` left in the checkout, and with `persist-credentials: false`, as `ci.yml` sets, it has none. A public repository needs none. A private repository checks out with `fetch-depth: 0`, so that nothing is fetched.
- **Setup outside GitHub.** A Cloudflare Pages project, once: see [Setting up Cloudflare Pages](#setting-up-cloudflare-pages).

## Setting up Cloudflare Pages

1. **A Cloudflare account.** A free one is enough to start.
2. **Create a project that Cloudflare does not build.** In the dashboard, under **Workers & Pages**, create a Pages project with **Upload assets**, which is direct upload, and upload any file as a placeholder. Such a project has no link to the repository, so Cloudflare neither builds your pull requests nor comments on them: this action deploys and comments instead.
   - Its name is the `project-name` input.
   - **Its address.** Cloudflare keeps a project's `pages.dev` address apart from its name, and the two can differ: a project can be served somewhere other than `https://<project-name>.pages.dev`. A deploy builds the preview URL, and every lecture link in the comment, on the address the deployment is served at, so they are right either way, and the deploy's log has a notice when that address is not `<project-name>.pages.dev`. A [placeholder](#before-the-build) comment, posted before anything is deployed, links to `<project-name>.pages.dev` until the deploy's comment replaces it. If you use one, check after creating the project that it is served at exactly `https://<project-name>.pages.dev`, or the placeholder's links point elsewhere until then.
3. **Find the account ID.** It is in the dashboard's URL, `https://dash.cloudflare.com/<account-id>/…`, and on the **Workers & Pages** overview.
4. **Create an API token** under **My Profile**, **API Tokens**, as a custom token with a single permission, **Account**, **Cloudflare Pages**, **Edit**, for the account that owns the project. Copy it when it is shown: Cloudflare shows it only once.
5. **Add both as repository secrets**, under the repository's **Settings**, **Secrets and variables**, **Actions**:

   | Secret | Value |
   |---|---|
   | `CLOUDFLARE_API_TOKEN` | the token from step 4 |
   | `CLOUDFLARE_ACCOUNT_ID` | the account ID from step 3 |

The previews then appear at these URLs, for a project served at `<project-name>.pages.dev`. For one served at another `pages.dev` address, that address takes the place of `<project-name>.pages.dev`:

| Deployment | URL |
|---|---|
| Pull request 5, newest push | `https://pr-5.<project-name>.pages.dev` |
| One push | `https://<hash>.<project-name>.pages.dev` |
| The newest scheduled or dispatched run with `dispatch-alias: dispatch-canary` | `https://dispatch-canary.<project-name>.pages.dev` |
| The project's production site, which the action leaves alone | `https://<project-name>.pages.dev` |

## Inputs

<!-- BEGIN GENERATED: inputs. scripts/generate-docs.py writes this from preview-cloudflare/action.yml: edit that, not this. -->

| Input | Required | Default | Description |
|---|---|---|---|
| `cloudflare-api-token` | no | `''` | A Cloudflare API token that can edit Cloudflare Pages in the account, from a repository secret such as `secrets.CLOUDFLARE_API_TOKEN`. Required for a deploy: a run that would deploy without it fails before anything is installed. Leave it out with `placeholder: 'true'`. |
| `cloudflare-account-id` | no | `''` | The ID of the Cloudflare account that owns the Pages project, from a repository secret such as `secrets.CLOUDFLARE_ACCOUNT_ID`. Required for a deploy, as `cloudflare-api-token` is. Leave it out with `placeholder: 'true'`. |
| `project-name` | yes | none | The Cloudflare Pages project to deploy to, which must already exist. A deploy's URLs are on the address Cloudflare serves the project at, usually `<project-name>.pages.dev`. `placeholder: 'true'` needs it too: having no deploy to ask, it builds its preview URL on `<project-name>.pages.dev`. |
| `build-dir` | no | `''` | The directory that holds the built site, such as `_build/html`, which `build-lectures` gives in its `build-path` output. Required for a deploy, as `cloudflare-api-token` is. |
| `lectures-dir` | no | `lectures` | The directory of lecture `.md` files that change detection looks in, as a path from the repository root such as `lectures`, with no `./` or trailing slash: each lecture the pull request added or modified gets a link in the comment, and is listed in `changed-files`. Empty turns change detection off, and the comment gives only the preview URL. |
| `engine` | no | `jb1` | What builds the site, with `build-lectures`' values, so pass both actions the same one. It decides each changed lecture's link in the comment: `jb1`, the default, Jupyter Book 1, links the page as `<page>.html`; `mystmd` links it at the slug mystmd gives the page, as `<slug>/`, and reads `toc-file` as the site's `myst.yml`. Without `toc-file`, a mystmd slug is the file name's alone, which is not the page's when the site sets `folders: true`, or when an earlier page's name gives the same slug: name the site's `myst.yml` in `toc-file` for those. A page whose slug is empty, from a name with none of `a-z` and `0-9`, gets no link, since mystmd writes no page for it; nor, without `toc-file`, does a file whose name gives `index`, which mystmd keeps for the site's first page, at its root. Empty means `jb1`. Any other value fails the job, on every event. |
| `toc-file` | no | `''` | A Jupyter Book `_toc.yml`, or with `engine: mystmd` the site's `myst.yml`, whose `project.toc` is read, as a path from the repository root such as `sites/dp/_toc.yml`, for a site built from some of the lectures in `lectures-dir`. A changed `.md` is then listed only when the toc names it, as `<lectures-dir>/<page>.md`, or as `<page>.md` in the toc's own folder for a page of the site's own, and its link is `<page>.html`, or with `mystmd` the page's slug. The toc's `root:` page, or a `myst.yml` toc's first, is not listed. The toc is read one `file:` entry to a line: by the deploy from the checkout, which on a pull request is GitHub's merge commit unless the checkout asks for another ref, and by `placeholder: 'true'` at the pull request's head. When it is missing or names no page, the action warns and lists no lectures. A value with a line break, a leading `/`, or a `.`, `..` or empty part fails the job. Empty, the default, lists the lectures in `lectures-dir` by its own rules. Not used with `lectures-dir: ''`. |
| `comment-key` | no | `''` | Gives this preview a pull request comment of its own, for a repository that previews several sites on Cloudflare Pages, such as one per site in a matrix. The key goes after the comment's heading, as `(dp)`, and in its hidden marker, and the action then finds and updates only the comment with that key. Lowercase letters and digits in words joined by single dashes, at most 28 characters; any other value fails the job, on every event. Empty, the default, is the comment with no key, which a keyed preview never touches. The key does not change where the preview is deployed: each site needs a Pages project of its own. |
| `dispatch-alias` | no | `''` | Deploys on `workflow_dispatch` and `schedule` events too, to this branch, such as `dispatch-canary`, at `https://<alias>.<project-name>.pages.dev`. It must start with `dispatch-`, which keeps it clear of every pull request's `pr-<number>`, and be lowercase letters and digits in words joined by single dashes, at most 28 characters in all. Any other value fails the job, on every event. Such a run has no comment and no changed lectures, and a pull request ignores the input. Empty, the default, deploys on `pull_request` only. |
| `placeholder` | no | `false` | `'true'` posts the pull request's preview comment at once, before there is a build to deploy, and deploys nothing. The comment has the preview's URL and links to the lectures the pull request changes, all built from its number and `project-name`, and says that they show the last deployed push until this one's deploy finishes; the deploy's comment then replaces it. It needs no checkout and no secret, so it runs in a job of its own, with no `needs:`. It posts only where a deploy would run, so not for a pull request from a fork or by Dependabot, nor on any other event. Any value but `'true'` or `'false'` fails the job. |

<!-- END GENERATED -->

## Outputs

<!-- BEGIN GENERATED: outputs. scripts/generate-docs.py writes this from preview-cloudflare/action.yml: edit that, not this. -->

| Output | Description |
|---|---|
| `deployed` | `'true'` when this run deployed a preview, so that `deploy-url` is set, and `'false'` when it did not: then a notice or a warning in the log says why, or `placeholder` is `'true'`. A scheduled or dispatched check should assert `deployed == 'true'`, or it passes without testing the deploy. |
| `deploy-url` | The pull request's preview URL, `https://pr-<number>.<project-name>.pages.dev`, which always shows its newest push, so use it for anything a person will follow; on a `workflow_dispatch` or `schedule` run, `https://<dispatch-alias>.<project-name>.pages.dev`. Its host is the address the deployment is served at, so when Cloudflare serves the project at an address other than `<project-name>.pages.dev`, the URL uses that one. Empty when nothing was deployed. |
| `deployment-url` | The URL of this one deployment, `https://<hash>.<project-name>.pages.dev` for a project served at its own name, which goes on showing this push after later ones. It is read from wrangler's record of the deploy, so its host is the address the deployment is served at, as `deploy-url`'s is. Empty when the record does not name it, and when nothing was deployed. |
| `changed-files` | The lecture files under `lectures-dir` that the pull request added or modified, one path per line, compared from the commit where it branched off. When a shallow checkout's history does not reach that commit within 1,024 commits, the comparison starts from the base branch's tip instead, with a warning, so a lecture changed only on the base branch is listed too. When git fails, the action warns and lists none. With `toc-file`, the files its toc names, which can include pages in the toc's folder. Empty when there are none, with `lectures-dir: ''`, on an event other than `pull_request`, for a pull request from a fork or by Dependabot, and with `placeholder: 'true'`. |

<!-- END GENERATED -->

## Examples

### A build job and a deploy job

A pull request's build in a container, and its deploy as a preview from a second job, which is the only one that holds the token. The build runs notebook code, so it gets no secrets and only read access, and the deploy job runs no notebook or repository code. [preview-netlify's example](preview-netlify.md#a-build-job-and-a-deploy-job) explains each step.

```yaml
name: Preview
on:
  pull_request:

jobs:
  build:
    runs-on: ubuntu-latest
    container:
      image: ghcr.io/quantecon/quantecon-build:latest
    permissions:
      contents: read
      packages: read         # the image pull, as the templates grant it
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: quantecon/actions/setup-environment@v0
      - uses: quantecon/actions/build-lectures@v0
        id: build
      - uses: actions/upload-artifact@v7
        with:
          name: html
          path: ${{ steps.build.outputs.build-path }}
          include-hidden-files: true
          if-no-files-found: error

  deploy:
    needs: build
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write   # the preview comment
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
          # fetch-depth: 0   # a private repository: see Requirements
      - uses: actions/setup-node@v7
        with:
          node-version: '24'
      - uses: actions/download-artifact@v8
        with:
          name: html
          path: _build/html
      - uses: quantecon/actions/preview-cloudflare@v0
        with:
          cloudflare-api-token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
          cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
          project-name: my-lectures
          build-dir: _build/html
```

The deploy job is skipped when the build fails. A branch rule that requires the deploy to pass must therefore require `build` as well, because GitHub counts a skipped required check as passed.

### Outside a pull request

A scheduled or dispatched run deploys only with `dispatch-alias` set, here to `https://dispatch-canary.my-lectures.pages.dev`, which always shows the newest such run. Check `deployed`: a run that deployed nothing still passes. In a workflow like [preview-netlify's](preview-netlify.md#outside-a-pull-request), the deploy job's last steps are:

```yaml
- uses: quantecon/actions/preview-cloudflare@v0
  id: preview
  with:
    cloudflare-api-token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
    project-name: my-lectures
    build-dir: _build/html
    dispatch-alias: dispatch-canary
- name: Fail unless the preview was deployed
  if: steps.preview.outputs.deployed != 'true'
  run: |
    echo "::error::no preview was deployed"
    exit 1
```

### Before the build

A job with `placeholder: 'true'` posts the preview comment within seconds of a push, before the build has finished, as [preview-netlify's](preview-netlify.md#before-the-build) does. It needs `project-name`, which gives the preview's URL, and no secret:

```yaml
  placeholder:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write
    steps:
      - uses: quantecon/actions/preview-cloudflare@v0
        with:
          placeholder: 'true'
          project-name: my-lectures
```

Its comment is headed `## ⏳ Cloudflare Preview Building…`, and the deploy job's comment then replaces it in place.

### Several sites on one pull request

A repository that builds several sites from one folder of lectures previews each site in a comment of its own, as in [preview-netlify's](preview-netlify.md#several-sites-on-one-pull-request): each site deploys to a Pages project of its own, and its preview step sets `comment-key`, the site's name, and `toc-file`, the site's `_toc.yml`. In a deploy job with a matrix over the sites:

```yaml
- uses: quantecon/actions/preview-cloudflare@v0
  with:
    cloudflare-api-token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
    project-name: my-lectures-${{ matrix.site }}
    build-dir: _build/html
    toc-file: sites/${{ matrix.site }}/_toc.yml
    comment-key: ${{ matrix.site }}
```

The comment is headed `## ☁️ Cloudflare Preview Ready! (dp)`, and lists only the changed lectures that `sites/dp/_toc.yml` names.

### A site built with mystmd

A site that `build-lectures` builds with `engine: mystmd` gives its preview step the same `engine`, so that each changed lecture links to the page mystmd made for it, at its slug, such as `/mccall-model/` for `mccall_model.md`. As in [preview-netlify's](preview-netlify.md#a-site-built-with-mystmd), `toc-file` can name the site's `myst.yml`, for slugs that need its toc:

```yaml
- uses: quantecon/actions/preview-cloudflare@v0
  with:
    cloudflare-api-token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
    project-name: my-lectures
    build-dir: _build/html
    engine: mystmd
    toc-file: lectures/myst.yml
```

### In the templates

[`ci.yml`](https://github.com/QuantEcon/actions/blob/main/templates/ci.yml) carries this action as a commented alternative to the `preview-netlify` step in its `deploy` job. To use it, replace that step with the comment's, set `project-name`, and add the two secrets. The `build` job stays as it is. Its `placeholder` job carries this action's step as a comment too: replace that job's step in the same way, with the same `project-name`.

## Behaviour

1. **Whether to deploy.** The action decides first, by the same rules as [preview-netlify](preview-netlify.md#behaviour), and every later step follows the decision. It deploys a pull request from this repository to the branch `pr-<number>`, and a `workflow_dispatch` or `schedule` run with `dispatch-alias` set to the branch that input names; anything else, such as a pull request from a fork, any run by Dependabot, a `push` or a `pull_request_target`, deploys nothing. A run that deploys nothing stops here: it installs nothing, sets `deployed` to `'false'`, passes, and says why in a notice, such as `No Cloudflare preview deployed: pull requests from forks get no secrets.` On `pull_request_target` the message is a warning, because of [Security](#security). A `dispatch-alias` that breaks the input's rules fails the job, on every event.
2. **Changed lectures.** On a `pull_request` event with `lectures-dir` set, the action lists the lectures the pull request added or modified, compared from the commit where it branched off its base branch, by the same rules as [preview-netlify](preview-netlify.md#behaviour), `toc-file`'s and `engine`'s included. That section also says how much history a shallow checkout fetches, and what the action does when git fails.
3. **The CLI.** The `wrangler` version pinned in the action's [`package.json`](https://github.com/QuantEcon/actions/blob/main/preview-cloudflare/package.json) is installed with `npm ci`, into a temporary directory, and its `wrangler` command is added to the `PATH` of the job's later steps.
4. **The deploy:**

   ```text
   wrangler pages deploy <build-dir> --project-name <project-name> --branch <branch> --commit-hash <commit> --commit-message "<run> (<short commit>)"
   ```

   `<branch>` is `pr-<number>` or `dispatch-alias`, as step 1 decided. `<commit>` is the pull request's head commit, or the commit a dispatched or scheduled run is on, and `<short commit>` is its first 7 characters. `<run>` is `PR #<number>`, or the event and branch, such as `workflow_dispatch on main`. The token and the account ID reach the CLI through the environment. A branch other than the project's production branch makes the deployment a preview, so the production site is untouched. wrangler's output is in the "Deployment Output" log group.
5. **The URLs.** wrangler appends a record of the deploy to the file the step names in `WRANGLER_OUTPUT_FILE_PATH`, and the URLs come from that record's `pages-deploy-detailed` line, not from wrangler's log. `deployment-url` is the line's `url`, `https://<hash>.<address>`, where `<address>` is the `pages.dev` address the project is served at. `deploy-url` is built from it, not read: `https://<branch>.<address>` is the alias Cloudflare gives the newest deployment of the branch, and wrangler names the alias only when it sees the deploy finish, while it always names the deployment. Both kinds of branch are already in the form Cloudflare uses for an alias, lowercase letters, digits and dashes, so the alias is the branch name unchanged. The `url` must be `https://<hash>.<name>.pages.dev`, where each of `<hash>` and `<name>` is lowercase letters, digits and dashes. When the record has none of that form, the step warns, builds `deploy-url` on `<project-name>.pages.dev`, and leaves `deployment-url` empty. When `<address>` is not `<project-name>.pages.dev`, a notice says so. Outside a pull request, the preview's URL also goes in a notice, on the run's summary page.
6. **The comment**, on a pull request only. The action finds its own comment among all of the pull request's comments, and updates it, as [preview-netlify](preview-netlify.md#behaviour) does; if it has none, it posts a new one. Its own is a comment by `github-actions[bot]` that starts with the hidden line `<!-- quantecon-preview:cloudflare -->`, or with `## ☁️ Cloudflare Preview Ready!`, as its comments did before that line was added. It never edits anyone else's comment. Its lecture links are built as in preview-netlify's, for the `engine` given. Under Build Info, a "This deployment" line gives `deployment-url`, when wrangler's record named one. With `comment-key`, both headings end with ` (<key>)`, the hidden line is `<!-- quantecon-preview:cloudflare:<key> -->`, and only a comment that starts with it is the action's own, as in preview-netlify's.
7. **With `placeholder: 'true'`**, the action decides, installs nothing, deploys nothing and posts the pending comment, as [preview-netlify](preview-netlify.md#behaviour) does. Its preview URL is `https://pr-<number>.<project-name>.pages.dev`: with no deployment to take an address from, it uses the project's name. That is the URL step 5 builds for a project served at its own name. For one served at another address, the deploy's comment has the right links when it replaces this one. It has no "This deployment" line, since there is no deployment yet.

To know whether a preview was deployed, check `deployed`. A scheduled or dispatched check should fail unless it is `'true'`, as in [Outside a pull request](#outside-a-pull-request): otherwise a run that deployed nothing, because `dispatch-alias` was left out, say, passes having tested nothing.

### What fails the job

- A `dispatch-alias` other than `dispatch-` followed by lowercase letters and digits in words joined by single dashes, at most 28 characters in all, on any event.
- A `placeholder` other than `'true'` or `'false'`, on any event.
- A `comment-key` other than lowercase letters and digits in words joined by single dashes, at most 28 characters, on any event.
- A `toc-file` that starts with `/`, or has a `.`, `..` or empty part, on any event.
- An `engine` other than `jb1`, `mystmd` or empty, on any event.
- A run that would deploy, without `cloudflare-api-token`, `cloudflare-account-id` or `build-dir`, before anything is installed.
- `npm ci` failing to install the pinned CLI, or the installed CLI failing to run.
- `wrangler pages deploy` failing.
- The comment failing to post, for want of `pull-requests: write`.

## Security

Previews of pull requests from forks are not supported, and the action skips them. Do not run it from a `pull_request_target` workflow to get around that. A workflow triggered that way builds and runs the fork's notebooks with `CLOUDFLARE_API_TOKEN` and a write-scoped `GITHUB_TOKEN` within their reach, the pattern known as a "pwn request". It would not produce a preview either: the action never deploys on `pull_request_target`, whatever `dispatch-alias` says, and warns instead.

`dispatch-alias` does not widen who can deploy. A `workflow_dispatch` run needs write access to the repository, and a `schedule` run uses the workflow on the default branch, so either already has the repository's secrets.

## Troubleshooting

**`npm ci of the pinned wrangler failed — see the npm output above (it needs registry.npmjs.org)`.** The runner cannot reach the npm registry, or npm is missing.

**`wrangler installed but does not run — see the output above`.** Usually a Node older than 22.12. Set up Node 24 before this action.

**`A deploy needs cloudflare-api-token, cloudflare-account-id and build-dir, and this run has no …`.** The step does not pass them, or the repository has no such secret, which then reads as empty. A run that deploys nothing, such as a fork's pull request, is not checked. A placeholder's step needs none of the three: give it `placeholder: 'true'`.

**`cloudflare-api-token is not used with placeholder: 'true'`, or `cloudflare-account-id`, in a warning.** Take it out of the placeholder's step, so that its job holds no deploy secret. The comment is posted either way.

**`wrangler pages deploy failed (exit …) — see the Deployment Output group above`.** wrangler's own message is in that group.

- An authentication error: the token lacks **Cloudflare Pages**, **Edit**, has expired, or belongs to another account than `CLOUDFLARE_ACCOUNT_ID`.
- `The Pages project "…" does not exist.`: `project-name` must match the project's name exactly, in the account that `CLOUDFLARE_ACCOUNT_ID` names. The action never creates a project.

**The preview URL answers 404, or shows another site.** A new alias can take a few seconds to appear; if the 404 lasts, check that `build-dir` holds an `index.html`. A placeholder's links are on `<project-name>.pages.dev`, which is the wrong host for a project served at another address, until the deploy's comment replaces them: see the notice below. The deploy's URLs are on the address the deployment is served at, unless the deploy warned that wrangler's record gave none.

**`wrangler's record of the deploy gives no deployment URL of the form https://<hash>.<name>.pages.dev …`, in a warning.** The deploy succeeded, but wrangler's record of it names no URL of the form the step expects, which would mean the pinned wrangler has changed what it writes. `deploy-url` is then built on `<project-name>.pages.dev`, right only for a project served at its own name, and `deployment-url` is empty. It is a bug in the action: report it at [QuantEcon/actions](https://github.com/QuantEcon/actions/issues), with the warning and the Deployment Output group.

**`Cloudflare serves the project … at …, not ….pages.dev`, in a notice.** Cloudflare serves the project at a `pages.dev` address other than its name. The deploy's URLs use that address, so they are right. A placeholder's comment links to `<project-name>.pages.dev` until the deploy's comment replaces it. For the placeholder's links to be right too, deploy to a project served at its own name.

**`Resource not accessible by integration`, when commenting.** The job lacks `pull-requests: write`.

**The comment lists no changed lectures, lists one the pull request did not change, or a link leads to a missing page.** See [preview-netlify's troubleshooting](preview-netlify.md#troubleshooting): the two actions detect and link lectures the same way.

**The comment has no "This deployment" line.** wrangler's record of the deploy named no per-deployment URL, so `deployment-url` is empty, and the deploy warned as above. The placeholder's comment never has one.

**The comment still says "Cloudflare Preview Building…", or the placeholder's links answer 404.** See [preview-netlify's troubleshooting](preview-netlify.md#troubleshooting). The placeholder's URL is the deploy's for a project served at its own name; for one served at another address, the deploy's notice above says so.

**`No Cloudflare preview deployed: …`, in a notice, or `dispatch-alias […] must be dispatch- followed by …`.** See [preview-netlify's troubleshooting](preview-netlify.md#troubleshooting): the two actions decide whether to deploy the same way.

**A dispatched or scheduled run deployed, but posted no comment.** Expected: there is no pull request to comment on. The URL is in `deploy-url`, and in a notice on the run's summary page.

**`project-name must be a single line`, `build-dir must be a single line` or `lectures-dir must be a single line`.** Each is one value, and a line break would end the line that prints it, and the runner reads a next line that starts with `::` as a workflow command. So the action fails in its first step, before it has done anything. A YAML block scalar (`|`), or an expression whose value spans lines, puts one there: write the value on one line. See [Security](../security.md#what-the-actions-themselves-do).
