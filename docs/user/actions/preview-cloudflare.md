# preview-cloudflare

> This describes `main`. For the version you pin, open the manual at that tag. Changes not yet released are under `[Unreleased]` in the [CHANGELOG](https://github.com/QuantEcon/actions/blob/main/CHANGELOG.md).

Deploys a pull request's built site to Cloudflare as a preview, in one of two modes. The mode follows the name the call gives:

- **Workers mode,** with `worker-name` and `account-subdomain`, uploads the site to an existing Cloudflare Worker as a new version of it, with the alias `pr-<number>` pointed at that version. The preview's URL is `https://pr-<number>-<worker-name>.<account-subdomain>.workers.dev`. The upload never changes what the Worker serves in production. This is the mode to set up.
- **Pages mode,** with `project-name`, deploys the site to a Cloudflare Pages project, on the branch `pr-<number>`, at `https://pr-<number>.<project-name>.pages.dev` for a project served at its own name. It is the legacy mode, kept for repositories that preview on Pages today, and it says so in a notice on each run: see [Legacy: Cloudflare Pages](#legacy-cloudflare-pages).

`platform` can name the mode too, as `workers` or `pages`, and must then agree with the name given. In either mode the preview's URL stays the same for every push to the pull request, and each push also gets a URL of its own, which goes on showing that one push. The action then posts one comment on the pull request, and updates it on each later push, with:

- the preview URL and the commit it shows;
- under "Changed Lectures", a link to the page of each lecture that differs between the pull request and its base branch;
- under "Build Info", a link to the workflow run, and the URL of this push's own version or deployment.

With `placeholder: 'true'`, in a job of its own, it deploys nothing and posts that comment within seconds of a push instead, before the build has finished, and the deploy's comment later replaces it: see [Before the build](#before-the-build).

It deploys on `pull_request` events, and skips pull requests from forks and from Dependabot, whose runs get no secrets. With `dispatch-alias` set, it also deploys a `workflow_dispatch` or `schedule` run's build, to that alias and with no comment: see [Outside a pull request](#outside-a-pull-request). On any other event it deploys nothing, and says why in a notice. Its `deployed` output tells the workflow which happened.

## When to use it

Use it in a job of its own that deploys a pull request's build, in place of the Netlify step in [`ci.yml`](https://github.com/QuantEcon/actions/blob/main/templates/ci.yml)'s `deploy` job, which carries this step as a comment. The build job runs [`build-lectures`](build-lectures.md) and uploads the site as an artifact, and the deploy job downloads it and runs this action, so that only the deploy job, which runs no notebook code, holds the Cloudflare token: see [A build job and a deploy job](#a-build-job-and-a-deploy-job). The action also works as a step after `build-lectures` in the same job.

- **Or on Netlify.** [`preview-netlify`](preview-netlify.md) does the same on Netlify, and is the one `ci.yml` uses. [Netlify or Cloudflare?](preview-netlify.md#netlify-or-cloudflare) compares them.
- **From `preview-workers`.** That action is deprecated, and Workers mode replaces it: change the step's `uses:` to `quantecon/actions/preview-cloudflare@v0` and keep its inputs. The comment keeps its heading and hidden marker, so the action goes on updating the comment `preview-workers` posted.
- **From Pages to Workers.** See [Moving from Pages to Workers](#moving-from-pages-to-workers).
- **Not to publish the site.** [`publish-gh-pages`](publish-gh-pages.md) publishes to GitHub Pages, and [`deploy-cloudflare`](deploy-cloudflare.md) publishes a site to a Worker's production URL, checking who can see it. This action never deploys to production.
- **To check the preview outside a pull request**, from a scheduled or dispatched run, set `dispatch-alias`: see [Outside a pull request](#outside-a-pull-request).

## Requirements

- **Runner.** Any, with `bash`, `git` and `npm`, as GitHub-hosted runners and the QuantEcon images have. The job must be able to reach `registry.npmjs.org`: `wrangler` is installed each run from the lockfile beside the action.
- **Node.** 22.19 or later, which the pinned `wrangler` needs. The QuantEcon images carry Node 24. On a standard runner, set it up before this action with `actions/setup-node`, as in [preview-netlify's example](preview-netlify.md#on-a-standard-runner).
- **Permissions.** `pull-requests: write`, for the comment. The job also needs `contents: read` for `actions/checkout`. A run outside a pull request posts no comment, so it needs only `contents: read`. A placeholder's job needs the same two, and no checkout: `pull-requests: write` for the comment and the pull request's changed files, and `contents: read` to look for `_toc.yml`, or to read `toc-file`.
- **Secrets.** In Workers mode, `CLOUDFLARE_WORKERS_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, from [Setting up a Cloudflare Worker](#setting-up-a-cloudflare-worker); in Pages mode, `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, from [Setting up Cloudflare Pages](#setting-up-cloudflare-pages). A placeholder needs neither, only the names: `worker-name` and `account-subdomain`, or `project-name`.
- **Files in your repository.** None beyond the built site: in Workers mode the action writes the Worker's wrangler configuration for each run. The comment's lecture links compare the pull request's head with the commit where it branched off its base branch. A checkout with `fetch-depth: 0` has that commit, and nothing is fetched. From a shallow checkout, such as `actions/checkout`'s default of one commit, the action fetches history until it finds it, up to 1,024 commits behind the pull request's base and head: see [preview-netlify's Behaviour](preview-netlify.md#behaviour). That fetch uses whatever credentials `actions/checkout` left in the checkout, and with `persist-credentials: false`, as `ci.yml` sets, it has none. A public repository needs none. A private repository checks out with `fetch-depth: 0`, so that nothing is fetched.
- **Setup outside GitHub.** A Cloudflare Worker and a token for it, once: see [Setting up a Cloudflare Worker](#setting-up-a-cloudflare-worker).

## Setting up a Cloudflare Worker

1. **A Cloudflare account,** with a `workers.dev` subdomain. The dashboard's **Workers & Pages** overview shows it, as `<account-subdomain>.workers.dev`. That part before `.workers.dev` is the `account-subdomain` input.
2. **Create the Worker by hand, under its final name,** as a placeholder that holds no site, such as the dashboard's Hello World template. Its name is the `worker-name` input. The action uploads only new versions, and never creates a Worker: `wrangler versions upload` refuses a Worker that does not exist. What the Worker serves in production stays the placeholder, at `https://<worker-name>.<account-subdomain>.workers.dev`.
   - **Keep its preview URLs on,** in the Worker's **Settings**, under **Domains & Routes**. A version is served at its preview URLs only while they are on, and an upload does not turn them on: with them off, the upload fails the job, since its preview would not load.
   - **Its name's length.** A preview's hostname starts `<alias>-<worker-name>`, which Cloudflare requires to fit in 63 characters. A name of up to 54 characters leaves room for every pull request up to number 99999, and one of up to 34 for the longest `dispatch-alias`.
3. **Find the account ID.** It is in the dashboard's URL, `https://dash.cloudflare.com/<account-id>/…`, and on the **Workers & Pages** overview.
4. **Create an account-owned API token for this one Worker.** Under **Manage account**, **Account API tokens**, **Create token**, give it **Individual Workers Editor**, scoped to **Specified Workers** and this Worker alone. Copy it when it is shown: Cloudflare shows it only once. A token made under **My Profile** cannot be scoped to one Worker. This one can upload versions of this Worker but no other, and cannot create a Worker.
5. **Add both as repository secrets**, under the repository's **Settings**, **Secrets and variables**, **Actions**:

   | Secret | Value |
   |---|---|
   | `CLOUDFLARE_WORKERS_TOKEN` | the token from step 4 |
   | `CLOUDFLARE_ACCOUNT_ID` | the account ID from step 3 |

   The Worker's name and the account subdomain are not secret. A repository can keep them as variables, under the same page's **Variables** tab, and pass `${{ vars.… }}`, or write them into the workflow.

The previews then appear at these URLs:

| Version | URL |
|---|---|
| Pull request 5, newest push | `https://pr-5-<worker-name>.<account-subdomain>.workers.dev` |
| One push | `https://<first 8 characters of the version ID>-<worker-name>.<account-subdomain>.workers.dev` |
| The newest scheduled or dispatched run with `dispatch-alias: dispatch-canary` | `https://dispatch-canary-<worker-name>.<account-subdomain>.workers.dev` |
| The Worker's production URL, which the action leaves alone | `https://<worker-name>.<account-subdomain>.workers.dev` |

Who can open them is the Worker's to say: they are public unless the Worker is behind Cloudflare Access, which the action neither sets up nor checks.

## Inputs

<!-- BEGIN GENERATED: inputs. scripts/generate-docs.py writes this from preview-cloudflare/action.yml: edit that, not this. -->

| Input | Required | Default | Description |
|---|---|---|---|
| `cloudflare-api-token` | no | `''` | A Cloudflare API token, from a repository secret. In Workers mode, an account-owned token that can edit this one Worker, such as `secrets.CLOUDFLARE_WORKERS_TOKEN`; in Pages mode, one that can edit Cloudflare Pages in the account, such as `secrets.CLOUDFLARE_API_TOKEN`. Required for a deploy: a run that would deploy without it fails before anything is installed. Leave it out with `placeholder: 'true'`. |
| `cloudflare-account-id` | no | `''` | The ID of the Cloudflare account that owns the Worker or the Pages project, from a repository secret such as `secrets.CLOUDFLARE_ACCOUNT_ID`. Required for a deploy, as `cloudflare-api-token` is. Leave it out with `placeholder: 'true'`. |
| `worker-name` | no | `''` | Workers mode: the Worker to upload each preview to, which must already exist with its preview URLs on: lowercase letters, digits and dashes, not starting or ending with a dash. A preview's hostname starts `<alias>-<worker-name>`, which must fit in 63 characters, so a name of up to 54 characters leaves room for every pull request up to number 99999. Give it with `account-subdomain`, and not with `project-name`. `placeholder: 'true'` needs it too. |
| `account-subdomain` | no | `''` | Workers mode: the account's `workers.dev` subdomain, `my-subdomain` for `*.my-subdomain.workers.dev`, which `my-subdomain.workers.dev` also gives. The preview URLs are built from it, and checked against the URL Cloudflare reports for each upload. Give it with `worker-name`, and not with `project-name`. `placeholder: 'true'` needs it too. |
| `project-name` | no | `''` | Pages mode, the legacy one: the Cloudflare Pages project to deploy to, which must already exist. A deploy's URLs are on the address Cloudflare serves the project at, usually `<project-name>.pages.dev`. Not with `worker-name` or `account-subdomain`. `placeholder: 'true'` needs it too: having no deploy to ask, it builds its preview URL on `<project-name>.pages.dev`. |
| `platform` | no | `''` | `workers` or `pages`: the mode the call means. Empty, the default, takes the mode from the names the call gives: `worker-name` and `account-subdomain` deploy to a Worker, and `project-name` to a Pages project. A value that is given must agree with them, so `platform: pages` with `worker-name`, or `platform: workers` with `project-name`, fails the job before anything runs, as does any other value. A call that gives `project-name` and a Workers input, or none of the three, fails the same way, whatever `platform` says. A caller still on Pages can set `pages` to mark the call as legacy. |
| `build-dir` | no | `''` | The directory that holds the built site, such as `_build/html`, which `build-lectures` gives in its `build-path` output. Required for a deploy, as `cloudflare-api-token` is. |
| `lectures-dir` | no | `lectures` | The directory of lecture `.md` files that change detection looks in, as a path from the repository root such as `lectures`, with no `./` or trailing slash: each lecture the pull request added or modified gets a link in the comment, and is listed in `changed-files`. `.` is the repository root, where every `.md` counts by the same rules, a `README.md` and any under `.github/` among them, so a site whose pages are there is best given a `toc-file` too. Empty turns change detection off, and the comment gives only the preview URL. |
| `engine` | no | `jb1` | What builds the site, with `build-lectures`' values, so pass both actions the same one. It decides each changed lecture's link in the comment: `jb1`, the default, Jupyter Book 1, links the page as `<page>.html`; `mystmd` links it at the slug mystmd gives the page, as `<slug>/`, and reads `toc-file` as mystmd reads the site's `myst.yml`, or its `_toc.yml`. Without `toc-file`, a mystmd slug is the file name's alone, which is not the page's when the site sets `folders: true`, or when an earlier page's name gives the same slug: name the site's `myst.yml` in `toc-file` for those. A page whose slug is empty, from a name with none of `a-z` and `0-9`, gets no link, since mystmd writes no page for it; nor, without `toc-file`, does a file whose name gives `index`, which mystmd keeps for the site's first page, at its root. Without `toc-file` the action cannot tell which page is first, so a first page named other than `intro.md` or `index.md`, such as `about.md`, gets a link at its slug, where mystmd serves nothing: give such a site a `toc-file`. Empty means `jb1`. Any other value fails the job, on every event. |
| `toc-file` | no | `''` | A Jupyter Book `_toc.yml`, or with `engine: mystmd` the site's `myst.yml`, whose `project.toc` is read, or for a site whose `myst.yml` has none, its `_toc.yml`, read as mystmd reads one, as a path from the repository root such as `sites/dp/_toc.yml`, for a site built from some of the lectures in `lectures-dir`. A changed `.md` is then listed only when the toc names it, as `<lectures-dir>/<page>.md`, or as `<page>.md` in the toc's own folder for a page of the site's own, and its link is `<page>.html`, or with `mystmd` the page's slug. The toc's `root:` page, or a `myst.yml` toc's first, is not listed. The toc is read one `file:` entry to a line: by the deploy from the checkout, which on a pull request is GitHub's merge commit unless the checkout asks for another ref, and by `placeholder: 'true'` at the pull request's head. When it is missing or names no page, the action warns and lists no lectures. A value with a line break, a leading `/`, or a `.`, `..` or empty part fails the job. Empty, the default, lists the lectures in `lectures-dir` by its own rules. Not used with `lectures-dir: ''`. |
| `comment-key` | no | `''` | Gives this preview a pull request comment of its own, for a repository that previews several sites on Cloudflare, such as one per site in a matrix. The key goes after the comment's heading, as `(dp)`, and in its hidden marker, and the action then finds and updates only the comment with that key. Lowercase letters and digits in words joined by single dashes, at most 28 characters; any other value fails the job, on every event. Empty, the default, is the comment with no key, which a keyed preview never touches. The key does not change where the preview is deployed: each site needs a Worker, or a Pages project, of its own. |
| `dispatch-alias` | no | `''` | Deploys on `workflow_dispatch` and `schedule` events too, to this alias, such as `dispatch-canary`: in Workers mode at `https://<alias>-<worker-name>.<account-subdomain>.workers.dev`, and in Pages mode on the branch of that name, at `https://<alias>.<project-name>.pages.dev`. It must start with `dispatch-`, which keeps it clear of every pull request's `pr-<number>`, and be lowercase letters and digits in words joined by single dashes, at most 28 characters in all, and in Workers mode `<alias>-<worker-name>` must fit in 63 characters. Any other value fails the job, on every event. Such a run has no comment and no changed lectures, and a pull request ignores the input. Empty, the default, deploys on `pull_request` only. |
| `placeholder` | no | `false` | `'true'` posts the pull request's preview comment at once, before there is a build to deploy, and deploys nothing. The comment has the preview's URL and links to the lectures the pull request changes, all built from its number and `worker-name` and `account-subdomain`, or `project-name`, and says that they show the last deployed push until this one's deploy finishes; the deploy's comment then replaces it. It needs no checkout and no secret, so it runs in a job of its own, with no `needs:`. It posts only where a deploy would run, so not for a pull request from a fork or by Dependabot, nor on any other event. Any value but `'true'` or `'false'` fails the job. |

<!-- END GENERATED -->

## Outputs

<!-- BEGIN GENERATED: outputs. scripts/generate-docs.py writes this from preview-cloudflare/action.yml: edit that, not this. -->

| Output | Description |
|---|---|
| `deployed` | `'true'` when this run deployed a preview, so that `deploy-url` is set, and `'false'` when it did not: then a notice or a warning in the log says why, or `placeholder` is `'true'`. A scheduled or dispatched check should assert `deployed == 'true'`, or it passes without testing the deploy. |
| `deploy-url` | The pull request's preview URL, which always shows its newest push, so use it for anything a person will follow. In Workers mode, `https://pr-<number>-<worker-name>.<account-subdomain>.workers.dev`, built from the inputs and set only when wrangler's record of the upload names the same URL: one that names another, or none, fails the job, and when wrangler writes no record, it is set unchecked, with a warning. In Pages mode, `https://pr-<number>.<project-name>.pages.dev`, whose host is the address the deployment is served at, so when Cloudflare serves the project at an address other than `<project-name>.pages.dev`, the URL uses that one. On a `workflow_dispatch` or `schedule` run, `dispatch-alias` takes the place of `pr-<number>`. Empty when nothing was deployed. |
| `deployment-url` | The URL of this one push, which goes on showing it after later ones, read from wrangler's record. In Workers mode, the version's, `https://<first 8 characters of the version ID>-<worker-name>.<account-subdomain>.workers.dev`, for as long as Cloudflare keeps the version. In Pages mode, the deployment's, `https://<hash>.<project-name>.pages.dev` for a project served at its own name, on the address the deployment is served at, as `deploy-url`'s is. Empty when the record does not name it in that form, and when nothing was deployed. |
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
          cloudflare-api-token: ${{ secrets.CLOUDFLARE_WORKERS_TOKEN }}
          cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
          worker-name: my-lectures
          account-subdomain: my-subdomain
          build-dir: _build/html
```

The deploy job is skipped when the build fails. A branch rule that requires the deploy to pass must therefore require `build` as well, because GitHub counts a skipped required check as passed.

### Outside a pull request

A scheduled or dispatched run deploys only with `dispatch-alias` set, here to `https://dispatch-canary-my-lectures.my-subdomain.workers.dev`, which always shows the newest such run. Check `deployed`: a run that deployed nothing still passes. In a workflow like [preview-netlify's](preview-netlify.md#outside-a-pull-request), the deploy job's last steps are:

```yaml
- uses: quantecon/actions/preview-cloudflare@v0
  id: preview
  with:
    cloudflare-api-token: ${{ secrets.CLOUDFLARE_WORKERS_TOKEN }}
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
    worker-name: my-lectures
    account-subdomain: my-subdomain
    build-dir: _build/html
    dispatch-alias: dispatch-canary
- name: Fail unless the preview was deployed
  if: steps.preview.outputs.deployed != 'true'
  run: |
    echo "::error::no preview was deployed"
    exit 1
```

### Before the build

A job with `placeholder: 'true'` posts the preview comment within seconds of a push, before the build has finished, as [preview-netlify's](preview-netlify.md#before-the-build) does. It needs the names that give the preview's URL, `worker-name` and `account-subdomain`, and no secret:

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
          worker-name: my-lectures
          account-subdomain: my-subdomain
```

Its comment is headed `## ⏳ Cloudflare Workers Preview Building…`, and the deploy job's comment then replaces it in place. Before a pull request's first deploy, its links answer 404, as the comment says.

### Several sites on one pull request

A repository that builds several sites from one folder of lectures previews each site in a comment of its own, as in [preview-netlify's](preview-netlify.md#several-sites-on-one-pull-request): each site uploads to a Worker of its own, and its preview step sets `comment-key`, the site's name, and `toc-file`, the site's `_toc.yml`. Each Worker has a token of its own, as [step 4](#setting-up-a-cloudflare-worker) makes it, here in a secret named after the site, such as `CLOUDFLARE_WORKERS_TOKEN_DP`. In a deploy job with a matrix over the sites:

```yaml
- uses: quantecon/actions/preview-cloudflare@v0
  with:
    cloudflare-api-token: ${{ secrets[format('CLOUDFLARE_WORKERS_TOKEN_{0}', matrix.site)] }}
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
    worker-name: my-lectures-${{ matrix.site }}
    account-subdomain: my-subdomain
    build-dir: _build/html
    toc-file: sites/${{ matrix.site }}/_toc.yml
    comment-key: ${{ matrix.site }}
```

The comment is headed `## ☁️ Cloudflare Workers Preview Ready! (dp)`, and lists only the changed lectures that `sites/dp/_toc.yml` names.

### Moving from Pages to Workers

A call in Pages mode moves to Workers mode by its names and its token: [set up a Worker](#setting-up-a-cloudflare-worker), then give `worker-name` and `account-subdomain` in place of `project-name`, and the Worker's token as `cloudflare-api-token`, in each step that calls the action, the placeholder's included. With `platform: pages` set, take it out, or set it to `workers`. Nothing else changes:

```yaml
- uses: quantecon/actions/preview-cloudflare@v0
  with:
    cloudflare-api-token: ${{ secrets.CLOUDFLARE_WORKERS_TOKEN }}   # was CLOUDFLARE_API_TOKEN
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
    worker-name: my-lectures                                       # was project-name: my-lectures
    account-subdomain: my-subdomain
    build-dir: _build/html
```

The two modes keep a comment each, with headings and hidden markers of their own, so a pull request that is open when the call moves keeps its Pages comment beside the new Workers one. Its links go on showing the last Pages deploy. Once nothing deploys to the Pages project, it can be deleted.

### A site built with mystmd

A site that `build-lectures` builds with `engine: mystmd` gives its preview step the same `engine`, so that each changed lecture links to the page mystmd made for it, at its slug, such as `/mccall-model/` for `mccall_model.md`. As in [preview-netlify's](preview-netlify.md#a-site-built-with-mystmd), `toc-file` can name the site's `myst.yml`, or its `_toc.yml` when the `myst.yml` has no `project.toc`, for slugs that need the toc:

```yaml
- uses: quantecon/actions/preview-cloudflare@v0
  with:
    cloudflare-api-token: ${{ secrets.CLOUDFLARE_WORKERS_TOKEN }}
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
    worker-name: my-lectures
    account-subdomain: my-subdomain
    build-dir: _build/html
    engine: mystmd
    toc-file: lectures/myst.yml
```

`engine` works the same way in Pages mode. mystmd writes no `404.html`, so in Workers mode a preview of a mystmd site answers a page it does not have with a plain 404, as step 6 of [Behaviour](#behaviour) says of any site without one.

### In the templates

[`ci.yml`](https://github.com/QuantEcon/actions/blob/main/templates/ci.yml) carries this action, in Workers mode, as a commented alternative to the `preview-netlify` step in its `deploy` job, and in its `placeholder` job. To use it, replace each of those steps with the comment's, set `worker-name` and `account-subdomain` in both, and add the two secrets. The `build` job stays as it is. A second commented step in each job, marked legacy, is the same call in Pages mode.

## Behaviour

1. **The mode.** The action's first step, before anything else runs, takes the mode from the names given: `worker-name` and `account-subdomain` for Workers mode, `project-name` for Pages mode. `platform`, when it is set, must name the same mode. A call that gives `project-name` and a Workers input, or none of the three, or Workers mode without both of its names, fails here, as does a `platform` that disagrees or is neither `workers` nor `pages`. Each error says what to change. Pages mode prints a notice that it is the legacy mode.
2. **Whether to deploy.** The action decides next, by the same rules as [preview-netlify](preview-netlify.md#behaviour), and every later step follows the decision. It deploys a pull request from this repository to the alias `pr-<number>`, and a `workflow_dispatch` or `schedule` run with `dispatch-alias` set to the alias that input names; anything else, such as a pull request from a fork, any run by Dependabot, a `push` or a `pull_request_target`, deploys nothing. A run that deploys nothing stops after its input checks: it installs nothing, sets `deployed` to `'false'`, passes, and says why in a notice, such as `No Cloudflare Workers preview deployed: pull requests from forks get no secrets.`, or `No Cloudflare preview deployed: …` in Pages mode. On `pull_request_target` the message is a warning, because of [Security](#security). A `dispatch-alias` that breaks the input's rules fails the job, on every event.
3. **The inputs.** On every event, `placeholder`, `comment-key`, `toc-file` and `engine` must have their forms, and in Workers mode `worker-name` must be a hostname label, `account-subdomain` must give one, and a `dispatch-alias` must fit in one hostname label with the Worker's name, so that a mistake shows on the next pull request. For a run that will deploy in Workers mode, `pr-<number>` must fit too, and in either mode a deploy needs `cloudflare-api-token`, `cloudflare-account-id` and `build-dir`. Each refusal fails the job before anything is installed.
4. **Changed lectures.** On a `pull_request` event with `lectures-dir` set, the action lists the lectures the pull request added or modified, compared from the commit where it branched off its base branch, by the same rules as [preview-netlify](preview-netlify.md#behaviour), `toc-file`'s and `engine`'s included. That section also says how much history a shallow checkout fetches, and what the action does when git fails.
5. **The CLI.** The `wrangler` version pinned in the action's [`package.json`](https://github.com/QuantEcon/actions/blob/main/preview-cloudflare/package.json) is installed with `npm ci`, into a temporary directory, and in either mode its `wrangler` command is added to the `PATH` of the job's later steps.
6. **The upload,** in Workers mode. The action writes a wrangler configuration naming the Worker and `build-dir`'s absolute path as its static assets, the configuration [`deploy-cloudflare`](deploy-cloudflare.md) deploys with, and one setting more: `not_found_handling: 404-page`, so that the preview answers a path it has no file for with the site's nearest `404.html` and a 404 status, or with a plain 404 when the site has none. Then it runs:

   ```text
   wrangler versions upload --config <generated config> --preview-alias <alias> --message "<run> (<short commit>)"
   ```

   `<alias>` is `pr-<number>` or `dispatch-alias`, as step 2 decided. `<run>` is `PR #<number>`, or the event and branch, such as `workflow_dispatch on main`, and `<short commit>` is the first 7 characters of the commit. The token and the account ID reach the CLI through the environment. `versions upload` makes a new version and points the alias at it; sending production traffic to a version is `wrangler versions deploy`, which the action never runs. wrangler's output is in the "Upload Output" log group. Pages mode deploys instead, as [How Pages mode deploys](#how-pages-mode-deploys) says.
7. **The URLs,** in Workers mode. `deploy-url` is built from the inputs, `https://<alias>-<worker-name>.<account-subdomain>.workers.dev`, which is the URL the placeholder's comment links to as well. wrangler appends a record of the upload to the file the step names in `WRANGLER_OUTPUT_FILE_PATH`, and its `version-upload` line names the URLs Cloudflare serves the alias and the version at. The log prints it, in the "wrangler's record of the upload" group. The action checks the built URL against it:
   - the same URL: `deploy-url` is set, and `deployment-url` is the record's version URL, when it is of the form in the Outputs table;
   - another URL, which a wrong `account-subdomain` gives: the job fails;
   - no URL, which a Worker with its preview URLs off gives: the job fails;
   - no record at all: `deploy-url` is set unchecked, `deployment-url` is empty, and the step warns.

   Outside a pull request, the preview's URL also goes in a notice, on the run's summary page.
8. **The comment**, on a pull request only. The action finds its own comment among all of the pull request's comments, and updates it, as [preview-netlify](preview-netlify.md#behaviour) does; if it has none, it posts a new one. In Workers mode its own is a comment by `github-actions[bot]` that starts with the hidden line `<!-- quantecon-preview:workers -->`, or with `## ☁️ Cloudflare Workers Preview Ready!`, which is the comment `preview-workers` posts too. In Pages mode it is one that starts with `<!-- quantecon-preview:cloudflare -->`, or with `## ☁️ Cloudflare Preview Ready!`, as its comments did before that line was added. It never edits anyone else's comment, nor the other mode's. Its lecture links are built as in preview-netlify's, for the `engine` given, in either mode. Under Build Info, a "This deployment" line gives `deployment-url`, when there is one. With `comment-key`, both headings end with ` (<key>)`, the hidden line ends with `:<key> -->`, and only a comment that starts with it is the action's own, as in preview-netlify's.
9. **With `placeholder: 'true'`**, the action chooses its mode, decides, checks its inputs, installs nothing, deploys nothing and posts the pending comment, as [preview-netlify](preview-netlify.md#behaviour) does. In Workers mode its preview URL is the one step 7 builds; in Pages mode, the one [How Pages mode deploys](#how-pages-mode-deploys) gives for a project served at its own name. It has no "This deployment" line, since there is no version yet.

To know whether a preview was deployed, check `deployed`. A scheduled or dispatched check should fail unless it is `'true'`, as in [Outside a pull request](#outside-a-pull-request): otherwise a run that deployed nothing, because `dispatch-alias` was left out, say, passes having tested nothing.

### What fails the job

- A call that gives `project-name` and `worker-name` or `account-subdomain`, or none of the three, or `worker-name` or `account-subdomain` without the other, on any event, before anything else runs.
- A `platform` other than `workers`, `pages` or empty, or one that names the other mode than the names given, on any event, before anything else runs.
- A `dispatch-alias` other than `dispatch-` followed by lowercase letters and digits in words joined by single dashes, at most 28 characters in all, on any event, or in Workers mode one that does not fit in one hostname label with `worker-name`.
- A `placeholder` other than `'true'` or `'false'`, on any event.
- In Workers mode, a `worker-name` or `account-subdomain` that is not a hostname label, on any event.
- A `comment-key` other than lowercase letters and digits in words joined by single dashes, at most 28 characters, on any event.
- A `toc-file` that starts with `/`, or has a `.`, `..` or empty part, on any event.
- An `engine` other than `jb1`, `mystmd` or empty, on any event.
- A run that would deploy, without `cloudflare-api-token`, `cloudflare-account-id` or `build-dir`, or in Workers mode with a `worker-name` too long for `pr-<number>`, before anything is installed.
- `npm ci` failing to install the pinned CLI, or the installed CLI failing to run.
- In Workers mode, a `build-dir` that is not a directory, `wrangler versions upload` failing, or wrangler's record of the upload naming another preview URL than `deploy-url`, or none.
- In Pages mode, `wrangler pages deploy` failing.
- The comment failing to post, for want of `pull-requests: write`.

## Security

Previews of pull requests from forks are not supported, and the action skips them. Do not run it from a `pull_request_target` workflow to get around that. A workflow triggered that way builds and runs the fork's notebooks with the Cloudflare token and a write-scoped `GITHUB_TOKEN` within their reach, the pattern known as a "pwn request". It would not produce a preview either: the action never deploys on `pull_request_target`, whatever `dispatch-alias` says, and warns instead.

The Workers token from [step 4](#setting-up-a-cloudflare-worker) can upload versions of one Worker, and deploy them to its production URL, but reaches no other Worker and cannot create one. Keep it in the deploy job, which runs no notebook code, as the examples do.

`dispatch-alias` does not widen who can deploy. A `workflow_dispatch` run needs write access to the repository, and a `schedule` run uses the workflow on the default branch, so either already has the repository's secrets.

## Troubleshooting

**`This call gives … which only Workers mode takes, and project-name, which only Pages mode takes`, `This call gives no worker-name, account-subdomain or project-name`, or `Workers mode needs worker-name and account-subdomain`.** The call's names must be one mode's: `worker-name` and `account-subdomain` for a Worker, or `project-name` alone for a Pages project. A call moving to Workers mode drops `project-name`: see [Moving from Pages to Workers](#moving-from-pages-to-workers).

**`platform is workers, and this call gives project-name`, `platform is pages, and this call gives …`, or `platform is […], not workers or pages`.** `platform` must name the mode the names give, or be left out. The error says which names to change, or which value to set.

**`Cloudflare Pages is preview-cloudflare's legacy mode`, in a notice.** The call gives `project-name`, so it deploys to a Pages project, as before. It is a notice, not a failure: see [Moving from Pages to Workers](#moving-from-pages-to-workers) when you are ready to move.

**`npm ci of the pinned wrangler failed — see the npm output above (it needs registry.npmjs.org)`.** The runner cannot reach the npm registry, or npm is missing.

**`wrangler installed but does not run — see the output above`.** Usually a Node older than 22.19. Set up Node 24 before this action.

**`A deploy needs cloudflare-api-token, cloudflare-account-id and build-dir, and this run has no …`.** The step does not pass them, or the repository has no such secret, which then reads as empty. A run that deploys nothing, such as a fork's pull request, is not checked. A placeholder's step needs none of the three: give it `placeholder: 'true'`.

**`cloudflare-api-token is not used with placeholder: 'true'`, or `cloudflare-account-id`, in a warning.** Take it out of the placeholder's step, so that its job holds no deploy secret. The comment is posted either way.

**`worker-name […] is not a valid workers.dev hostname label` or `account-subdomain […] is not a workers.dev subdomain`.** `worker-name` is the Worker's name as the dashboard shows it, and `account-subdomain` the part of its URL between the first `.` and `.workers.dev`.

**`… is too long for this preview` or `dispatch-alias […] is too long for this Worker`.** Cloudflare serves a preview at `<alias>-<worker-name>`, which must fit in 63 characters: use a shorter `dispatch-alias`, or a Worker with a shorter name.

**`wrangler versions upload failed (exit …) — see the Upload Output group above`.** wrangler's own message is in that group.

- An authentication or permission error: the token cannot edit this Worker, has expired, or belongs to another account than `CLOUDFLARE_ACCOUNT_ID`.
- `You cannot upload a new version of a Worker that does not yet exist`: `worker-name` must match the Worker's name exactly, in the account that `CLOUDFLARE_ACCOUNT_ID` names. Create the Worker first, as in [step 2](#setting-up-a-cloudflare-worker).

**`wrangler uploaded the version, but Cloudflare named no preview URL for it`.** The Worker's preview URLs are off, so the alias does not serve the new version. Turn them on, in the Worker's **Settings** under **Domains & Routes**, and run the job again.

**`Cloudflare serves this preview at […], not at …, which the inputs give`.** `account-subdomain` is wrong: the URL in the brackets is the right one, and its part before `.workers.dev`, after the Worker's name, is the account subdomain. The placeholder's links use the same input, so they were wrong too.

**`wrangler wrote no record of the upload`, in a warning.** The upload succeeded, but the pinned wrangler wrote no `version-upload` record of it, which would mean it has changed what it writes. `deploy-url` is then built from the inputs unchecked, and `deployment-url` is empty. It is a bug in the action: report it at [QuantEcon/actions](https://github.com/QuantEcon/actions/issues), with the warning and the Upload Output group.

**The preview URL answers 404.** A new alias can take a few seconds to appear; if the 404 lasts, check that `build-dir` holds an `index.html`. Before a pull request's first deploy, the placeholder's links answer 404 too. A page the site does not have answers 404 with the site's `404.html`, by design, or, for a site with none, such as any mystmd site, with a plain 404.

**`Resource not accessible by integration`, when commenting.** The job lacks `pull-requests: write`.

**The comment lists no changed lectures, lists one the pull request did not change, or a link leads to a missing page.** See [preview-netlify's troubleshooting](preview-netlify.md#troubleshooting): the preview actions detect and link lectures the same way.

**The comment still says "Cloudflare Workers Preview Building…", or "Cloudflare Preview Building…" in Pages mode.** See [preview-netlify's troubleshooting](preview-netlify.md#troubleshooting).

**A pull request has two Cloudflare comments.** One is from each mode: the call moved from Pages to Workers while the pull request was open. The Pages one stays as it was. See [Moving from Pages to Workers](#moving-from-pages-to-workers).

**`No Cloudflare Workers preview deployed: …`, or `No Cloudflare preview deployed: …`, in a notice, or `dispatch-alias […] must be dispatch- followed by …`.** See [preview-netlify's troubleshooting](preview-netlify.md#troubleshooting): the preview actions decide whether to deploy the same way.

**A dispatched or scheduled run deployed, but posted no comment.** Expected: there is no pull request to comment on. The URL is in `deploy-url`, and in a notice on the run's summary page.

**`platform must be a single line`, `worker-name must be a single line`, `account-subdomain must be a single line`, `project-name must be a single line`, `build-dir must be a single line` or `lectures-dir must be a single line`.** Each is one value, and a line break would end the line that prints it, and the runner reads a next line that starts with `::` as a workflow command. So the action fails before it has done anything. A YAML block scalar (`|`), or an expression whose value spans lines, puts one there: write the value on one line. See [Security](../security.md#what-the-actions-themselves-do).

## Legacy: Cloudflare Pages

Pages mode is how this action previewed before Workers mode, and it deploys as it did then. Every call that gives `project-name` is in Pages mode, and `platform: pages` marks one as legacy explicitly. Each run prints a notice that Pages is the legacy mode. New repositories set up a Worker instead, and a repository on Pages can move when it is ready: see [Moving from Pages to Workers](#moving-from-pages-to-workers).

### Setting up Cloudflare Pages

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

A call in Pages mode gives `project-name` where Workers mode gives `worker-name` and `account-subdomain`, in the deploy's step and the placeholder's alike:

```yaml
- uses: quantecon/actions/preview-cloudflare@v0
  with:
    cloudflare-api-token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
    project-name: my-lectures
    build-dir: _build/html
```

Its comments are headed `## ☁️ Cloudflare Preview Ready!`, and the placeholder's `## ⏳ Cloudflare Preview Building…`.

### How Pages mode deploys

Steps 1 to 5 and 8 of [Behaviour](#behaviour) are the same in both modes. In Pages mode, the deploy and its URLs are:

1. **The deploy:**

   ```text
   wrangler pages deploy <build-dir> --project-name <project-name> --branch <branch> --commit-hash <commit> --commit-message "<run> (<short commit>)"
   ```

   `<branch>` is `pr-<number>` or `dispatch-alias`, as the decision gave. `<commit>` is the pull request's head commit, or the commit a dispatched or scheduled run is on, and `<short commit>` is its first 7 characters. `<run>` is `PR #<number>`, or the event and branch, such as `workflow_dispatch on main`. The token and the account ID reach the CLI through the environment. A branch other than the project's production branch makes the deployment a preview, so the production site is untouched. wrangler's output is in the "Deployment Output" log group.
2. **The URLs.** wrangler appends a record of the deploy to the file the step names in `WRANGLER_OUTPUT_FILE_PATH`, and the URLs come from that record's `pages-deploy-detailed` line, not from wrangler's log. `deployment-url` is the line's `url`, `https://<hash>.<address>`, where `<address>` is the `pages.dev` address the project is served at. `deploy-url` is built from it, not read: `https://<branch>.<address>` is the alias Cloudflare gives the newest deployment of the branch, and wrangler names the alias only when it sees the deploy finish, while it always names the deployment. Both kinds of branch are already in the form Cloudflare uses for an alias, lowercase letters, digits and dashes, so the alias is the branch name unchanged. The `url` must be `https://<hash>.<name>.pages.dev`, where each of `<hash>` and `<name>` is lowercase letters, digits and dashes. When the record has none of that form, the step warns, builds `deploy-url` on `<project-name>.pages.dev`, and leaves `deployment-url` empty. When `<address>` is not `<project-name>.pages.dev`, a notice says so. Outside a pull request, the preview's URL also goes in a notice, on the run's summary page.
3. **With `placeholder: 'true'`,** the preview URL is `https://pr-<number>.<project-name>.pages.dev`: with no deployment to take an address from, it uses the project's name. That is the URL step 2 builds for a project served at its own name. For one served at another address, the deploy's comment has the right links when it replaces this one.
4. **A missing page.** Pages serves a site's `404.html`, with a 404 status, for a path the site does not have. A site with no `404.html` gets its `index.html` instead, with a 200, for every such path.

### Troubleshooting Pages mode

**`wrangler pages deploy failed (exit …) — see the Deployment Output group above`.** wrangler's own message is in that group.

- An authentication error: the token lacks **Cloudflare Pages**, **Edit**, has expired, or belongs to another account than `CLOUDFLARE_ACCOUNT_ID`.
- `The Pages project "…" does not exist.`: `project-name` must match the project's name exactly, in the account that `CLOUDFLARE_ACCOUNT_ID` names. The action never creates a project.

**The preview URL answers 404, or shows another site.** A new alias can take a few seconds to appear; if the 404 lasts, check that `build-dir` holds an `index.html`. A placeholder's links are on `<project-name>.pages.dev`, which is the wrong host for a project served at another address, until the deploy's comment replaces them: see the notice below. The deploy's URLs are on the address the deployment is served at, unless the deploy warned that wrangler's record gave none.

**`wrangler's record of the deploy gives no deployment URL of the form https://<hash>.<name>.pages.dev …`, in a warning.** The deploy succeeded, but wrangler's record of it names no URL of the form the step expects, which would mean the pinned wrangler has changed what it writes. `deploy-url` is then built on `<project-name>.pages.dev`, right only for a project served at its own name, and `deployment-url` is empty. It is a bug in the action: report it at [QuantEcon/actions](https://github.com/QuantEcon/actions/issues), with the warning and the Deployment Output group.

**`Cloudflare serves the project … at …, not ….pages.dev`, in a notice.** Cloudflare serves the project at a `pages.dev` address other than its name. The deploy's URLs use that address, so they are right. A placeholder's comment links to `<project-name>.pages.dev` until the deploy's comment replaces it. For the placeholder's links to be right too, deploy to a project served at its own name.

**The comment has no "This deployment" line.** wrangler's record of the deploy named no per-deployment URL, so `deployment-url` is empty, and the deploy warned as above. The placeholder's comment never has one.

**A page the site does not have shows the home page.** The site has no `404.html`, so Pages serves `index.html` for every path it lacks: add a `404.html` to the build, or move to Workers mode, which answers such a path with a 404.
