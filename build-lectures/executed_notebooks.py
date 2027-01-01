"""The notebooks a Jupyter Book build wrote, for the checks that read them.

Shared by check-error-outputs.py (#247) and check-warning-outputs.py (#330),
which a step runs as scripts from this folder: where the notebooks and their
sources are, how myst-nb executed each page, and how a finding is annotated,
logged and summarised.

myst-nb writes each notebook it renders to <output-dir>/_build/jupyter_execute/.
Standard library only, apart from PyYAML for _config.yml, and nbformat and
jupyter-cache where a page needs them, which jupyter-book depends on. Lines are
from myst-nb 1.4.0, jupyter-book 1.0.4.post1 and jupyter-cache 1.0.1.
"""

import json
import os
import re
import secrets
from datetime import timezone
from pathlib import Path, PurePosixPath

# The suffixes a notebook's source can have under source-dir. A notebook in
# jupyter_execute with none of them is left over from an earlier build (a
# restored build cache keeps the notebooks of lectures since removed).
SOURCE_SUFFIXES = (".md", ".ipynb", ".myst", ".py", ".Rmd")
CODE_CELL_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*\{code-cell\}")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
# myst-nb's settings for executing a page (#322), by the names a notebook's
# `mystnb` metadata overrides them with (myst_nb/sphinx_.py:115-120): the
# _config.yml keys jupyter-book sets them from, under execute and under
# sphinx.config, which wins (jupyter_book/config.py:372-387, :173-176), and
# jupyter-book's defaults (jupyter_book/default_config.yml:20-22).
EXECUTION = {
    "execution_mode": ("execute_notebooks", "nb_execution_mode", "auto"),
    "execution_excludepatterns": ("exclude_patterns", "nb_execution_excludepatterns", []),
    "execution_cache_path": ("cache", "nb_execution_cache_path", ""),
}


# --- The log and the step summary ---


def escape_data(text):
    """Escape a workflow command's message, so it stays on one line."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def escape_property(text):
    return escape_data(text).replace(":", "%3A").replace(",", "%2C")


def escape_cell(text):
    """Make text safe for one cell of a Markdown table in the step summary."""
    text = " ".join(text.split())
    if len(text) > 200:
        text = text[:197] + "..."
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "\\|")


def annotate(level, source, message, line=None):
    props = f"file={escape_property(str(source))}"
    if line:
        props += f",line={line}"
    print(f"::{level} {props}::{escape_data(message)}")


def print_group(title, lines, token):
    """Print a notebook's own text in a log group.

    stop-commands keeps it from being read as workflow commands, until token,
    which new_token() makes.
    """
    print(f"::group::{escape_data(title)}")
    print(f"::stop-commands::{token}")
    print("\n".join(lines))
    print(f"::{token}::")
    print("::endgroup::")


def new_token(name):
    return f"{name}-{secrets.token_hex(8)}"


def verdict(mode):
    """How a heading in the step summary starts."""
    return "❌ The build fails on" if mode == "fail" else "⚠️ The build passes, with a warning, despite"


def add_summary(rows):
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8", errors="backslashreplace") as handle:
            handle.write("\n".join(rows) + "\n")


def set_count(count):
    """The step's count, which the action gives as an output."""
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"count={count}\n")


# --- The book and its pages ---


def config_path(source_dir, jb_args):
    """The settings file jb build read: the last --config it was given, or source_dir's _config.yml.

    A path given is taken from where jb build ran, which is where the checks
    run too (jupyter_book/cli/main.py:261-265).
    """
    path = source_dir / "_config.yml"
    for i, arg in enumerate(jb_args):
        if arg.startswith("--config="):
            path = Path(arg.split("=", 1)[1])
        elif arg == "--config" and i + 1 < len(jb_args):
            path = Path(jb_args[i + 1])
    return path


def read_config(config, effect):
    """The _config.yml at config, {} without one, or None and a note if it can't be read.

    effect ends the note's first clause: what was not read, and what follows.
    """
    if not config.is_file():
        return {}, None
    try:
        import yaml
    except ImportError:
        return None, f"PyYAML is not installed, so {config} was not read {effect}"
    try:
        data = yaml.safe_load(config.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        return None, f"{config} could not be read {effect}: {exc}"
    return data, None


def book_execution(data):
    """myst-nb's execution settings for the book, as jupyter-book sets them.

    An unread _config.yml (None) is taken to execute through the cache, so
    that no page the cache holds goes unchecked.
    """
    execute = (data or {}).get("execute") or {}
    sphinx_config = ((data or {}).get("sphinx") or {}).get("config") or {}
    settings = {name: sphinx_config.get(sphinx_key, execute.get(key, default))
                for name, (key, sphinx_key, default) in EXECUTION.items()}
    if data is None:
        settings["execution_mode"] = "cache"
    return settings


def mystnb_metadata(notebook):
    return (notebook.get("metadata") or {}).get("mystnb") or {}


def page_settings(execution, notebook):
    """The book's execution settings, with those the notebook's own mystnb metadata overrides."""
    mystnb = mystnb_metadata(notebook)
    return {name: mystnb.get(name, value) for name, value in execution.items()}


def excluded(settings, source):
    """Whether an exclude pattern keeps myst-nb from executing this page.

    Matched against the source's absolute path
    (myst_nb/core/execute/__init__.py:46-51).
    """
    path = PurePosixPath(source.absolute().as_posix())
    return any(path.match(pattern) for pattern in settings["execution_excludepatterns"] or [])


def uses_cache(settings, source):
    """Whether myst-nb looks in the execution cache for this page.

    Only in cache mode, and not for a page an exclude pattern keeps from
    executing (myst_nb/core/execute/__init__.py:46-51, :64-65). Any other mode
    is not "cache", YAML's `off` (False) included.
    """
    return settings["execution_mode"] == "cache" and not excluded(settings, source)


def page_cache_path(settings, execute_dir):
    """Where myst-nb keeps the execution cache for this page.

    Its default is .jupyter_cache beside jupyter_execute
    (myst_nb/sphinx_ext.py:174-176). A path set in _config.yml is taken from
    where jb build ran (jupyter_cache/cache/main.py:60), which is where the
    checks run too.
    """
    return Path(settings["execution_cache_path"] or execute_dir.parent / ".jupyter_cache")


def open_cache(cache_path, caches):
    """jupyter-cache's cache at cache_path, or None when there is none.

    caches keeps each cache open across notebooks.
    """
    if not cache_path.is_dir():
        return None
    from jupyter_cache import get_cache
    if cache_path not in caches:
        caches[cache_path] = get_cache(cache_path)
    return caches[cache_path]


def find_source(source_dir, docname):
    for suffix in SOURCE_SUFFIXES:
        path = source_dir / (docname + suffix)
        if path.is_file():
            return path
    return None


def written_notebooks(execute_dir, source_dir):
    """Each notebook in jupyter_execute with its source, None for a leftover with none."""
    for path in sorted(execute_dir.rglob("*.ipynb")):
        docname = path.relative_to(execute_dir).with_suffix("").as_posix()
        yield path, find_source(source_dir, docname)


def read_notebook(path):
    """The notebook at path as JSON. Raises OSError or ValueError when it can't be read."""
    notebook = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(notebook, dict):
        raise ValueError("not a JSON object")
    return notebook


def code_cells(notebook):
    return [c for c in notebook.get("cells", []) if c.get("cell_type") == "code"]


def cell_tags(cell):
    return (cell.get("metadata") or {}).get("tags", [])


def code_cell_lines(source):
    """The line of each code cell's {code-cell} fence, for a MyST Markdown source.

    None for any other format. cell_lines() uses the lines only when there is
    one fence per code cell in the notebook, so a fence quoted inside another
    block gives no line rather than a wrong one.
    """
    if source.suffix not in (".md", ".myst"):
        return None
    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    return [n + 1 for n, line in enumerate(lines) if CODE_CELL_FENCE.match(line)]


def cell_lines(source, cells):
    """The source line of each code cell, or None for each when they can't be told."""
    lines = code_cell_lines(source)
    if lines is None or len(lines) != len(cells):
        return [None] * len(cells)
    return lines


def cell_name(ordinal, cell):
    """A code cell as the log names it: its place among the code cells, and its In [n]."""
    name = f"code cell {ordinal + 1}"
    if cell.get("execution_count") is not None:
        name += f" (In [{cell['execution_count']}])"
    return name


# --- Whether this build ran a page ---


def has_run(cells):
    """Whether any of these code cells holds what running it leaves: outputs, or an execution count."""
    return any(c.get("outputs") or c.get("execution_count") is not None for c in cells)


def written_since(path, started):
    """Whether path was written after the file started was.

    Both times come from file systems, so no clock is compared with another.
    """
    return path.stat().st_mtime_ns > started.stat().st_mtime_ns


def build_ran_page(path, notebook, source, started, settings, execute_dir, caches):
    """Whether the build that began when the file started was written ran this page.

    notebook is the page as myst-nb wrote it at path, with nothing merged from
    the execution cache. It must have been written since, as jupyter_execute
    outlives a build: an earlier build in the job, or a restored build cache,
    leaves its notebooks there. And it must hold outputs: myst-nb writes a page
    it took from the cache as it read it, without them (#322).

    One source brings outputs of its own: an .ipynb that stores them is written
    with them whether or not it ran. So for one of those this asks what myst-nb
    asked (myst_nb/core/execute/__init__.py:46-71): whether the page was to run,
    and if it goes through the cache, whether the cache had it before this
    build. A page this build ran is in the cache from this build, or not at all
    if it raised. Pages with the same code share a record, so when this build
    made it, a page that still holds what its .ipynb stores, and not what the
    record does, was taken from it. One that ran can differ from the record
    too: myst-nb drops glue()'s outputs and merges streams after it makes it
    (myst_nb/ext/glue/__init__.py:110-127, myst_nb/core/utils.py:13).
    """
    if not written_since(path, started) or not has_run(code_cells(notebook)):
        return False
    if source.suffix != ".ipynb":
        return True
    import nbformat
    stored = code_cells(nbformat.read(source, as_version=4))
    if not has_run(stored):
        return True
    mode = settings["execution_mode"]
    if excluded(settings, source):
        return False
    if mode == "auto":
        return not all(c.get("outputs") for c in stored)
    if mode != "cache":
        return mode in ("force", "inline")
    cache = open_cache(page_cache_path(settings, execute_dir), caches)
    if cache is None:
        return True
    try:
        record = cache.match_cache_notebook(nbformat.from_dict(notebook))
    except KeyError:
        return True
    # The record's time is UTC, and has no zone (jupyter_cache/cache/db.py:295).
    if record.created.replace(tzinfo=timezone.utc).timestamp() <= started.stat().st_mtime:
        return False
    # Read by nbformat, as the record is, so that both hold text the same way.
    written, kept, cached = ([c.get("outputs") for c in cells] for cells in (
        code_cells(nbformat.read(path, as_version=4)), stored, code_cells(cache.get_cache_bundle(record.pk).nb)))
    return written != kept or written == cached
