"""Report error outputs in the notebooks a Jupyter Book build executed (#247).

An exception raised while IPython displays output (a figure that fails to draw,
say) is printed as an `error` output, but the kernel reports the cell as
successful. nbclient raises only on the reply status, and myst-nb renders the
traceback without a warning, so `-W` never fires and the page is published with
the traceback on it. (ipykernel 7.3.0 fails a cell whose last value cannot be
displayed, but not output shown through display(), which is how figures are.)

This reads the notebooks myst-nb wrote to <output-dir>/_build/jupyter_execute/,
and reports every error output that nothing allows. A notebook it cannot read
is reported too, since it went unchecked.

A page taken from the execution cache is checked as the cache holds it (#322).
myst-nb renders such a page from jupyter-cache's executed copy, merged into the
notebook it read, but writes the notebook as it read it, without the outputs
(myst-nb 1.4.0). So where myst-nb looks in the cache for a page, this matches
the written notebook against the cache the same way and checks the merged
copy. A notebook the cache has no match for was executed by the build that
wrote it, outputs included, and is checked as written.

A cell that raised leaves an error output too. -W fails the build that
executes its page, but the check still meets it after a build without -W, and
after a build that read no page because an earlier build in the job had (#300).
The two are told apart by the code cells after it: nbclient stops at a cell
that raises, so none of them ran, while after a display-time error the next
one runs.

Allowed, as nbclient and myst-nb allow an exception that a cell raises:
  - a cell tagged `raises-exception`;
  - a notebook whose `mystnb` metadata sets `execution_allow_errors`;
  - a book whose _config.yml sets `execute.allow_errors`, or
    `sphinx.config.nb_execution_allow_errors`.

Usage: check-error-outputs.py <fail|warn> <source-dir> <output-dir>

Exits 1 in `fail` mode when it reports anything, an unreadable notebook
included. Standard library only, apart from PyYAML for _config.yml, and
nbformat and jupyter-cache for a page taken from the cache, which jupyter-book
depends on. How it reads the notebooks is in executed_notebooks.py.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ in the action's folder
sys.path.insert(0, str(Path(__file__).resolve().parent))  # with PYTHONSAFEPATH set too

from executed_notebooks import (  # noqa: E402
    ANSI,
    add_summary,
    annotate,
    book_execution,
    cell_lines,
    cell_name,
    cell_tags,
    code_cells,
    escape_cell,
    escape_data,
    mystnb_metadata,
    new_token,
    open_cache,
    page_cache_path,
    page_settings,
    print_group,
    read_config,
    read_notebook,
    set_count,
    uses_cache,
    verdict,
    written_notebooks,
)

TRACEBACK_LINES = 200
# For each cause(): the end of the annotation, and the summary table's word.
CAUSES = {
    "displayed": ("The kernel reported this cell as successful, so -W did not catch it, "
                  "and the page shows the traceback.", "raised while displaying"),
    "raised": ("The cell raised, and the notebook stopped there: the page shows the "
               "traceback, and no output for the cells after it.", "raised"),
    None: ("The page shows the traceback.", "unknown: no later cell was to run"),
}


def book_allows_errors(data):
    """Whether _config.yml allows errors book-wide."""
    execute = (data or {}).get("execute") or {}
    sphinx_config = ((data or {}).get("sphinx") or {}).get("config") or {}
    return bool(execute.get("allow_errors") or sphinx_config.get("nb_execution_allow_errors"))


def cached_copy(notebook, cache_path, caches):
    """The notebook as myst-nb rendered it from the cache at cache_path.

    None when the cache holds no match for it: the build executed it, and
    wrote it with its outputs. Raises when the cache can't be read. caches
    keeps each cache open across notebooks.
    """
    cache = open_cache(cache_path, caches)
    if cache is None:
        return None
    import nbformat
    notebook = nbformat.from_dict(notebook)
    # myst-nb's two calls (myst_nb/core/execute/cache.py:31-37): no match is a
    # KeyError, and the merged copy is what it renders. Anything else raises.
    try:
        cache.match_cache_notebook(notebook)
    except KeyError:
        return None
    return cache.merge_match_into_notebook(notebook)[1]


def cause(cells, ordinal):
    """Whether the code cell at ordinal raised, or raised while displaying.

    "raised" when no code cell after it ran, "displayed" when one did, and None
    when no code cell after it was to run, so nothing shows either way: the
    last code cell, or one followed only by cells tagged skip-execution, which
    never run.
    """
    later = [c for c in cells[ordinal + 1:] if "skip-execution" not in cell_tags(c)]
    if not later:
        return None
    if any(c.get("execution_count") is not None for c in later):
        return "displayed"
    return "raised"


def main():
    mode, source_dir, output_dir = sys.argv[1:4]
    source_dir = Path(source_dir)
    execute_dir = Path(output_dir) / "_build" / "jupyter_execute"
    level = "error" if mode == "fail" else "warning"

    if not execute_dir.is_dir():
        print(f"No executed notebooks to check: {execute_dir} does not exist.")
        set_count(0)
        return 0

    config, note = read_config(source_dir / "_config.yml",
                               "for execute.allow_errors, and every page is matched "
                               "against the execution cache at its default path")
    if note:
        print(f"::notice::{escape_data(note)}")
    allowed_book_wide = book_allows_errors(config)
    execution = book_execution(config)

    checked = stale = allowed = from_cache = 0
    hits = []
    unreadable = []
    caches = {}
    for notebook_path, source in written_notebooks(execute_dir, source_dir):
        if source is None:
            stale += 1
            continue
        # Unread is unchecked, so with fail it fails the step: a notebook this
        # cannot read must not pass as one with no error outputs.
        try:
            notebook = read_notebook(notebook_path)
        except (OSError, ValueError) as exc:
            unreadable.append((source, f"{notebook_path} could not be read, so it was not checked for error outputs: {exc}"))
            continue
        # The notebook's own mystnb metadata overrides the book's settings.
        settings = page_settings(execution, notebook)
        allowed_here = allowed_book_wide or bool(mystnb_metadata(notebook).get("execution_allow_errors"))
        if uses_cache(settings, source):
            cache_path = page_cache_path(settings, execute_dir)
            # Broad, as above: whatever stops the cache being read leaves the
            # page unchecked, and is reported as such.
            try:
                merged = cached_copy(notebook, cache_path, caches)
            except Exception as exc:
                unreadable.append((source, f"{notebook_path} could not be matched against the execution "
                                           f"cache at {cache_path}, so it was not checked for error outputs: {exc}"))
                continue
            if merged is not None:
                notebook = merged
                from_cache += 1
        checked += 1

        cells = code_cells(notebook)
        lines = cell_lines(source, cells)
        for ordinal, cell in enumerate(cells):
            errors = [o for o in cell.get("outputs", []) if o.get("output_type") == "error"]
            if not errors:
                continue
            if allowed_here or "raises-exception" in cell_tags(cell):
                allowed += len(errors)
                continue
            how = cause(cells, ordinal)
            for output in errors:
                hits.append({
                    "source": source,
                    "line": lines[ordinal],
                    "cell": ordinal + 1,
                    "where": cell_name(ordinal, cell),
                    "cause": how,
                    "error": f"{output.get('ename', 'Error')}: {output.get('evalue', '')}",
                    "traceback": ANSI.sub("", "\n".join(output.get("traceback") or [])),
                })

    print(f"Checked {checked} executed notebook(s) in {execute_dir}, "
          f"{from_cache} of them with the outputs the execution cache holds: "
          f"{len(hits)} error output(s) reported, {allowed} allowed, "
          f"{stale} notebook(s) skipped with no source under {source_dir}, "
          f"{len(unreadable)} could not be read.")
    set_count(len(hits))
    if not hits and not unreadable:
        return 0

    for source, message in unreadable:
        annotate(level, source, message)

    token = new_token("error-outputs")
    for hit in hits:
        where = f"{hit['source']}, {hit['where']}"
        annotate(level, hit["source"], f"{where}: {hit['error']}. {CAUSES[hit['cause']][0]}", hit["line"])
        lines = hit["traceback"].splitlines() or [hit["error"]]
        print_group(where, lines[-TRACEBACK_LINES:], token)

    rows = []
    if hits:
        rows += [
            f"### {verdict(mode)} {len(hits)} error output(s) in the executed notebooks",
            "",
            "Each is a traceback that the page shows. An exception raised while output was "
            "displayed, such as a figure that failed to draw, leaves the cell successful to the "
            "kernel, so `-W` cannot catch it. A cell that raised fails a `-W` build that executes "
            "its page: it reaches this check when `extra-args` has no `-W`, or when an earlier "
            "build in the job read the page and this one read none. Fix the cell, or tag it "
            "`raises-exception` if the error is meant to be shown.",
            "",
            "| Document | Cell | Error | Cause |",
            "|---|---|---|---|",
        ]
        for hit in hits:
            cell = f"{hit['cell']}" + (f" (line {hit['line']})" if hit["line"] else "")
            rows.append(f"| `{hit['source']}` | {cell} | {escape_cell(hit['error'])} "
                        f"| {CAUSES[hit['cause']][1]} |")
        rows.append("")
    if unreadable:
        rows += [f"### {verdict(mode)} {len(unreadable)} executed notebook(s) that could not be read", ""]
        rows += [f"- `{source}`: {escape_cell(message)}" for source, message in unreadable]
        rows.append("")
    add_summary(rows)

    return 1 if mode == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
