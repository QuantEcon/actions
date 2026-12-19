# Tests

Home for this repo's test infrastructure. Today it holds the local scratch area; it exists as a named place so future test tooling has somewhere obvious to land instead of accumulating at the repo root.

See [TESTING.md](../docs/dev/TESTING.md) for the strategy and how to run things.

## What lives where

Test assets are currently spread across the repo, each next to what it tests. This table is the map — nothing has been moved.

| Location | What | Committed? |
|---|---|---|
| `.github/workflows/test-actions.yml` and the `test-actions-*.yml` it calls | The PR harness — a relevance `gate`, a job or more for every action and for the templates' hand-offs, all via `uses: ./` local paths, in a file per area, each ending with a `certify` job, and a `harness-summary` certification job (#100 stage 1, #415) | yes |
| `.github/fixtures/` | Fixtures for the harness: `mini-lectures/`, a two-page book with a real executed code cell, so builds populate a genuine `_build/.jupyter_cache`; `access-gate/`, a stand-in for a Cloudflare Access gate; `preview-comment/`, the preview comments' expected bodies and an API stand-in | yes |
| `containers/quantecon/tests/` | Container smoke tests and their minimal book | yes |
| `tests/local/` | Throwaway clones of real lecture repos, for manual testing | **no** — git-ignored |
| [`QuantEcon/test-actions-lecture-intro`](https://github.com/QuantEcon/test-actions-lecture-intro) | The canary repo (#100 stage 2). Pinned `@v0`, it runs the real deploys this repo's harness cannot: both preview actions on its pull requests, and `publish-gh-pages` on a tag | separate repo |

## `tests/local/`

Git-ignored. Clone real lecture repos here when you want to test against something larger than the committed fixture:

```bash
# from the repo root
git clone https://github.com/QuantEcon/lecture-python-intro.git tests/local/lecture-python-intro
```

Nothing in CI reads this directory — it exists only in your working tree.

Put local clones **here** rather than at the repo root. A root-level `test-lecture-python-intro/` shadowed the canary repo's old name closely enough that the two were repeatedly confused, including in the PR that wrote this file. A path under `tests/local/` cannot collide with a repo name.

## Adding test infrastructure

Fixtures that a workflow consumes should stay next to that workflow (`.github/fixtures/`, `containers/*/tests/`). Use `tests/` for tooling that spans more than one of them — a shared harness runner, cross-action integration scripts, or fixture-generation tooling.

The harness no longer uses `paths:` filters, so moving a fixture will not silently stop it triggering. Relevance is decided by the `gate` job's `IGNORED` list, which is an **ignore** list: anything it does not recognise runs the whole harness. The gate also self-tests, deriving the must-always-run set from the `uses: ./<action>` lines in every one of the harness's files, so it fails closed if `IGNORED` ever grows to swallow a real action path.
