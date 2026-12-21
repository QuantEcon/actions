# preview-netlify

> This describes `main`. For the version you pin, open the manual at that tag. Changes not yet released are under `[Unreleased]` in the [CHANGELOG](https://github.com/QuantEcon/actions/blob/main/CHANGELOG.md).

Deploys a pull request's built site to a Netlify site as a preview, under the alias `pr-<number>`, so the preview's URL, `https://pr-<number>--<site>.netlify.app`, stays the same for every push to the pull request. It then posts one comment on the pull request, and updates it on each later push, with:

- the preview URL and the commit it shows;
- under "Changed Lectures", a link to the page of each lecture that differs between the pull request and its base branch;
- under "Build Info", a link to the workflow run.

With `placeholder: 'true'`, in a job of its own, it deploys nothing and posts that comment within seconds of a push instead, before the build has finished, and the deploy's comment later replaces it: see [Before the build](#before-the-build).

It deploys on `pull_request` events, and skips pull requests from forks and from Dependabot, whose runs get no secrets. With `dispatch-alias` set, it also deploys a `workflow_dispatch` or `schedule` run's build, under that alias and with no comment: see [Outside a pull request](#outside-a-pull-request). On any other event it deploys nothing, and says why in a notice. Its `deployed` output tells the workflow which happened. The Netlify site's production deploy is never touched.

Netlify's dashboard calls a site a *project*. The action's input and secret keep the word *site*: `netlify-site-id` and `NETLIFY_SITE_ID` take the project's ID.

## When to use it

Use it in a job of its own that deploys a pull request's build, as [`ci.yml`](https://github.com/QuantEcon/actions/blob/main/templates/ci.yml) does: the build job runs [`build-lectures`](build-lectures.md) and uploads the site as an artifact, and the deploy job downloads it and runs this action. Building runs notebook code, which can reach anything the job holds, so only the deploy job should hold the Netlify token: see [A build job and a deploy job](#a-build-job-and-a-deploy-job). The action also works as a step after `build-lectures` in the same job, as it always has.

- **Not to publish the site.** [`publish-gh-pages`](publish-gh-pages.md) publishes to GitHub Pages, and [`deploy-cloudflare`](deploy-cloudflare.md) publishes a site that only members may see.
- **Or on Cloudflare.** [`preview-cloudflare`](preview-cloudflare.md) does the same on a Cloudflare Worker, or on a Cloudflare Pages project, its legacy mode. The table below compares them.
- **To check the preview outside a pull request**, from a scheduled or dispatched run, set `dispatch-alias`: see [Outside a pull request](#outside-a-pull-request).

### Netlify or Cloudflare?

| | `preview-netlify` | `preview-cloudflare`, Workers mode | `preview-cloudflare`, Pages mode (legacy) |
|---|---|---|---|
| Deploys to | a Netlify site | a Cloudflare Worker, as a new version that production never serves | a Cloudflare Pages project, on a preview branch |
| Preview URL | `https://pr-<number>--<site>.netlify.app` | `https://pr-<number>-<worker-name>.<account-subdomain>.workers.dev` | `https://pr-<number>.<project-name>.pages.dev` |
| A URL for each push | not reported, though Netlify keeps one for each deploy | yes, in `deployment-url` and in the comment | yes, in `deployment-url` and in the comment |
| A page the site does not have | Netlify's 404, or the site's `404.html` | the site's `404.html`, with a 404 | the site's `404.html`, with a 404; with none, the home page |
| Repository secrets | `NETLIFY_AUTH_TOKEN`, `NETLIFY_SITE_ID` | `CLOUDFLARE_WORKERS_TOKEN`, for that one Worker, and `CLOUDFLARE_ACCOUNT_ID` | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` |
| Other inputs it needs | none, and `netlify-site-name` for a placeholder | `worker-name`, `account-subdomain` | `project-name` |
| CLI, installed each run | `netlify-cli`, which needs Node 22.13 or later | `wrangler`, which needs Node 22.19 or later | `wrangler`, which needs Node 22.19 or later |
| In `ci.yml` | the `deploy` job's preview step | a commented alternative | a commented alternative, marked legacy |

Each deploys the files `build-lectures` built, with no build on the provider's side, and none needs the provider to be linked to the repository. A new Cloudflare preview uses Workers mode; Pages mode is for a repository that previews on Pages already. For what each provider's plans allow, see its pricing page.

## Requirements

- **Runner.** Any, with `bash`, `git`, `python3` and `npm`, as GitHub-hosted runners and the QuantEcon images have. The job must be able to reach `registry.npmjs.org`: `netlify-cli` is installed each run from the lockfile beside the action.
- **Node.** 22.13 or later, which the pinned `netlify-cli` needs. The QuantEcon images carry Node 24. On a standard runner, set it up before this action with `actions/setup-node`; see [On a standard runner](#on-a-standard-runner).
- **Permissions.** `pull-requests: write`, for the comment. The job also needs `contents: read` for `actions/checkout`. A run outside a pull request posts no comment, so it needs only `contents: read`. A placeholder's job needs the same two, and no checkout: `pull-requests: write` for the comment and the pull request's changed files, and `contents: read` to look for `_toc.yml`, or to read `toc-file`.
- **Secrets.** `NETLIFY_AUTH_TOKEN` and `NETLIFY_SITE_ID`, from [Setting up Netlify](#setting-up-netlify). A placeholder needs neither, only the site's name.
- **Files in your repository.** None beyond the built site. The comment's lecture links compare the pull request's head with the commit where it branched off its base branch. A checkout with `fetch-depth: 0` has that commit, and nothing is fetched. From a shallow checkout, such as `actions/checkout`'s default of one commit, the action fetches history until it finds it, up to 1,024 commits behind the pull request's base and head: see [Behaviour](#behaviour). That fetch uses whatever credentials `actions/checkout` left in the checkout, and with `persist-credentials: false`, as `ci.yml` sets, it has none. A public repository needs none. A private repository checks out with `fetch-depth: 0`, so that nothing is fetched.
- **Setup outside GitHub.** A Netlify project, once: see [Setting up Netlify](#setting-up-netlify).

## Setting up Netlify

1. **Create a project that Netlify does not build.** In Netlify, add a new project with **Deploy manually**, and drop any folder on it as a placeholder. Such a project has no link to the repository, so Netlify neither builds your pull requests nor comments on them: this action deploys and comments instead.
2. **Create a personal access token**, under **User settings**, **Applications**, **Personal access tokens**. Give it a name that says what it is for, such as `github-actions`, and copy it when it is shown: Netlify shows it only once.
3. **Find the project ID**, under the project's configuration, **General**, in its details. It is a UUID, such as `a1b2c3d4-e5f6-…`.
4. **Add both as repository secrets**, under the repository's **Settings**, **Secrets and variables**, **Actions**:

   | Secret | Value |
   |---|---|
   | `NETLIFY_AUTH_TOKEN` | the token from step 2 |
   | `NETLIFY_SITE_ID` | the project ID from step 3 |

A project that is already linked to the repository builds each pull request itself, and comments on it, beside this action. What to do depends on the project:

| The Netlify project | Do this |
|---|---|
| New | Create it with **Deploy manually**, as above. |
| Linked to the repository | Unlink it. This is the usual choice. |
| Linked, and you want to keep Netlify's own builds | Turn off only its pull-request comments. |

All three settings are in the project's configuration:

- **Unlink the repository**, under **Build & deploy**, **Continuous deployment**. The project keeps serving, but Netlify no longer builds or comments.
- **Turn off Netlify's pull-request comments**, under **Notifications**: remove its GitHub commit and pull-request comments.
- **Turn off deploy previews** as well, if Netlify should not build pull requests at all: under **Build & deploy**, **Continuous deployment**, **Branches and deploy contexts**, set **Deploy Previews** to **None**.

## Inputs

<!-- BEGIN GENERATED: inputs. scripts/generate-docs.py writes this from preview-netlify/action.yml: edit that, not this. -->

| Input | Required | Default | Description |
|---|---|---|---|
| `netlify-auth-token` | no | `''` | A Netlify personal access token, from a repository secret such as `secrets.NETLIFY_AUTH_TOKEN`. It reaches `netlify-cli` through the environment, never on its command line. Required for a deploy: a run that would deploy without it fails before anything is installed. Leave it out with `placeholder: 'true'`. |
| `netlify-site-id` | no | `''` | The ID of the Netlify site to deploy to, from a repository secret such as `secrets.NETLIFY_SITE_ID`. Required for a deploy, as `netlify-auth-token` is. Leave it out with `placeholder: 'true'`. |
| `build-dir` | no | `''` | The directory that holds the built site, such as `_build/html`, which `build-lectures` gives in its `build-path` output. Required for a deploy, as `netlify-auth-token` is. |
| `lectures-dir` | no | `lectures` | The directory of lecture `.md` files that change detection looks in, as a path from the repository root such as `lectures`, with no `./` or trailing slash: each lecture the pull request added or modified gets a link in the comment, and is listed in `changed-files`. `.` is the repository root, where every `.md` counts by the same rules, a `README.md` and any under `.github/` among them, so a site whose pages are there is best given a `toc-file` too. Empty turns change detection off, and the comment gives only the preview URL. |
| `engine` | no | `jb1` | What builds the site, with `build-lectures`' values, so pass both actions the same one. It decides each changed lecture's link in the comment: `jb1`, the default, Jupyter Book 1, links the page as `<page>.html`; `mystmd` links it at the slug mystmd gives the page, as `<slug>/`, and reads `toc-file` as mystmd reads the site's `myst.yml`, or its `_toc.yml`. Without `toc-file`, a mystmd slug is the file name's alone, which is not the page's when the site sets `folders: true`, or when an earlier page's name gives the same slug: name the site's `myst.yml` in `toc-file` for those. A page whose slug is empty, from a name with none of `a-z` and `0-9`, gets no link, since mystmd writes no page for it; nor, without `toc-file`, does a file whose name gives `index`, which mystmd keeps for the site's first page, at its root. Without `toc-file` the action cannot tell which page is first, so a first page named other than `intro.md` or `index.md`, such as `about.md`, gets a link at its slug, where mystmd serves nothing: give such a site a `toc-file`. Empty means `jb1`. Any other value fails the job, on every event. |
| `toc-file` | no | `''` | A Jupyter Book `_toc.yml`, or with `engine: mystmd` the site's `myst.yml`, whose `project.toc` is read, or for a site whose `myst.yml` has none, its `_toc.yml`, read as mystmd reads one, as a path from the repository root such as `sites/dp/_toc.yml`, for a site built from some of the lectures in `lectures-dir`. A changed `.md` is then listed only when the toc names it, as `<lectures-dir>/<page>.md`, or as `<page>.md` in the toc's own folder for a page of the site's own, and its link is `<page>.html`, or with `mystmd` the page's slug. The toc's `root:` page, or a `myst.yml` toc's first, is not listed. The toc is read one `file:` entry to a line: by the deploy from the checkout, which on a pull request is GitHub's merge commit unless the checkout asks for another ref, and by `placeholder: 'true'` at the pull request's head. When it is missing or names no page, the action warns and lists no lectures. A value with a line break, a leading `/`, or a `.`, `..` or empty part fails the job. Empty, the default, lists the lectures in `lectures-dir` by its own rules. Not used with `lectures-dir: ''`. |
| `comment-key` | no | `''` | Gives this preview a pull request comment of its own, for a repository that previews several sites on Netlify, such as one per site in a matrix. The key goes after the comment's heading, as `(dp)`, and in its hidden marker, and the action then finds and updates only the comment with that key. Lowercase letters and digits in words joined by single dashes, at most 28 characters; any other value fails the job, on every event. Empty, the default, is the comment with no key, which a keyed preview never touches. The key does not change where the preview is deployed: each site needs a Netlify site of its own. |
| `dispatch-alias` | no | `''` | Deploys on `workflow_dispatch` and `schedule` events too, to this alias, such as `dispatch-canary`, at `https://<alias>--<site>.netlify.app`. It must start with `dispatch-`, which keeps it clear of every pull request's `pr-<number>`, and be lowercase letters and digits in words joined by single dashes, at most 28 characters in all. Any other value fails the job, on every event. Such a run has no comment and no changed lectures, and a pull request ignores the input. Empty, the default, deploys on `pull_request` only. |
| `placeholder` | no | `false` | `'true'` posts the pull request's preview comment at once, before there is a build to deploy, and deploys nothing. The comment has the preview's URL and links to the lectures the pull request changes, all built from its number and `netlify-site-name`, and says that they show the last deployed push until this one's deploy finishes; the deploy's comment then replaces it. It needs no checkout and no secret, so it runs in a job of its own, with no `needs:`. It posts only where a deploy would run, so not for a pull request from a fork or by Dependabot, nor on any other event. Any value but `'true'` or `'false'` fails the job. |
| `netlify-site-name` | no | `''` | The Netlify site's name, as in `<name>.netlify.app`, from which `placeholder: 'true'` builds the preview URL, `https://pr-<number>--<name>.netlify.app`. Required with `placeholder: 'true'`, where it must be lowercase letters, digits and dashes, or the job fails; not used otherwise. |

<!-- END GENERATED -->

## Outputs

<!-- BEGIN GENERATED: outputs. scripts/generate-docs.py writes this from preview-netlify/action.yml: edit that, not this. -->

| Output | Description |
|---|---|
| `deployed` | `'true'` when this run deployed a preview, so that `deploy-url` is set, and `'false'` when it did not: then a notice or a warning in the log says why, or `placeholder` is `'true'`. A scheduled or dispatched check should assert `deployed == 'true'`, or it passes without testing the deploy. |
| `deploy-url` | The preview's URL, `https://pr-<number>--<site>.netlify.app`, the same for every push to the pull request, or `https://<dispatch-alias>--<site>.netlify.app` on a `workflow_dispatch` or `schedule` run. Empty when nothing was deployed. |
| `changed-files` | The lecture files under `lectures-dir` that the pull request added or modified, one path per line, compared from the commit where it branched off. When a shallow checkout's history does not reach that commit within 1,024 commits, the comparison starts from the base branch's tip instead, with a warning, so a lecture changed only on the base branch is listed too. When git fails, the action warns and lists none. With `toc-file`, the files its toc names, which can include pages in the toc's folder. Empty when there are none, with `lectures-dir: ''`, on an event other than `pull_request`, for a pull request from a fork or by Dependabot, and with `placeholder: 'true'`. |

<!-- END GENERATED -->

## Examples

### A build job and a deploy job

A pull request's build in a container, and its deploy as a preview from a second job, which is the only one that holds the token. Building the lectures runs notebook cells, packages installed at build time and network fetches, and code that runs earlier in a job can reach what the job's later steps are given. So the build job has no secrets and only read access, and the deploy job runs no notebook or repository code. It checks out the repository only for the comment's links to changed lectures. Neither job leaves its token in git's config for later steps (`persist-credentials: false`). `upload-artifact` leaves out files whose names start with a dot unless told otherwise, so `include-hidden-files` makes the deploy publish every file the build wrote.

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
      - uses: quantecon/actions/preview-netlify@v0
        with:
          netlify-auth-token: ${{ secrets.NETLIFY_AUTH_TOKEN }}
          netlify-site-id: ${{ secrets.NETLIFY_SITE_ID }}
          build-dir: _build/html
```

The deploy job is skipped when the build fails. A branch rule that requires the deploy to pass must therefore require `build` as well, because GitHub counts a skipped required check as passed.

### On a standard runner

The deploy job above runs on a standard runner, so it sets up Node before the action. Any job on a standard runner does the same:

```yaml
- uses: actions/setup-node@v7
  with:
    node-version: '24'
- uses: quantecon/actions/preview-netlify@v0
  with:
    netlify-auth-token: ${{ secrets.NETLIFY_AUTH_TOKEN }}
    netlify-site-id: ${{ secrets.NETLIFY_SITE_ID }}
    build-dir: _build/html
```

### Before the build

A job with `placeholder: 'true'` posts the preview comment within seconds of a push, before the build has finished, so a reviewer has the preview's URL and the changed lectures' links at once. Add it beside the jobs in [A build job and a deploy job](#a-build-job-and-a-deploy-job):

```yaml
  placeholder:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write
    steps:
      - uses: quantecon/actions/preview-netlify@v0
        with:
          placeholder: 'true'
          netlify-site-name: my-lecture-site
```

It has no `needs:`, so it starts at once, and no checkout, container or secret. It builds the URL from the pull request's number and `netlify-site-name`, the site's name as in `<name>.netlify.app`, and asks the API for the pull request's changed files. Its comment is headed `## ⏳ Netlify Preview Building…`, and says that until this push's deploy finishes, the links show the last push that was deployed, or nothing on the pull request's first push. The deploy job's comment then replaces it in place, so the pull request keeps one preview comment. When the build fails, the deploy job is skipped and the comment stays pending, with a link to the workflow run that failed.

### Several sites on one pull request

A repository that builds several sites from one folder of lectures, each site with its own `_toc.yml`, previews each site in a comment of its own. Each site deploys to a Netlify site of its own, and its preview step sets two more inputs:

- `comment-key`, the site's name. It goes after the comment's heading, as `## 📖 Netlify Preview Ready! (dp)`, and in its hidden marker, and the action finds and updates only the comment with its key. So the sites' comments never replace each other, nor a comment with no key.
- `toc-file`, the site's `_toc.yml`. The comment then lists a changed lecture only when that toc names it, and links it at the site's root, as `<page>.html`. A page of the site's own kept beside its toc, such as `sites/dp/status.md` for the toc's `status`, is listed too.

Start from [A build job and a deploy job](#a-build-job-and-a-deploy-job), with a matrix over the sites in both jobs, and each site's build uploaded as `html-<site>`. The deploy job's matrix and last two steps are:

```yaml
strategy:
  fail-fast: false
  matrix:
    site: [dp, jax]
steps:
  - uses: actions/download-artifact@v8
    with:
      name: html-${{ matrix.site }}
      path: _build/html
  - uses: quantecon/actions/preview-netlify@v0
    with:
      netlify-auth-token: ${{ secrets.NETLIFY_AUTH_TOKEN }}
      netlify-site-id: ${{ secrets[format('NETLIFY_SITE_ID_{0}', matrix.site)] }}
      build-dir: _build/html
      toc-file: sites/${{ matrix.site }}/_toc.yml
      comment-key: ${{ matrix.site }}
```

A placeholder job takes the same two inputs, in a matrix of its own, so that each site's pending comment is the one its deploy replaces. [Behaviour](#behaviour) says how the toc is read. Adding `comment-key` to a workflow whose open pull requests already have a comment with no key leaves that comment as it last was, and the keyed comment is posted beside it.

### A site built with mystmd

A site that `build-lectures` builds with `engine: mystmd` gives its preview step the same `engine`, so that each changed lecture links to the page mystmd made for it. mystmd serves a page at a slug made from its file name, such as `mccall_model.md` at `/mccall-model/`, where Jupyter Book 1 serves `mccall_model.html`. In the deploy job of [A build job and a deploy job](#a-build-job-and-a-deploy-job), for a site whose `myst.yml` is in `lectures`:

```yaml
- uses: quantecon/actions/preview-netlify@v0
  with:
    netlify-auth-token: ${{ secrets.NETLIFY_AUTH_TOKEN }}
    netlify-site-id: ${{ secrets.NETLIFY_SITE_ID }}
    build-dir: _build/html
    engine: mystmd
    toc-file: lectures/myst.yml
```

A placeholder job takes the same two inputs. `toc-file` is optional. Without it, the lectures are listed by `lectures-dir`'s rules, and each slug is worked out from the file's name alone, which is the page's slug unless the site sets `folders: true`, or an earlier page in its toc has a name that gives the same slug. A file whose name gives the slug `index`, such as `index.md`, then gets no link: mystmd keeps `index` for its toc's first page, which it serves at the site's root and the preview URL opens, and numbers any other page that gives it. Without the toc the action cannot tell which page is first, beyond leaving out `<lectures-dir>/intro.md` as `lectures-dir`'s rules do, so a site whose first page has another name, such as `about.md`, gets a link to `/about/`, where mystmd serves nothing: give it a `toc-file`. With it, the comment lists only the changed lectures that the `myst.yml`'s `project.toc` names, and works out each slug from the toc, as mystmd does. A site whose `myst.yml` has no `project.toc` has its pages in a `_toc.yml` beside it, which mystmd reads in its place: give that as `toc-file`. [Behaviour](#behaviour) gives the rule.

### Outside a pull request

A scheduled or dispatched run deploys only with `dispatch-alias` set, here to `https://dispatch-canary--<site>.netlify.app`, which each run replaces. Check `deployed`: a run that deployed nothing still passes.

Start from the workflow in [A build job and a deploy job](#a-build-job-and-a-deploy-job), and change three things. It runs on a schedule or by hand, in place of `pull_request`:

```yaml
on:
  schedule:
    - cron: '0 6 * * 1'
  workflow_dispatch:
```

The deploy job needs only `contents: read`, since there is no pull request to comment on. Its last steps are:

```yaml
- uses: quantecon/actions/preview-netlify@v0
  id: preview
  with:
    netlify-auth-token: ${{ secrets.NETLIFY_AUTH_TOKEN }}
    netlify-site-id: ${{ secrets.NETLIFY_SITE_ID }}
    build-dir: _build/html
    dispatch-alias: dispatch-canary
- name: Fail unless the preview was deployed
  if: steps.preview.outputs.deployed != 'true'
  run: |
    echo "::error::no preview was deployed"
    exit 1
```

### In the templates

[`ci.yml`](https://github.com/QuantEcon/actions/blob/main/templates/ci.yml) builds each pull request in its `build` job and deploys it with this action from its `deploy` job, as in [A build job and a deploy job](#a-build-job-and-a-deploy-job), with `preview-cloudflare` as a commented alternative. Its `placeholder` job posts the comment before the build, as in [Before the build](#before-the-build).

## Behaviour

1. **Whether to deploy.** The action decides first, and every later step follows the decision:

   | The run | Deploys to | Changed lectures and comment |
   |---|---|---|
   | `pull_request`, from this repository | `pr-<number>`, whatever `dispatch-alias` says | yes |
   | `workflow_dispatch` or `schedule`, with `dispatch-alias` set | `dispatch-alias` | no |
   | `pull_request` from a fork; any run by Dependabot | nothing | no |
   | `workflow_dispatch` or `schedule` without `dispatch-alias` | nothing | no |
   | any other event, such as `push` or `pull_request_target` | nothing | no |

   A run that deploys nothing stops here: it installs nothing, sets `deployed` to `'false'`, passes, and says why in a notice, such as `No Netlify preview deployed: pull requests from forks get no secrets.` On `pull_request_target` the message is a warning, because of [Security](#security). A `dispatch-alias` that breaks the input's rules fails the job, on every event.
2. **Changed lectures.** On a `pull_request` event with `lectures-dir` set, the action compares the pull request's head with the commit where it branched off its base branch, the merge base, as `git diff <base>...<head>` does. It lists each `.md` file under `lectures-dir` that was added or modified between them, except `<lectures-dir>/intro.md` and files whose path within `lectures-dir` starts with `_`. A renamed lecture counts as added; a deleted one is not listed. A lecture changed only on the base branch, after the pull request branched off, is not listed.
   - A shallow checkout may not have the merge base. The action then fetches the history behind the pull request's base and head, 64 commits behind each and then twice as many each time, until it finds the merge base. If it has not found it 1,024 commits behind each, or cannot fetch more, it logs a warning and compares from the tip of the base branch instead, so a lecture changed only on the base branch is listed too. A checkout that has the merge base, such as one with `fetch-depth: 0`, fetches nothing.
   - If git cannot read the checkout, fetch the two commits, or compare them, the action logs a warning with git's own message, lists no lectures, and goes on to deploy.
   - `lectures-dir` is matched against paths from the repository root, as git writes them: give it as `lectures`, not `./lectures` or `lectures/`, which match nothing. `.` is the repository root: every `.md` in the repository then counts by the same rules, except `intro.md` at the root and files whose path starts with `_`, so a changed `README.md`, or a `.md` under `.github/` such as a pull request template, is listed too, and a site whose pages are at the root is best given a `toc-file`.
   - With `toc-file`, the toc decides in place of the rules above. An added or modified `.md` is listed when the toc names its page: a file in the toc's own folder is `<page>.md` there, and any other file in `lectures-dir` is `<lectures-dir>/<page>.md`. So a toc at the repository root reads `lectures/a.md` as the page `lectures/a`. The toc's `root:` page is not listed, and a path starting with `_` counts like any other. The toc is read from the checkout, one `file:` entry to a line, as Jupyter Book writes them; quotes around a page, a `.md` after it and a trailing comment are taken off. A `glob:` or `url:` entry, YAML's one-line `[...]` and `{...}` forms, and a line commented out are not read. Only changed files are listed, so a lecture the pull request adds to the toc without changing it gets no link. A toc that is not in the checkout, or names no page, is a warning, and no lectures are listed; one that names none of the changed files lists none, with no warning. The toc is read with the comment's script, run by `node`.
   - With `engine: mystmd`, `toc-file` is the file mystmd reads the site's pages from. That is the site's `myst.yml`, whose pages are the `file:` entries in its `project:`'s `toc:`, children's included, read in the same way; the toc's first page is the site's index, and is not listed, as a `_toc.yml`'s `root:` page is not. A `pattern:` entry is not read, nor a toc that the `myst.yml` takes from another with `extends:`. Or, for a site whose `myst.yml` has no `project.toc`, it is the site's `_toc.yml`, which mystmd reads only then, read as above, with its `root:` page as the site's index. The `myst.yml` is not read then, so the links take `folders` to be off. A `toc-file` with neither a `project.toc` nor a `root:` is a warning, and no lectures are listed.
3. **The CLI.** The `netlify-cli` version pinned in the action's [`package.json`](https://github.com/QuantEcon/actions/blob/main/preview-netlify/package.json) is installed with `npm ci`, into a temporary directory, and its `netlify` command is added to the `PATH` of the job's later steps.
4. **The deploy:**

   ```text
   netlify deploy --no-build --dir <build-dir> --alias <alias> --message "<run> (<short commit>)" --json
   ```

   `<alias>` is `pr-<number>` or `dispatch-alias`, as step 1 decided. `<run>` is `PR #<number>`, or the event and branch, such as `workflow_dispatch on main`. `<short commit>` is the first 7 characters of the pull request's head commit, or of the commit a dispatched or scheduled run is on. The token and the site ID reach the CLI through the environment. `--no-build` stops Netlify from running a build of its own, and without `--prod` the deploy is a preview, so the site's production deploy is untouched. Netlify's output is in the "Deployment Output" log group. Outside a pull request, the preview's URL also goes in a notice, on the run's summary page.
5. **The comment**, on a pull request only. The action reads all of the pull request's comments, and updates its own; if it has none, it posts a new one. Its own is a comment by `github-actions[bot]` that starts with the hidden line `<!-- quantecon-preview:netlify -->`, or with `## 📖 Netlify Preview Ready!`, as its comments did before that line was added. If there are several, it updates the newest. It never edits anyone else's comment, even one that quotes the preview's. Each changed lecture links to `<deploy-url>/<path>.html`. `<path>` is the file's path without `.md`, and also without the `lectures-dir/` in front when `_toc.yml` is in `lectures-dir`, because Jupyter Book then builds the pages relative to it. With `toc-file`, `<path>` is the page the toc names.

   With `engine: mystmd`, each changed lecture links to `<deploy-url>/<slug>/`, the folder mystmd writes the page's `index.html` in, under the file's name without `.md`. The action works the slug out as mystmd 1.13.0 does:
   - From the file's name without its extension, a leading number such as `01_` is taken off, unless the name starts with a year, such as `2024_`, or with five digits.
   - `&` becomes `and`, the name is lower-cased, and each run of characters other than `a` to `z`, `0` to `9` and `-` becomes one `-`, with none left at either end: `McCall_Model.md` is `mccall-model`, and `os.egm.md` is `os-egm`.
   - The slug is cut at 50 characters.
   - With `folders: true` in the `options:` of the `myst.yml`'s `site:`, each folder's slug comes first, as `<folder>/<name>`, and a folder's `index.md` is the folder itself. mystmd also reads a `folders:` written directly under `site:`, and takes any value but `false`, `null`, a zero or an empty one as on, `yes` and a quoted `'false'` among them; so does the action.
   - A slug that a page before it in the toc already has gets `-1`, then `-2`, and so on, in the toc's order. The toc's first page has `index`, so a later `index.md` is `index-1`. A `_toc.yml`'s `root:` page keeps its own slug instead, such as `intro`, so there a later `index.md` is `index`, and a later `intro.md` is `intro-1`.
   - A name with none of `a` to `z` and `0` to `9`, such as `___.md` or `日本語.md`, gives an empty slug, and mystmd writes no page for it, so it gets no link, and with `toc-file` its file is not listed either. An empty slug counts as one, so a second such page in the toc is `-1`. With `folders: true`, a page whose folder or own name gives an empty part, as in `___/a.md` or `part/___.md`, gets no link either, since mystmd 1.13.0 serves no page of its own for it: `part/___.md` would be at `part/`, which serves the folder's own page, and the build fails when there is none, as it does for `___/a.md`.

   Without `toc-file`, only the first three apply, and the last, since no toc or site option is read; a file whose slug is `index` gets no link either, since that slug is the toc's first page's, at the site's root. Nor can the first page be told from the others: when it is named other than `intro.md` or `index.md`, its link is at its slug, where mystmd serves nothing, since it serves the first page only at the site's root. A mystmd release whose rule differs would serve some pages elsewhere. The action harness builds a site with a page for each of these rules, a name with no slug among them, in a folder too, with mystmd 1.13.0, with and without `folders: true`, and from a `_toc.yml`, and checks every page is where the comment links it.

   With `comment-key`, both headings end with ` (<key>)`, and the hidden line is `<!-- quantecon-preview:netlify:<key> -->`. The action's own comment is then only one that starts with that line: a comment with the heading alone is from before the hidden line was added, so it belongs to the preview with no key.

   For a pull request that changes two lectures, the comment's Markdown is as follows. GitHub does not show its first line.

   ````markdown
   <!-- quantecon-preview:netlify -->
   ## 📖 Netlify Preview Ready!

   **Preview URL:** https://pr-5--<site>.netlify.app

   **Commit:** [`abc1234`](https://github.com/<owner>/<repository>/commit/<full commit>)

   ### 📚 Changed Lectures

   - [aiyagari](https://pr-5--<site>.netlify.app/aiyagari.html)
   - [mccall_model](https://pr-5--<site>.netlify.app/mccall_model.html)

   ---
   <details><summary>Build Info</summary>

   - **Workflow:** [<workflow>](https://github.com/<owner>/<repository>/actions/runs/<run id>)
   </details>
   ````
6. **With `placeholder: 'true'`**, step 1 decides as for a deploy, so a pull request from a fork or by Dependabot, or any event but `pull_request`, gets no comment. The action checks `netlify-site-name`, on any event, and then installs nothing and deploys nothing. On a pull request it posts the pending comment, found and updated as in step 5:
   - The preview URL is `https://pr-<number>--<netlify-site-name>.netlify.app`, where the deploy will put it.
   - The changed lectures come from the API's list of the pull request's files, which compares from the merge base as step 2 does, by step 2's rules: a renamed lecture is listed under its new path, a removed one is not, nor are `<lectures-dir>/intro.md` and paths within `lectures-dir` that start with `_`. Whether `_toc.yml` is in `lectures-dir` is read at the pull request's head. With `engine: mystmd`, `_toc.yml` is not looked for, since the links do not depend on it. With `toc-file`, the toc is read at the pull request's head instead, with step 2's toc rules, by the same reader. The API lists at most 3,000 files, and the action warns at that cap. If either call fails, the action warns, and the comment lists no lectures.
   - The heading is `## ⏳ Netlify Preview Building…`, and a sentence under the commit says what the links show until the deploy finishes. There is no "This deployment" line.
   - If the newest of the action's comments is already the deploy's for this commit, as after re-running only the placeholder's job, the action leaves it as it is.

To know whether a preview was deployed, check `deployed`. A scheduled or dispatched check should fail unless it is `'true'`, as in [Outside a pull request](#outside-a-pull-request): otherwise a run that deployed nothing, because `dispatch-alias` was left out, say, passes having tested nothing.

### What fails the job

- A `dispatch-alias` other than `dispatch-` followed by lowercase letters and digits in words joined by single dashes, at most 28 characters in all, on any event.
- A `placeholder` other than `'true'` or `'false'`, on any event; and with `placeholder: 'true'`, a `netlify-site-name` that is missing or is not lowercase letters, digits and dashes, on any event.
- A `comment-key` other than lowercase letters and digits in words joined by single dashes, at most 28 characters, on any event.
- A `toc-file` that starts with `/`, or has a `.`, `..` or empty part, on any event.
- An `engine` other than `jb1`, `mystmd` or empty, on any event.
- A run that would deploy, without `netlify-auth-token`, `netlify-site-id` or `build-dir`, before anything is installed.
- `npm ci` failing to install the pinned CLI, or the installed CLI failing to run.
- `netlify deploy` failing, or printing no deploy URL.
- The comment failing to post, for want of `pull-requests: write`.

## Security

Previews of pull requests from forks are not supported, and the action skips them. Do not run it from a `pull_request_target` workflow to get around that. A workflow triggered that way builds and runs the fork's notebooks with `NETLIFY_AUTH_TOKEN` and a write-scoped `GITHUB_TOKEN` within their reach, the pattern known as a "pwn request". It would not produce a preview either: the action never deploys on `pull_request_target`, whatever `dispatch-alias` says, and warns instead.

`dispatch-alias` does not widen who can deploy. A `workflow_dispatch` run needs write access to the repository, and a `schedule` run uses the workflow on the default branch, so either already has the repository's secrets.

## Troubleshooting

**`npm ci of the pinned netlify-cli failed — see the npm output above (it needs registry.npmjs.org)`.** The runner cannot reach the npm registry, or npm is missing.

**`netlify-cli installed but does not run — see the output above`.** Usually a Node older than 22.13. Set up Node 24 before this action.

**`A deploy needs netlify-auth-token, netlify-site-id and build-dir, and this run has no …`.** The step does not pass them, or the repository has no such secret, which then reads as empty. A run that deploys nothing, such as a fork's pull request, which gets no secrets, is not checked. A placeholder's step needs none of the three: give it `placeholder: 'true'`.

**`placeholder: 'true' needs netlify-site-name, …`.** Give the site's name, as in `<name>.netlify.app`, in lowercase letters, digits and dashes: the name, not the ID. It is the project's name in Netlify's dashboard.

**`netlify-auth-token is not used with placeholder: 'true'`, or `netlify-site-id`, in a warning.** Take it out of the placeholder's step, so that its job holds no deploy secret. The comment is posted either way.

**`netlify deploy failed (exit …) — see the Deployment Output group above`.** Netlify's own message is in that group:

- An authorisation error: the token is wrong, revoked or expired.
- A project that cannot be found: `NETLIFY_SITE_ID` is wrong.

Check also that `build-dir` exists.

**`no deploy URL in netlify's --json output — see the raw output above`.** The deploy ran, but its output had no `deploy_url`, so the action cannot comment. The raw output is printed above the error. It usually means a new `netlify-cli` changed its output: please report it as an issue in this repository.

**`Resource not accessible by integration`, when commenting.** The job lacks `pull-requests: write`.

**The comment lists no changed lectures.** Check, in this order:

- The pull request adds or modifies no lecture that is listed: see [Behaviour](#behaviour) for the files it skips, `<lectures-dir>/intro.md` and paths within `lectures-dir` that start with `_`.
- `lectures-dir` names the wrong directory, or is written as `./lectures` or `lectures/`: give it as `lectures`, or as `.` for pages at the repository root.
- git cannot read the checkout, and the log has the warning `git cannot read the checkout, so no changed lectures are listed`, followed by git's message, such as `detected dubious ownership`. That happens in a container job whose image does not trust every directory; both QuantEcon images do. `build-lectures` makes git trust the checkout for the rest of the job, so run this action after it, or trust the workspace yourself with `git config --global --add safe.directory "$GITHUB_WORKSPACE"`.
- git cannot fetch the pull request's commits, and the log has the warning `Could not fetch the pull request's base and head commits`, followed by git's message. The action fetches with the credentials `actions/checkout` leaves in the checkout, so a shallow checkout of a private repository made with `persist-credentials: false`, as `ci.yml`'s is, cannot fetch. Check out with `fetch-depth: 0` instead, and nothing needs fetching.

**The comment lists a lecture the pull request did not change.** The log has the warning `Found no merge base within 1024 commits of the pull request's base and head`. The checkout is shallow, and the pull request branched off its base branch too long ago for the action to find where, so it compared from the base branch's tip: see [Behaviour](#behaviour). Update the pull request's branch from its base branch, or check out with `fetch-depth: 0`. With the warning `The pull request's base and head share no history`, the two have no commit in common.

**A lecture link leads to a missing page.** With `engine: jb1`, the default, the links assume Jupyter Book 1's layout: pages relative to `lectures-dir` when `_toc.yml` is inside it, and relative to the repository root when it is not. A site built with mystmd needs `engine: mystmd`. With `engine: mystmd` and no `toc-file`, a page that mystmd put in its folder, or numbered, is at another slug, and the site's first page, when it is named other than `intro.md` or `index.md`, is only at the site's root: give the site's `myst.yml` as `toc-file`. See [Behaviour](#behaviour) for the rule.

**A changed lecture has no link, with `engine: mystmd`.** Its name gives an empty slug, from none of `a` to `z` and `0` to `9`, and mystmd writes no page for it. Or, without `toc-file`, its name gives the slug `index`, as `index.md` does: mystmd serves the toc's first page at the site's root, which the preview URL opens, and numbers any other `index`. Give the site's `myst.yml` as `toc-file` to link an `index.md` that is not the first page.

**`engine must be jb1 or mystmd (or empty, for jb1), got …`.** Give the value `build-lectures` builds the site with, in lower case: `jb1` or `mystmd`. `myst` is the markup, not the engine. The job fails on this on every event, so that a typo shows on the next pull request.

**`toc-file … has neither a project.toc nor a _toc.yml's root:, which engine: mystmd reads the pages from`, in a warning.** With `engine: mystmd`, `toc-file` names the file mystmd reads the site's pages from: its `myst.yml`, whose `project:` has a `toc:`, or, for a site whose `myst.yml` has none, its `_toc.yml`, which has a `root:`. The comment is posted with no lectures listed.

**The comment still says "Netlify Preview Building…".** The deploy has not finished, or the build failed and the deploy job was skipped: the workflow run linked under Build Info says which. The next push's deploy replaces the comment.

**The placeholder's links answer 404.** Before a pull request's first deploy, its alias does not exist yet. If the deploy's comment then gives a different preview URL from the placeholder's, `netlify-site-name` is not the site's name: the deploy's URL is Netlify's own.

**Two comments on each pull request, one of them from Netlify.** The Netlify project is linked to the repository: see the end of [Setting up Netlify](#setting-up-netlify).

**A pull request from a fork got no preview.** Expected: its runs get no secrets, so the action skips them. See [Security](#security).

**`No Netlify preview deployed: …`, in a notice.** The run deployed nothing by design, and the rest of the message says why: see the table in [Behaviour](#behaviour). For a scheduled or dispatched run, set `dispatch-alias`.

**`dispatch-alias […] must be dispatch- followed by lowercase letters and digits …`.** Give a short lowercase name that starts with `dispatch-`, such as `dispatch-canary`: not `canary`, `dispatch_canary` or `Dispatch-Canary`. The job fails on this even on a pull request, which does not use the input, so that a typo shows before the first scheduled run.

**A dispatched or scheduled run deployed, but posted no comment.** Expected: there is no pull request to comment on. The URL is in `deploy-url`, and in a notice on the run's summary page.

**`build-dir must be a single line` or `lectures-dir must be a single line`.** Each is one value, and a line break would end the line that prints it, and the runner reads a next line that starts with `::` as a workflow command. So the action fails in its first step, before it has done anything. A YAML block scalar (`|`), or an expression whose value spans lines, puts one there: write the value on one line. See [Security](../security.md#what-the-actions-themselves-do).
