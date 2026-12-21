#!/usr/bin/env bash
#
# Detect the lecture .md files a pull request added or modified.
# Shared by the preview-netlify, preview-cloudflare and preview-workers actions
# so the change detection (and its filtering rules) live in one place.
#
# Inputs (environment variables):
#   LECTURES_DIR  - directory holding lecture .md files (e.g. "lectures"), or
#                   "." for the repository root
#   TOC_FILE      - optional: a _toc.yml whose pages are the lectures (#336),
#                   or with ENGINE=mystmd a myst.yml (#402)
#   ENGINE        - optional: jb1, the default, or mystmd, what builds the
#                   site, as the action's engine input
#   BASE_SHA      - PR base commit SHA (the tip of the base branch)
#   HEAD_SHA      - PR head commit SHA
#
# Outputs (appended to $GITHUB_OUTPUT):
#   changed-files       - newline-separated list of changed lecture files
#   changed-pages       - with TOC_FILE, each file's page in the toc, in the
#                         same order, which the comment links to: with
#                         ENGINE=mystmd, the page's place in the site
#   strip-lectures-dir  - "true" if _toc.yml lives inside LECTURES_DIR, with
#                         ENGINE=jb1 and no TOC_FILE
#
# With TOC_FILE, the toc decides which added or modified .md files are
# lectures, not the path rules below: scripts/preview-comment.cjs reads it,
# run with node, as the placeholder's comment reads it through the API, so
# the two read a toc alike. Their lists differ only where the files they start
# from do: git quotes a path with a character outside ASCII, which the path
# checks below then drop, while the API's list keeps it, with or without a toc. Node
# is on the PATH wherever a deploy can run, since each preview action installs
# its CLI with npm.
#
# The comparison is BASE...HEAD, from the merge base, so a lecture changed on
# the base branch after the pull request branched off is not listed (#215).
# That needs the merge base locally. A full checkout has it, and nothing is
# fetched. In a shallow one, fetching the two commits with no depth pulls
# their whole history, so the history is deepened instead, from 64 commits
# behind each end and doubling, until the merge base is found or the history
# reaches 1,024 commits. Past that, or when the two share no history at all,
# the comparison falls back to BASE..HEAD, which can also list lectures
# changed only on the base branch.
#
# A git failure never fails the step, since the deploy is worth more than the
# lecture links, but it is reported as a ::warning:: with git's own message,
# not swallowed.
#
# Note: lectures_dir is treated as a *literal* path (quoted-glob matching),
# not a regex, so values containing regex metacharacters behave correctly.
# "." is the repository root: git's paths have no "./", so a lecture's path
# is matched with no prefix at all, and every .md in the repository counts.

# shellcheck source=scripts/workflow-command.sh
. "$(dirname "${BASH_SOURCE[0]}")/workflow-command.sh"

: "${BASE_SHA:?BASE_SHA is required}"
: "${HEAD_SHA:?HEAD_SHA is required}"
lectures_dir="${LECTURES_DIR:-lectures}"
# What a lecture's path starts with: "<lectures-dir>/", or nothing for ".".
prefix="${lectures_dir}/"
[ "$lectures_dir" != . ] || prefix=""
toc_file="${TOC_FILE:-}"
engine="${ENGINE:-jb1}"

first_depth=64
max_depth=1024

echo "Detecting changed lecture files in ${lectures_dir}..."

# The last git command's stderr, so a warning can quote git's own message,
# and node's, below.
git_err=$(mktemp "${RUNNER_TEMP:-/tmp}/detect-changed-lectures.XXXXXX")
trap 'rm -f "$git_err"' EXIT

# warn MESSAGE: a ::warning:: annotation, with git's message after it if the
# last git command left one.
warn() {
  local msg="$1" err
  err=$(<"$git_err")
  [ -z "$err" ] || msg="${msg}: ${err}"
  annotate warning "$msg"
}

# '+': a ref left by an earlier run in a reused workspace is overwritten, not
# refused as a non-fast-forward.
base_refspec="+${BASE_SHA}:refs/remotes/origin/pr-base"
head_refspec="+${HEAD_SHA}:refs/remotes/origin/pr-head"

# fetch [--depth=N|--deepen=N] REFSPEC...
# --no-auto-gc: a fetch otherwise starts maintenance in the background, which
# can rewrite .git/shallow while the next --deepen runs, and git then aborts
# that fetch with "shallow file has changed since we read it".
fetch() {
  local opts=(--quiet --no-tags --no-recurse-submodules --no-auto-gc)
  case "$1" in --*) opts+=("$1"); shift ;; esac
  git fetch "${opts[@]}" origin "$@" 2>"$git_err"
}

find_merge_base() {
  git merge-base "$BASE_SHA" "$HEAD_SHA" >/dev/null 2>"$git_err"
}

range=""
searched=""
if ! shallow=$(git rev-parse --is-shallow-repository 2>"$git_err"); then
  warn "git cannot read the checkout, so no changed lectures are listed"
else
  if ! find_merge_base; then
    missing=()
    git cat-file -e "${BASE_SHA}^{commit}" 2>/dev/null || missing+=("$base_refspec")
    git cat-file -e "${HEAD_SHA}^{commit}" 2>/dev/null || missing+=("$head_refspec")

    if [ "$shallow" != true ]; then
      # The server sends only what the full history here lacks.
      if [ "${#missing[@]}" -gt 0 ] && ! fetch "${missing[@]}"; then
        warn "Could not fetch the pull request's base and head commits"
      fi
    else
      # How many commits behind each end the history reaches, at least. A
      # commit already here counts as reaching nothing, since its depth is
      # not known.
      reach=0
      # --depth only for commits not here yet: on one already here it cuts
      # the history behind it to the depth given.
      if [ "${#missing[@]}" -gt 0 ] && ! fetch --depth="$first_depth" "${missing[@]}"; then
        warn "Could not fetch the pull request's base and head commits"
      else
        [ "${#missing[@]}" -lt 2 ] || reach=$first_depth
        while ! find_merge_base; do
          if [ "$reach" -ge "$max_depth" ]; then
            searched=" within ${max_depth} commits"
            break
          fi
          step=$(( reach > 0 ? reach : first_depth ))
          if ! fetch --deepen="$step" "$base_refspec" "$head_refspec"; then
            warn "Could not fetch more history to find where the pull request branched off"
            break
          fi
          reach=$((reach + step))
        done
      fi
    fi
  fi

  if find_merge_base; then
    range="${BASE_SHA}...${HEAD_SHA}"
  elif [ $? -eq 1 ]; then
    # Both commits are here, but no common ancestor is.
    if [ "$shallow" = true ]; then
      warn "Found no merge base${searched} of the pull request's base and head, so lectures are compared from the base branch's tip, and a lecture changed only on the base branch is listed too"
    else
      warn "The pull request's base and head share no history, so lectures are compared from the base branch's tip, and a lecture changed only on the base branch is listed too"
    fi
    range="${BASE_SHA}..${HEAD_SHA}"
  else
    warn "Could not compare the pull request's base and head, so no changed lectures are listed"
  fi
fi

# --no-renames: a rename is reported as R<score> with two paths, which the
# A/M filter below drops, so a renamed lecture got no preview link. Without
# rename detection it decomposes into D (old path) + A (new path), and the A
# half is kept like any other added lecture.
all_changed=""
[ -z "$range" ] || echo "Comparing ${range}"
if [ -n "$range" ] \
    && ! all_changed=$(git diff --no-renames --name-status "$range" 2>"$git_err"); then
  warn "git diff ${range} failed, so no changed lectures are listed"
  all_changed=""
fi

changed_lecture_files=""
changed_pages=""
# With TOC_FILE: every added or modified .md, for the toc to choose from.
toc_candidates=""
if [ -n "$all_changed" ]; then
  while IFS=$'\t' read -r status file; do
    [ -z "$status" ] && continue

    # Only Added (A) or Modified (M) files. The status is git's own answer to
    # whether the file differs, so the diff text is never parsed: a content
    # line such as a '---' front-matter delimiter could pass for a header.
    case "$status" in
      A*|M*) ;;
      *) continue ;;
    esac

    if [ -n "$toc_file" ]; then
      if [[ "$file" == *.md ]] && [ -f "$file" ]; then
        toc_candidates="${toc_candidates}${file}"$'\n'
      fi
      continue
    fi

    # Path filters — quoted "$prefix" keeps it literal, so a dir name
    # with '.', '+', etc. doesn't act as a regex.
    [[ "$file" == "$prefix"*.md ]] || continue      # under lectures dir, .md
    [[ "$file" != "$prefix"_* ]]   || continue      # skip _config, _toc, ...
    [[ "$file" != "${prefix}intro.md" ]] || continue
    [ -f "$file" ] || continue

    echo "✓ Changed: $file"
    if [ -z "$changed_lecture_files" ]; then
      changed_lecture_files="$file"
    else
      changed_lecture_files="${changed_lecture_files}"$'\n'"$file"
    fi
  done <<< "$all_changed"
fi

# With TOC_FILE, the toc's reader chooses, and gives each lecture's page. Like
# a git failure, a toc it cannot read, or that names no page, is a warning,
# and no lectures are listed.
if [ -n "$toc_file" ]; then
  echo "📁 Listing the changed lectures that ${toc_file} names"
  if selected=$(printf '%s' "$toc_candidates" \
      | TOC_FILE="$toc_file" LECTURES_DIR="$lectures_dir" ENGINE="$engine" \
        node "$(dirname "${BASH_SOURCE[0]}")/preview-comment.cjs" toc-select 2>"$git_err"); then
    nl=$'\n'
    while IFS=$'\t' read -r file page; do
      # Both, or neither: the comment pairs the two lists line for line.
      [ -n "$file" ] && [ -n "$page" ] || continue
      echo "✓ Changed: $file"
      changed_lecture_files="${changed_lecture_files:+${changed_lecture_files}${nl}}${file}"
      changed_pages="${changed_pages:+${changed_pages}${nl}}${page}"
    done <<< "$selected"
  elif [ $? -eq 2 ]; then
    annotate warning "$(<"$git_err")"
  else
    warn "Could not read toc-file ${toc_file} with node, so no changed lectures are listed"
  fi
fi

# output NAME VALUE: VALUE, one or more lines, as the step's output NAME,
# ended by EOF, or by another delimiter when EOF is one of VALUE's lines, as
# a page called EOF would be.
output() {
  local delimiter=EOF
  if [ -z "$2" ]; then
    echo "$1=" >> "$GITHUB_OUTPUT"
    return
  fi
  while grep -qxF -- "$delimiter" <<< "$2"; do delimiter="EOF_${RANDOM}${RANDOM}"; done
  printf '%s<<%s\n%s\n%s\n' "$1" "$delimiter" "$2" "$delimiter" >> "$GITHUB_OUTPUT"
}

output changed-files "$changed_lecture_files"
output changed-pages "$changed_pages"

if [ -n "$toc_file" ]; then
  echo "strip-lectures-dir=false" >> "$GITHUB_OUTPUT"
  echo "📁 Each link is the page that ${toc_file} names"
elif [ "$engine" = mystmd ]; then
  # mystmd serves a page at its slug, from the file's name alone, wherever
  # _toc.yml is.
  echo "strip-lectures-dir=false" >> "$GITHUB_OUTPUT"
  echo "📁 engine: mystmd - each link is the slug of the lecture's file name"
elif [ -f "${prefix}_toc.yml" ]; then
  echo "strip-lectures-dir=true" >> "$GITHUB_OUTPUT"
  echo "📁 _toc.yml found in ${lectures_dir}/ - will strip directory from URLs"
else
  echo "strip-lectures-dir=false" >> "$GITHUB_OUTPUT"
  echo "📁 _toc.yml not in ${lectures_dir}/ - will keep directory in URLs"
fi
