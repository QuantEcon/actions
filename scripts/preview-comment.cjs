// The pull request comment that preview-netlify, preview-cloudflare and
// preview-workers post, in one place for all three (#153, #145): the
// pending one a placeholder posts as soon as a pull request is pushed, and
// the ready one the deploy puts in its place. Each action finds this file
// from $GITHUB_ACTION_PATH in a bash step and loads it from its
// actions/github-script step:
//
//   await require(process.env.PREVIEW_COMMENT_SCRIPT).run({ github, context, core });
//
// scripts/detect-changed-lectures.sh runs it with node as well, for the
// changed lectures a toc-file names (#336), so the deploy and the placeholder
// list them with one toc reader (at the end of this file).
//
// Everything about the deploy reaches it through that step's env, never
// through the script body: file paths and URLs come from the pull request, and
// interpolating them into a script would let them run as code.
'use strict';

const fs = require('node:fs');
const path = require('node:path');

// One entry per provider, named by the step's PROVIDER. The headings are the
// comment's first visible line, after a deploy and before one, and the key
// names its hidden marker, so no provider's heading may begin with another's.
// previewUrl is where the deploy will put the alias (pr-<number>) of the site
// (Netlify's site name, Cloudflare's project name, or <worker>.<subdomain> for
// a Worker), which the placeholder links to before there is a deploy to ask;
// for both Cloudflare actions it is the URL the deploy step builds too.
const PROVIDERS = {
  netlify: {
    heading: '## 📖 Netlify Preview Ready!',
    pendingHeading: '## ⏳ Netlify Preview Building…',
    previewUrl: (alias, site) => `https://${alias}--${site}.netlify.app`,
  },
  cloudflare: {
    heading: '## ☁️ Cloudflare Preview Ready!',
    pendingHeading: '## ⏳ Cloudflare Preview Building…',
    previewUrl: (alias, site) => `https://${alias}.${site}.pages.dev`,
  },
  workers: {
    heading: '## ☁️ Cloudflare Workers Preview Ready!',
    pendingHeading: '## ⏳ Cloudflare Workers Preview Building…',
    previewUrl: (alias, site) => `https://${alias}-${site}.workers.dev`,
  },
};

// The step's PREVIEW_STATE: `ready` after a deploy, the default, or `pending`
// for the placeholder, before one.
const STATES = ['ready', 'pending'];

// The author of every comment posted with a job's GITHUB_TOKEN, the only token
// the actions comment with.
const BOT_LOGIN = 'github-actions[bot]';

// The step's COMMENT_KEY, the action's comment-key input (#336): empty, or
// lowercase words joined by single dashes, at most 28 characters, as the
// action's input check has already required. It goes into the marker, an
// HTML comment, so nothing else is let through.
const KEY_PATTERN = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const KEY_MAX = 28;

// The step's ENGINE, the action's engine input (#402): what builds the site,
// named and valued as build-lectures' engine input, since that decides where
// each page is served. jb1, Jupyter Book 1, serves a page at <page>.html, and
// mystmd at the slug it gives the page, as <slug>/. Empty is jb1, as it is
// for build-lectures.
const ENGINES = ['jb1', 'mystmd'];

// What the path of a file in lectures-dir starts with, in git's and the
// API's paths: `<lectures-dir>/`, or nothing for `.`, the repository root,
// since those paths have no `./`.
function dirPrefix(lecturesDir) {
  return lecturesDir === '.' ? '' : `${lecturesDir}/`;
}

// The comment's first line. GitHub does not render it, and the action finds
// its comment again by it. A comment-key makes it the key's own, so several
// previews on one provider each keep a comment on the pull request.
function marker(provider, key = '') {
  return key ? `<!-- quantecon-preview:${provider}:${key} -->` : `<!-- quantecon-preview:${provider} -->`;
}

// The provider's two headings, with the comment-key after each.
function headings(provider, key = '') {
  const { heading, pendingHeading } = PROVIDERS[provider];
  const suffix = key ? ` (${key})` : '';
  return { heading: heading + suffix, pendingHeading: pendingHeading + suffix };
}

function commitLink({ owner, repo, commitSha }) {
  return `https://github.com/${owner}/${repo}/commit/${commitSha}`;
}

// jb1's links to the changed lectures, each `[name](url)`: the page at
// <page>.html.
function jb1Links({ deployUrl, changedFiles, changedPages, lecturesDir, tocFile, stripLecturesDir }) {
  let pages = [];
  if (tocFile && lecturesDir) {
    // The toc's pages, which change detection matched to the files.
    pages = changedPages.split('\n').map(p => p.trim()).filter(p => p);
  } else if (changedFiles && changedFiles.trim() && lecturesDir) {
    pages = changedFiles.split('\n').map(f => f.trim()).filter(f => f).map(cleanFile => {
      // Determine URL path based on _toc.yml location
      // If _toc.yml is in lectures-dir, strip the dir (JB builds relative to it)
      // If _toc.yml is at root, keep the dir (JB preserves structure)
      if (stripLecturesDir) {
        const prefix = dirPrefix(lecturesDir);
        return (cleanFile.startsWith(prefix) ? cleanFile.slice(prefix.length) : cleanFile).replace('.md', '');
      }
      return cleanFile.replace('.md', '');
    });
  }
  return pages.map(filePath => ({
    name: filePath.split('/').pop(),  // Just filename for display
    url: `${deployUrl}/${filePath}.html`,
  }));
}

// mystmd's links to the changed lectures: each file's name, linked at its
// page's slug as <slug>/, the folder mystmd writes the page's index.html in.
// With toc-file, change detection has worked each slug out from the toc, as
// changedPages, beside its file in changedFiles, and has listed neither file
// nor page for a page with no slug, so the two pair line for line. Without
// one, the slug is the file name's alone, which mystmd gives a page unless
// the site sets folders: true or another page's name gives the same slug
// first. Then a file whose name gives no slug, which mystmd writes no page
// for, is not linked; nor is one whose name gives `index`, which mystmd keeps
// for the toc's first page, served at the site's root, which the preview URL
// opens, as jb1 leaves out intro.md, and which it numbers on any other page.
function mystmdLinks({ deployUrl, changedFiles, changedPages, lecturesDir, tocFile }) {
  if (!lecturesDir) return [];
  const lines = text => (text || '').split('\n').map(l => l.trim()).filter(l => l);
  const name = file => path.posix.basename(file).replace(/\.md$/, '');
  const files = lines(changedFiles);
  const pairs = tocFile
    ? lines(changedPages).map((url, i) => [files[i], url])
    : files.map(f => [f, slugToUrl(createSlug(name(f)))]).filter(([, url]) => url && url !== 'index');
  return pairs.map(([file, url]) => ({ name: file === undefined ? url.split('/').pop() : name(file), url: `${deployUrl}/${url}/` }));
}

// The comment's body: the marker, then the comment. A ready one is exactly as
// the actions rendered it before the marker was added. A pending one has the
// pending heading, and says what its links show until the deploy. A
// comment-key is in the marker and both headings, and with toc-file each link
// is a page the toc names, from changedPages. The engine decides each link.
function render({ provider, engine = 'jb1', commentKey = '', pending = false, deployUrl, deploymentUrl, changedFiles, changedPages = '', lecturesDir, tocFile = '', stripLecturesDir, commitSha, owner, repo, workflow, runId }) {
  const shortSha = commitSha.substring(0, 7);
  const commitUrl = commitLink({ owner, repo, commitSha });
  const { heading, pendingHeading } = headings(provider, commentKey);

  let comment = `${marker(provider, commentKey)}\n`;
  comment += `${pending ? pendingHeading : heading}\n\n`;
  comment += `**Preview URL:** ${deployUrl}\n\n`;
  comment += `**Commit:** [\`${shortSha}\`](${commitUrl})\n\n`;
  if (pending) {
    comment += `This commit is still building. Until its deploy finishes, these links show the last push that was deployed, or nothing if none has been yet. This comment is updated then; if the build fails, the workflow run below says why.\n\n`;
  }

  // Add direct links to changed lecture pages
  const links = (engine === 'mystmd' ? mystmdLinks : jb1Links)({ deployUrl, changedFiles, changedPages, lecturesDir, tocFile, stripLecturesDir });
  if (links.length > 0) {
    comment += `### 📚 Changed Lectures\n\n`;
    for (const { name, url } of links) {
      comment += `- [${name}](${url})\n`;
    }
    comment += '\n';
  }

  // Add build info
  comment += `---\n`;
  comment += `<details><summary>Build Info</summary>\n\n`;
  comment += `- **Workflow:** [${workflow}](https://github.com/${owner}/${repo}/actions/runs/${runId})\n`;
  // Cloudflare's preview URL above is the branch alias, which follows the
  // newest deployment. Name the immutable one here too, so a reviewer who
  // needs to look at exactly this commit still has a link that will not move
  // under them when the next push lands.
  if (deploymentUrl) {
    comment += `- **This deployment:** ${deploymentUrl} (pinned to \`${shortSha}\`; the URL above always tracks the latest push)\n`;
  }
  comment += `</details>\n`;
  return comment;
}

// The action's own comments on the pull request, oldest first. All of its
// comments are read, not only the first page of 30, and only the bot's count:
// a person's comment that quotes the heading or the marker is never edited
// (finding M2 of the 2026-10-06 review). Its own starts with the marker, or,
// from before the marker was added, with the heading; a bot comment that has
// either further down, quoted by another workflow, is not taken. With a
// comment-key only the key's marker counts: a comment with the heading alone
// predates keys, so it is the unkeyed preview's. The marker is matched whole,
// so neither form, nor one key and a longer one (dp, dp-2), takes the other's.
async function findComments({ github, owner, repo, issueNumber, provider, key = '' }) {
  const comments = await github.paginate(github.rest.issues.listComments, {
    owner,
    repo,
    issue_number: issueNumber,
    per_page: 100,
  });
  const { heading } = PROVIDERS[provider];
  return comments.filter(c =>
    c.user && c.user.login === BOT_LOGIN && typeof c.body === 'string'
    && (c.body.startsWith(marker(provider, key)) || (!key && c.body.startsWith(heading))));
}

// A _toc.yml's pages, for toc-file (#336): every `file:` entry, one to a
// line as Jupyter Book's tocs have them, with its quotes, a trailing `.md`
// and a trailing comment taken off. The `root:` page is left out, as
// <lectures-dir>/intro.md is without a toc. A line that is commented out is
// not read, nor is a `glob:` or `url:` entry, nor YAML's one-line `[...]`
// and `{...}` forms. It is not a YAML parser: the placeholder runs in
// actions/github-script, which has none, and the deploy's change detection
// runs this same function, so the two read a toc alike. Their lists can still
// differ where the files they start from do: git quotes a path with a
// character outside ASCII, such as café.md, and change detection then drops
// it, while the API's list keeps it, with or without a toc. `files` is every
// `file:` entry, in order, none left out, for readMystJbToc.
function readToc(text) {
  let root = '';
  const files = [];
  for (const line of text.split(/\r?\n/)) {
    const m = line.match(/^\s*(?:-\s+)?(root|file)\s*:\s*(.*)$/);
    if (!m) continue;
    let value = m[2].replace(/\s+#.*$/, '').trim();
    const quoted = value.match(/^(['"])(.*)\1$/);
    if (quoted) value = quoted[2];
    value = value.replace(/\.md$/, '');
    if (!value) continue;
    if (m[1] === 'root') root = value;
    else files.push(value);
  }
  return { root, pages: [...new Set(files)].filter(p => p !== root), files };
}

// A _toc.yml's table of contents as mystmd 1.13.0 reads one, for toc-file
// with engine: mystmd (#402): mystmd reads the site's _toc.yml when its
// myst.yml has no project.toc. The entries are its `root:` page and then
// every `file:` entry, read as readToc reads them, and the root page keeps
// its own slug, which mystLinks counts, where a myst.yml's first page has
// `index`. Null with no `root:`. `folders` is off: the setting is in the
// site's myst.yml, which is not read with a _toc.yml.
function readMystJbToc(text) {
  const { root, files } = readToc(text);
  return root ? { entries: [root, ...files], folders: false, rootSlug: true } : null;
}

// A myst.yml's table of contents, for toc-file with engine: mystmd (#402):
// every `file:` entry under `project:`'s `toc:`, in order, its children's
// included, with what readToc takes off a value but its `.md`, and whether
// the site sets `folders`, as mystmd 1.13.0 reads it: on when `site:`'s
// `options:` has a `folders:`, or `site:` has one directly, which mystmd
// moves into its options, whose value is not one that JavaScript takes for
// false. mystmd tests `!!options.folders`, so `yes`, `1` and a quoted
// `'false'` turn folders on, and only false, null, zero, NaN or an empty
// string leave them off; see yamlTruthy. Null when there is no project.toc.
// It reads the YAML block form a line at a time, by indentation, as readToc
// does and for the same reason: so a `file:` under `downloads:`, say, is not
// taken for a page. Not read, as in readToc: a `pattern:` or `url:` entry, a
// line commented out, the one-line `[...]` and `{...}` forms, a value's tag
// or anchor, and a toc or option that a myst.yml takes from another by
// `extends:`.
function readMystToc(text) {
  const lines = text.split(/\r?\n/)
    .map(line => ({ indent: line.match(/^ */)[0].length, text: line.trim() }))
    .filter(l => l.text && !l.text.startsWith('#'));
  // In lines[from, to), the key `key` at the indent of lines[from], with its
  // value on the line and the lines after it that belong to it: those
  // indented further, and a list's `-` items at the key's own indent.
  const find = (from, to, key) => {
    if (from >= to) return null;
    const indent = lines[from].indent;
    for (let i = from; i < to; i++) {
      if (lines[i].indent !== indent) continue;
      const m = lines[i].text.match(/^([^\s:#'"][^:#]*?)\s*:(?:\s+(.*))?$/);
      if (!m || m[1] !== key) continue;
      let end = i + 1;
      while (end < to && (lines[end].indent > indent || (lines[end].indent === indent && /^-(\s|$)/.test(lines[end].text)))) end++;
      return { value: (m[2] || '').replace(/\s+#.*$/, '').trim(), from: i + 1, to: end };
    }
    return null;
  };
  const project = find(0, lines.length, 'project');
  const toc = project && find(project.from, project.to, 'toc');
  if (!toc) return null;
  const entries = [];
  for (const { text: line } of lines.slice(toc.from, toc.to)) {
    const m = line.match(/^(?:-\s+)?file\s*:\s*(.*)$/);
    if (!m) continue;
    let value = m[1].replace(/\s+#.*$/, '').trim();
    const quoted = value.match(/^(['"])(.*)\1$/);
    if (quoted) value = quoted[2];
    if (value) entries.push(value);
  }
  const site = find(0, lines.length, 'site');
  const options = site && find(site.from, site.to, 'options');
  const folders = [options && find(options.from, options.to, 'folders'), site && find(site.from, site.to, 'folders')];
  return { entries, folders: folders.some(yamlTruthy) };
}

// Whether a key that readMystToc's find found has a value JavaScript takes
// for true, as js-yaml 4, which mystmd 1.13.0 reads its config with, gives
// it: false for none at all; for an empty value, unless a block mapping or
// list follows it, which is null; for a quoted empty string; and for YAML's
// null, false, a zero, as an integer (0, -0, 00, 0x0, 0o0, 0b0) or a float
// (0.0, .0, 0e5), and .nan. Anything else is true: another number, any
// other word, such as `yes`, `on` or `no`, and any quoted text, `'false'`
// among them.
function yamlTruthy(key) {
  if (!key) return false;
  const { value } = key;
  if (!value) return key.to > key.from;
  const quoted = value.match(/^(['"])(.*)\1$/);
  if (quoted) return quoted[2] !== '';
  return !/^(~|null|Null|NULL|false|False|FALSE|[-+]?(0b0+|0o0+|0x0+)|[-+]?0+(\.0*)?([eE][-+]?[0-9]+)?|\.0+([eE][-+]?[0-9]+)?|\.(nan|NaN|NAN))$/.test(value);
}

// mystmd's slug for a page, as mystmd 1.13.0 works it out (#402): myst-cli's
// createSlug, fileInfo and slugToUrl, which build-mystmd checks against the
// pages a real build writes. From the file's name, without its extension:
// a leading number such as `01_` is taken off, unless the name starts with a
// year or five digits; `&` becomes `and`; the name is lower-cased; each run
// of characters other than a-z, 0-9 and `-` becomes one `-`, with none left
// at either end; and the slug is cut at 50 characters.
function createSlug(name) {
  let s = name;
  if (!/^[12][0-9]{3}/.test(s) && !/^[0-9]{5}/.test(s)) s = s.replace(/^[0-9_.-]+/, '') || s;
  s = `¶${s.replace(/&/g, '¶and¶')}`.toLowerCase().replace(/[^a-z0-9-]+/g, '¶').slice(1).replace(/¶/g, '-');
  s = s.replace(/-+/g, '-');
  if (s.startsWith('-')) s = s.slice(1);
  if (s.endsWith('-')) s = s.slice(0, -1);
  return s.slice(0, 50);
}

// A page's place in the site, from its slug: a folder's own page, `.index`,
// is the folder, and each `.` a `/`.
function slugToUrl(slug) {
  return slug.replace(/\.index$/, '').replace(/\./g, '/');
}

// Each page a myst.yml's toc names, other than its first, the site's index,
// and its link: the path the page is served at, from its slug. A slug is the
// file name's, and with `folders: true` each folder's slug before it, joined
// by `.`, except for a file outside the toc's folder. A slug already given,
// to a page before it in the toc or `index` to the first, gets `-1`, then
// `-2`. With `rootSlug`, for a _toc.yml, the first page has its own slug in
// place of `index`, and is counted as the others are, so a later `index.md`
// is `index`, and a later `intro.md` after a root `intro` is `intro-1`; the
// first page is still the site's index, served at its root, with no link. A
// folder's own page, `<folder>/index.md`, has the slug
// `<folder>.index`, numbered on `<folder>`. The counts are a plain object, as
// mystmd's are. Every page is taken to exist, as mystmd's build needs. A page
// whose slug is empty, from a name with none of a-z and 0-9, is counted as
// mystmd counts it, and has no link, since mystmd writes no page for it.
// Nor, with folders, has a page whose slug has an empty part, from such a
// folder's name or its own: mystmd 1.13.0 writes no page of its own there.
// With its file's part empty, `part/___.md`, the page's link would be its
// folder, which serves the folder's own page, and with no such page the
// build fails; with a folder's part empty, `___/a.md` or `part/___/a.md`,
// the build fails. build-mystmd builds `part/___.md`.
function mystLinks({ entries, folders, rootSlug = false }) {
  const key = entry => path.posix.normalize(entry).replace(/\.md$/, '');
  const counts = rootSlug ? {} : { index: 1 };
  const links = new Map();
  for (const entry of rootSlug ? entries : entries.slice(1)) {
    const file = path.posix.normalize(entry);
    const base = path.posix.basename(file);
    const ext = ['.md', '.ipynb', '.tex', '.myst.json'].find(e => base.endsWith(e));
    let slug = createSlug(ext ? base.slice(0, -ext.length) : base);
    const dir = path.posix.dirname(file);
    const parts = dir === '.' ? [] : dir.split('/');
    if (folders && !parts.includes('..')) slug = [...parts.map(createSlug), slug].join('.');
    const folderIndex = slug.endsWith('.index');
    const counted = folderIndex ? slug.slice(0, -'.index'.length) : slug;
    if (counts[counted]) {
      counts[counted] += 1;
      slug = `${counted}-${counts[counted] - 1}${folderIndex ? '.index' : ''}`;
    } else {
      counts[counted] = 1;
    }
    if (!slug.split('.').includes('') && key(entry) !== key(entries[0]) && !links.has(key(entry))) links.set(key(entry), slugToUrl(slug));
  }
  return links;
}

// The changed files that are pages of toc-file's toc, each with its page,
// which is also its link. A `.md` in the toc's own folder is the page at its
// path there, as for a book built from that folder, or a site's own pages
// kept beside its toc; any other `.md` in lecturesDir is the page at its path
// in lecturesDir, as for a site built from a pool of lectures. Each is listed
// when the toc names its page. So a toc at the repository root reads
// lectures/a.md as the page lectures/a, never as a. With engine: mystmd the
// toc is a myst.yml's project.toc or, without one, a _toc.yml, read as
// mystmd reads it, and a file's page is its place in the site, from
// mystLinks. `problem` is set, and nothing is listed, when the toc names no
// page.
function tocSelect(files, { lecturesDir, tocFile, text, engine = 'jb1' }) {
  // Each page the toc names, and its link.
  let links;
  if (engine === 'mystmd') {
    const toc = readMystToc(text) || readMystJbToc(text);
    if (!toc) {
      return { found: [], problem: `toc-file ${tocFile} has neither a project.toc nor a _toc.yml's root:, which engine: mystmd reads the pages from, so no changed lectures are listed` };
    }
    links = mystLinks(toc);
  } else {
    links = new Map(readToc(text).pages.map(p => [p, p]));
  }
  if (links.size === 0) {
    return { found: [], problem: `toc-file ${tocFile} names no page, so no changed lectures are listed` };
  }
  const tocDir = path.posix.dirname(tocFile);
  const tocPrefix = tocDir === '.' ? '' : `${tocDir}/`;
  const found = [];
  for (const file of files) {
    if (!file.endsWith('.md')) continue;
    let prefix;
    if (file.startsWith(tocPrefix)) prefix = tocPrefix;
    else if (file.startsWith(dirPrefix(lecturesDir))) prefix = dirPrefix(lecturesDir);
    else continue;
    const page = file.slice(prefix.length, -'.md'.length);
    if (links.has(page)) found.push({ file, page: links.get(page) });
  }
  return { found };
}

// The lectures a pull request added or modified, for the placeholder, which
// has no checkout: from the REST API's list of the pull request's files, which
// compares from the merge base as scripts/detect-changed-lectures.sh does, and
// by that script's rules. A renamed lecture counts as added, under its new
// path; a removed one is not listed; nor is <lectures-dir>/intro.md, nor a
// path whose first part under lectures-dir starts with `_`, such as
// <lectures-dir>/_static/notes.md. Only that first part counts, as in the
// script: <lectures-dir>/sub/_draft.md is listed. lectures-dir `.` is the
// repository root, where every `.md` counts by these rules. `strip` says whether
// _toc.yml is in lectures-dir at the pull request's head, as the script's
// strip-lectures-dir does; with engine: mystmd it is not looked for, since a
// mystmd page's link does not depend on it. With toc-file, the toc is read at
// the head instead, and the files it names are listed by tocSelect, with
// their pages, as the script lists them. A failure is a warning, with no
// lectures listed, since the links are worth less than the comment.
async function changedLectures({ github, core, owner, repo, pullNumber, commitSha, lecturesDir, tocFile = '', engine = 'jb1' }) {
  const none = { files: [], pages: [], strip: false };
  if (!lecturesDir) return none;
  let listed;
  try {
    listed = await github.paginate(github.rest.pulls.listFiles, { owner, repo, pull_number: pullNumber, per_page: 100 });
  } catch (e) {
    core.warning(`Could not list the pull request's files, so no changed lectures are listed: ${e.message}`);
    return none;
  }
  // "Responses include a maximum of 3000 files."
  if (listed.length >= 3000) {
    core.warning("The pull request's file list reached the API's 3,000-file cap, so some changed lectures may not be listed");
  }
  const changed = listed
    .filter(f => ['added', 'modified', 'renamed', 'copied', 'changed'].includes(f.status))
    .map(f => f.filename)
    .sort();
  if (tocFile) {
    let text;
    try {
      const { data } = await github.rest.repos.getContent({ owner, repo, path: tocFile, ref: commitSha });
      if (Array.isArray(data) || data.type !== 'file' || data.encoding !== 'base64') {
        throw new Error('the API did not return it as a file');
      }
      text = Buffer.from(data.content, 'base64').toString('utf8');
    } catch (e) {
      core.warning(`Could not read toc-file ${tocFile} at the pull request's head, so no changed lectures are listed: ${e.message}`);
      return none;
    }
    const { found, problem } = tocSelect(changed, { lecturesDir, tocFile, text, engine });
    if (problem) {
      core.warning(problem);
      return none;
    }
    for (const f of found) core.info(`✓ Changed: ${f.file}`);
    return { files: found.map(f => f.file), pages: found.map(f => f.page), strip: false };
  }
  const prefix = dirPrefix(lecturesDir);
  const files = changed
    .filter(f => f.startsWith(prefix) && f.endsWith('.md')
      && !f.startsWith(`${prefix}_`) && f !== `${prefix}intro.md`);
  if (engine === 'mystmd') {
    for (const f of files) core.info(`✓ Changed: ${f}`);
    return { files, pages: [], strip: false };
  }
  let strip;
  try {
    await github.rest.repos.getContent({ owner, repo, path: `${prefix}_toc.yml`, ref: commitSha });
    strip = true;
  } catch (e) {
    if (e.status !== 404) {
      core.warning(`Could not look for ${prefix}_toc.yml, so no changed lectures are listed: ${e.message}`);
      return none;
    }
    strip = false;
  }
  for (const f of files) core.info(`✓ Changed: ${f}`);
  return { files, pages: [], strip };
}

// Whether a comment is already the deploy's for this commit, which the
// placeholder must not put back to pending: a re-run of its job alone would
// otherwise do that after the deploy.
function isReadyFor(comment, { provider, key = '', owner, repo, commitSha }) {
  const { heading } = headings(provider, key);
  const ready = comment.body.startsWith(`${marker(provider, key)}\n${heading}\n`) || (!key && comment.body.startsWith(heading));
  return ready && comment.body.includes(`(${commitLink({ owner, repo, commitSha })})`);
}

async function run({ github, context, core }) {
  const env = process.env;
  const provider = env.PROVIDER || '';
  if (!Object.hasOwn(PROVIDERS, provider)) {
    throw new Error(`preview-comment: PROVIDER is [${provider}], not one of: ${Object.keys(PROVIDERS).join(', ')}`);
  }
  const state = env.PREVIEW_STATE || 'ready';
  if (!STATES.includes(state)) {
    throw new Error(`preview-comment: PREVIEW_STATE is [${state}], not one of: ${STATES.join(', ')}`);
  }
  const commentKey = env.COMMENT_KEY || '';
  if (commentKey && !(KEY_PATTERN.test(commentKey) && commentKey.length <= KEY_MAX)) {
    throw new Error(`preview-comment: COMMENT_KEY is [${commentKey}], not lowercase letters and digits in words joined by single dashes, at most ${KEY_MAX} characters`);
  }
  const engine = env.ENGINE || 'jb1';
  if (!ENGINES.includes(engine)) {
    throw new Error(`preview-comment: ENGINE is [${engine}], not one of: ${ENGINES.join(', ')}`);
  }
  const pending = state === 'pending';
  const { owner, repo } = context.repo;
  const issueNumber = context.issue.number;
  const commitSha = env.COMMIT_SHA || '';
  const lecturesDir = env.LECTURES_DIR || '';
  // lectures-dir: '' turns change detection off, toc-file with it.
  const tocFile = lecturesDir ? env.TOC_FILE || '' : '';

  // The deploy hands over its URL and what its change detection found in the
  // checkout. The placeholder has neither a deploy nor a checkout, so it
  // builds the URL and asks the API.
  let deployUrl = env.DEPLOY_URL || '';
  let changedFiles = env.CHANGED_FILES || '';
  let changedPages = env.CHANGED_PAGES || '';
  let stripLecturesDir = env.STRIP_LECTURES_DIR === 'true';
  if (pending) {
    const alias = env.PREVIEW_ALIAS || '';
    const site = env.PREVIEW_SITE || '';
    if (!alias || !site) {
      throw new Error(`preview-comment: a pending comment needs PREVIEW_ALIAS and PREVIEW_SITE, got [${alias}] and [${site}]`);
    }
    deployUrl = PROVIDERS[provider].previewUrl(alias, site);
    const found = await changedLectures({ github, core, owner, repo, pullNumber: issueNumber, commitSha, lecturesDir, tocFile, engine });
    changedFiles = found.files.join('\n');
    changedPages = found.pages.join('\n');
    stripLecturesDir = found.strip;
  }

  const body = render({
    provider,
    engine,
    commentKey,
    pending,
    deployUrl,
    deploymentUrl: pending ? '' : env.DEPLOYMENT_URL || '',
    changedFiles,
    changedPages,
    lecturesDir,
    tocFile,
    stripLecturesDir,
    commitSha,
    owner,
    repo,
    workflow: context.workflow,
    runId: context.runId,
  });

  const mine = await findComments({ github, owner, repo, issueNumber, provider, key: commentKey });
  const newest = mine[mine.length - 1];
  if (pending && newest && isReadyFor(newest, { provider, key: commentKey, owner, repo, commitSha })) {
    core.info(`Comment ${newest.id} already has this commit's deployed preview, so it is left as it is`);
    return;
  }
  if (mine.length === 0) {
    await github.rest.issues.createComment({ owner, repo, issue_number: issueNumber, body });
    core.info('Created new comment');
    return;
  }
  // There is more than one where an earlier version missed its comment and
  // posted another. The newest is nearest the end of the conversation, so it
  // is the one kept current.
  const existing = mine[mine.length - 1];
  await github.rest.issues.updateComment({ owner, repo, comment_id: existing.id, body });
  core.info(`Updated existing comment ${existing.id}`);
  if (mine.length > 1) {
    core.info(`Found ${mine.length} of this action's comments on the pull request; updated only the newest`);
  }
}

module.exports = {
  PROVIDERS, STATES, ENGINES, BOT_LOGIN, marker, headings, render, findComments,
  readToc, readMystToc, readMystJbToc, createSlug, slugToUrl, mystLinks, tocSelect, changedLectures, run,
};

// For scripts/detect-changed-lectures.sh, which has the checkout but no
// JavaScript of its own, so that the deploy's list comes from tocSelect too:
//
//   node preview-comment.cjs toc-select < files
//
// with TOC_FILE, LECTURES_DIR and ENGINE in the environment, and the pull
// request's added and modified files on stdin, one to a line. It reads the
// toc from the working directory, which is the checkout, and prints each file
// the toc names and its page, separated by a tab: with engine: mystmd, the
// page's place in the site. A toc it cannot read, or one that names no page,
// exits 2 with the warning on stderr; an ENGINE that is not one exits 1.
function tocSelectCommand() {
  const tocFile = process.env.TOC_FILE || '';
  const lecturesDir = process.env.LECTURES_DIR || '';
  const engine = process.env.ENGINE || 'jb1';
  if (!ENGINES.includes(engine)) {
    console.error(`ENGINE is [${engine}], not one of: ${ENGINES.join(', ')}`);
    return 1;
  }
  let text;
  try {
    text = fs.readFileSync(tocFile, 'utf8');
  } catch (e) {
    console.error(`Could not read toc-file ${tocFile} in the checkout, so no changed lectures are listed: ${e.message}`);
    return 2;
  }
  const files = fs.readFileSync(0, 'utf8').split('\n').filter(f => f);
  const { found, problem } = tocSelect(files, { lecturesDir, tocFile, text, engine });
  if (problem) {
    console.error(problem);
    return 2;
  }
  for (const f of found) process.stdout.write(`${f.file}\t${f.page}\n`);
  return 0;
}

if (require.main === module) {
  if (process.argv[2] === 'toc-select') {
    process.exitCode = tocSelectCommand();
  } else {
    console.error('usage: node preview-comment.cjs toc-select < files');
    process.exitCode = 64;
  }
}
