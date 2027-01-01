"""Report the Python warnings that a lecture's cells printed in this build (#330).

A cell that raises a DeprecationWarning or a FutureWarning passes every other
check, until the library removes the feature and the lecture breaks. Python
writes such a warning to stderr, and the notebook keeps it as a `stream`
output, in lines that start `<file>:<line>: <Class>: <message>`. This reports
each one whose class holds one of the patterns, in the pages this build ran.

Only those pages: one taken from the execution cache printed its warnings in
the build that ran it, and a pull request's build takes every page it did not
change from there. executed_notebooks.build_ran_page() tells them apart.

What the cell printed is what counts, whether or not the page shows it: a
`remove-stderr` tag or `nb_output_stderr: remove` changes the page, and the
lecture still breaks. A cell tagged ALLOWED_TAG prints its warnings on
purpose, and they are not reported.

Usage: check-warning-outputs.py <fail|warn> <source-dir> <output-dir> <started> <pattern>...

started is a file written as the build began. EXTRA_ARGS in the environment
holds the extra arguments jb build was given. Exits 1 in `fail` mode when it
reports anything, a page it could not check included. In `warn` mode it exits
0 whatever happens, since the check is on by default: what stops it is a
warning too.
"""

import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ in the action's folder
sys.path.insert(0, str(Path(__file__).resolve().parent))  # with PYTHONSAFEPATH set too

from executed_notebooks import (  # noqa: E402
    ANSI,
    add_summary,
    annotate,
    book_execution,
    build_ran_page,
    cell_lines,
    cell_name,
    cell_tags,
    code_cells,
    config_path,
    escape_cell,
    escape_data,
    new_token,
    page_settings,
    print_group,
    read_config,
    read_notebook,
    set_count,
    verdict,
    written_notebooks,
    written_since,
)

# The cell tag that says a warning is there on purpose.
ALLOWED_TAG = "prints-warning"
# nbclient leaves a cell with this tag as it found it, so any outputs are the
# ones its .ipynb stores (nbclient/client.py:968-970).
SKIPPED_TAG = "skip-execution"
# The first line of a warning, as Python's warnings.formatwarning() writes it.
WARNING = re.compile(r".+?:\d+: (?P<name>\w+): (?P<message>.*)")
# Its last line, the line of code that gave it: two spaces, then the line stripped.
CODE_LINE = re.compile(r"  \S")
WARNING_LINES = 200


def stderr_text(cell):
    """What the cell wrote to stderr, which a notebook can hold in pieces, without colours."""
    pieces = []
    for output in cell.get("outputs") or []:
        if output.get("output_type") == "stream" and output.get("name") == "stderr":
            text = output.get("text") or ""
            pieces.append(text if isinstance(text, str) else "".join(text))
    return ANSI.sub("", "".join(pieces))


def whole_message(first, rest):
    """A warning's message as one line, from its own first line and the lines after it.

    Python ends a warning with the line of code that gave it. Without one
    nothing marks the message's end, and what follows may be other output, so
    the message is its first line that holds text.
    """
    end = next((i for i, line in enumerate(rest) if CODE_LINE.match(line)), None)
    if end is None:
        return next((line.strip() for line in (first, *rest) if line.strip()), "")
    return " ".join(" ".join((first, *rest[:end])).split())


def find_warnings(text, patterns):
    """Each warning in text whose class holds a pattern: its class and message, and its lines.

    One that the cell repeats, from a loop say, is one warning with the lines
    of each. A warning's lines run to the next warning's, of any class.
    """
    blocks = []
    for line in text.splitlines():
        match = WARNING.match(line)
        if match:
            blocks.append((match, [line]))
        elif blocks:
            blocks[-1][1].append(line)
    found = {}
    for match, lines in blocks:
        if any(pattern in match["name"] for pattern in patterns):
            message = whole_message(match["message"], lines[1:])
            found.setdefault(f"{match['name']}: {message}".strip(), []).extend(lines)
    return found


def check(mode, source_dir, output_dir, started, patterns, jb_args):
    """Report the warnings, and return how many, and how many pages went unchecked.

    jb_args is what jb build was given after its own arguments, as --config
    there names the book's settings in place of source_dir's _config.yml.
    """
    execute_dir = output_dir / "_build" / "jupyter_execute"
    level = "error" if mode == "fail" else "warning"

    if not started.is_file():
        raise FileNotFoundError(f"no file marks when the build began (got '{started}')")
    if not execute_dir.is_dir():
        print(f"No executed notebooks to check: {execute_dir} does not exist.")
        return 0, 0

    config, note = read_config(config_path(source_dir, jb_args),
                               "for how the book is executed, and an .ipynb page that stores outputs is "
                               "taken to go through the execution cache")
    if note:
        print(f"::notice::{escape_data(note)}")
    execution = book_execution(config)

    ran = others = allowed = 0
    hits = []
    unchecked = []
    caches = {}
    for path, source in written_notebooks(execute_dir, source_dir):
        if source is None:
            others += 1
            continue
        # Broad: whatever stops one page being checked is reported, and the
        # other pages are still checked.
        try:
            if not written_since(path, started):
                others += 1
                continue
            notebook = read_notebook(path)
            settings = page_settings(execution, notebook)
            if not build_ran_page(path, notebook, source, started, settings, execute_dir, caches):
                others += 1
                continue
            cells = code_cells(notebook)
            lines = cell_lines(source, cells)
            page_hits = []
            page_allowed = 0
            for ordinal, cell in enumerate(cells):
                tags = cell_tags(cell) or []
                if SKIPPED_TAG in tags:
                    continue
                found = find_warnings(stderr_text(cell), patterns)
                if ALLOWED_TAG in tags:
                    page_allowed += len(found)
                    continue
                page_hits += [{
                    "source": source,
                    "line": lines[ordinal],
                    "cell": ordinal + 1,
                    "where": f"{source}, {cell_name(ordinal, cell)}",
                    "warning": warning,
                    "text": text,
                } for warning, text in found.items()]
        except Exception as exc:
            unchecked.append((source, f"{path} could not be read, so it was not checked for Python "
                                      f"warnings: {type(exc).__name__}: {exc}"))
            continue
        ran += 1
        hits += page_hits
        allowed += page_allowed

    print(f"Checked the {ran} page(s) this build ran for {', '.join(patterns)}: "
          f"{len(hits)} warning(s) reported, {allowed} allowed by the {ALLOWED_TAG} tag. "
          f"{others} other notebook(s) in {execute_dir} were not run by this build, "
          f"and {len(unchecked)} could not be read.")

    for source, message in unchecked:
        annotate(level, source, message)
    token = new_token("warning-outputs")
    for hit in hits:
        stop = "" if hit["warning"].endswith((".", "!", "?")) else "."
        annotate(level, hit["source"], f"{hit['where']}: the cell printed {hit['warning']}{stop} Update the "
                                       f"code, or tag the cell {ALLOWED_TAG} if the warning is meant.", hit["line"])
        print_group(hit["where"], hit["text"][:WARNING_LINES], token)

    rows = []
    if hits:
        rows += [
            f"### {verdict(mode)} {len(hits)} Python warning(s) printed by the pages it ran",
            "",
            "A deprecation says that a library is to change or remove something the cell uses, and "
            "the lecture can break when it does. Only the build that runs a page reports its "
            "warnings: they are not reported again while the page comes from the execution cache. "
            f"Update the code, or tag the cell `{ALLOWED_TAG}` if the warning is meant.",
            "",
            "| Document | Cell | Warning |",
            "|---|---|---|",
        ]
        for hit in hits:
            cell = f"{hit['cell']}" + (f" (line {hit['line']})" if hit["line"] else "")
            rows.append(f"| `{hit['source']}` | {cell} | {escape_cell(hit['warning'])} |")
        rows.append("")
    if unchecked:
        rows += [f"### {verdict(mode)} {len(unchecked)} page(s) that could not be checked for Python warnings", ""]
        rows += [f"- `{source}`: {escape_cell(message)}" for source, message in unchecked]
        rows.append("")
    if rows:
        add_summary(rows)
    return len(hits), len(unchecked)


def main():
    mode, source_dir, output_dir, started = sys.argv[1:5]
    # A notebook can hold text that stdout's encoding has no bytes for.
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        count, unchecked = check(mode, Path(source_dir), Path(output_dir), Path(started), sys.argv[5:],
                                 os.environ.get("EXTRA_ARGS", "").split())
        set_count(count)
    except Exception as exc:
        level = "error" if mode == "fail" else "warning"
        message = f"The check for Python warnings stopped, so pages went unchecked: {type(exc).__name__}: {exc}"
        print(f"::{level}::{escape_data(message)}")
        count, unchecked = 0, 1
    return 1 if mode == "fail" and (count or unchecked) else 0


if __name__ == "__main__":
    sys.exit(main())
