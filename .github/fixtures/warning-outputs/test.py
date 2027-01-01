"""The warning-outputs part of the build-warning-guard harness job (#330).

The job's builds show the check on real pages. This runs what a build can't
stage cheaply, on notebooks it writes itself: build-lectures'
check-warning-outputs.py as the action's step runs it, and the run: scripts
of the action's own steps, read from action.yml. Its promises:

  - a warning counts when stderr holds a line `<file>:<line>: <Class>:
    <message>` whose class holds a pattern, and nothing else does;
  - only a page this build ran counts: written since the build began, and run
    rather than rendered with the outputs its .ipynb stores, in each of
    myst-nb's execution modes, by the settings file the build read; and on
    such a page, only a cell that ran;
  - a cell tagged prints-warning is allowed, and one whose warning the page
    hides is not;
  - with warn nothing fails the step: not a notebook that can't be read, nor a
    missing start file, nor a Python that can't run. With fail each does;
  - the step summary lists every warning, past the ten annotations GitHub
    shows for a step;
  - a pattern that is not a class name is refused, so none can start a
    workflow command;
  - build-jupyter-cache passes both inputs to each of its builds.

Usage: python test.py, from the repository's root, with the Python that has
jupyter-book: the .ipynb cases need nbformat and jupyter-cache.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import nbformat
import yaml
from jupyter_cache import get_cache

ROOT = Path.cwd()
ACTION = ROOT / "build-lectures"
DEFAULTS = ["DeprecationWarning", "FutureWarning", "Pandas4Warning"]
WARNS = "/tmp/ipykernel_1/2.py:2: FutureWarning: harness: a warning\n  f()\n"
# Messages that start with a line break, as some of pandas' do.
LONG_A = "a.py:1: FutureWarning: \nold_a() is deprecated,\nuse new_a()\n  old_a()\n"
LONG_B = "a.py:2: FutureWarning: \nold_b() is deprecated\n  old_b()\n"
# And one from a triple-quoted string, which keeps its indent.
INDENTED = "a.py:{0}: FutureWarning: \n    old_{0}() is deprecated\n    \n  warnings.warn(\n"
NOW = time.time()

failures = []


def expect(name, got, want):
    if got == want:
        print(f"ok   {name}")
    else:
        failures.append(name)
        print(f"FAIL {name}: expected {want!r}, got {got!r}")


def stream(text, name="stderr"):
    return {"output_type": "stream", "name": name, "text": text}


def cell(*outputs, source="f()", tags=None, count=1):
    metadata = {"tags": tags} if tags else {}
    return {"cell_type": "code", "id": "a", "execution_count": count, "metadata": metadata,
            "outputs": list(outputs), "source": source}


def notebook(*cells):
    return {"cells": list(cells), "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}},
            "nbformat": 4, "nbformat_minor": 5}


class Book:
    """A book as a build leaves it, whose build began at NOW."""

    def __init__(self, folder, config="execute:\n  execute_notebooks: cache\n"):
        self.folder = Path(folder)
        self.lectures = self.folder / "lectures"
        self.executed = self.folder / "_build" / "jupyter_execute"
        self.lectures.mkdir()
        self.executed.mkdir(parents=True)
        (self.lectures / "_config.yml").write_text(config, encoding="utf-8")
        self.started = self.folder / "started"
        self.started.touch()
        os.utime(self.started, (NOW, NOW))

    def page(self, name, written, source="", at=NOW + 5):
        """A page: its notebook in jupyter_execute, and its source, as JSON for an .ipynb."""
        text = source if isinstance(source, str) else json.dumps(source)
        (self.lectures / name).write_text(text, encoding="utf-8")
        path = self.executed / Path(name).with_suffix(".ipynb")
        path.write_text(written if isinstance(written, str) else json.dumps(written), encoding="utf-8")
        os.utime(path, (at, at))

    def cache(self, name, *outputs):
        """Put the page's source in the execution cache, with these outputs for its first code cell."""
        path = self.lectures / name
        source = path.read_text(encoding="utf-8")
        if outputs:
            executed = json.loads(source)
            executed["cells"][0]["outputs"] = list(outputs)
            path.write_text(json.dumps(executed), encoding="utf-8")
        get_cache(self.folder / "_build" / ".jupyter_cache").cache_notebook_file(path, check_validity=False)
        path.write_text(source, encoding="utf-8")

    def check(self, mode="warn", patterns=DEFAULTS, started=None, **env):
        """Run the check. Gives its exit status, its count (None when unset), its log and its summary."""
        output, summary = self.folder / "output", self.folder / "summary"
        output.write_text("")
        summary.write_text("")
        run = subprocess.run(
            [sys.executable, str(ACTION / "check-warning-outputs.py"), mode, "lectures", ".",
             str(self.started) if started is None else started, *patterns],
            cwd=self.folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
            env={**os.environ, "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary), **env})
        count = re.search(r"^count=(.*)$", output.read_text(), re.M)
        return run.returncode, count and count[1], run.stdout, summary.read_text(encoding="utf-8")


def case(config=None):
    folder = tempfile.mkdtemp(dir=TMP)
    return Book(folder, config) if config is not None else Book(folder)


def check_lines():
    """What counts as a warning."""
    table = [
        ("a warning", [stream(WARNS)], DEFAULTS, 1),
        ("a class that holds a pattern", [stream("a.py:1: MatplotlibDeprecationWarning: x\n")], DEFAULTS, 1),
        ("a warning from a path with spaces and colons", [stream("C:\\my dir\\a.py:10: FutureWarning: x\n")],
         DEFAULTS, 1),
        ("a coloured warning", [stream("a.py:1: \x1b[31mFutureWarning\x1b[0m: x\n")], DEFAULTS, 1),
        ("a warning the notebook holds in pieces", [stream("a.py:1: Future"), stream(["Warning: ", "x\n"])],
         DEFAULTS, 1),
        ("a warning after a progress bar", [stream("\r 50%|##  | 1/2\ra.py:1: FutureWarning: x\n")], DEFAULTS, 1),
        ("a warning repeated in one cell", [stream(WARNS * 3)], DEFAULTS, 1),
        ("two messages in one cell", [stream(WARNS + "a.py:1: FutureWarning: another\n")], DEFAULTS, 2),
        ("a warning with an empty message", [stream("a.py:1: FutureWarning: \n")], DEFAULTS, 1),
        ("two messages of several lines", [stream(LONG_A + LONG_B)], DEFAULTS, 2),
        ("two messages that are indented", [stream(INDENTED.format(1) + INDENTED.format(2))], DEFAULTS, 2),
        ("a message of several lines, repeated", [stream(LONG_A * 2 + "\r 50%|##  | 1/2\n")], DEFAULTS, 1),
        ("a warning with no line of code, repeated before other output",
         [stream("a.py:1: FutureWarning: x\n" * 2 + "done\n")], DEFAULTS, 1),
        ("a class in no pattern", [stream("a.py:1: UserWarning: x\n")], DEFAULTS, 0),
        ("patterns that replace the defaults", [stream(WARNS + "a.py:1: UserWarning: x\n")], ["UserWarning"], 1),
        ("a warning's line on stdout", [stream(WARNS, "stdout")], DEFAULTS, 0),
        ("prose that names a class", [stream("FutureWarning: x\nsee a.py: FutureWarning: x\n")], DEFAULTS, 0),
        ("a class named in another warning's message", [stream("a.py:1: UserWarning: not a FutureWarning: x\n")],
         DEFAULTS, 0),
        ("a dict printed to stderr", [stream("{'FutureWarning': <class 'FutureWarning'>}\n")], DEFAULTS, 0),
        ("a progress bar", [stream("\r 50%|##  | 1/2 [00:01<00:01, 9.9it/s]")], DEFAULTS, 0),
        ("an execute_result", [{"output_type": "execute_result", "execution_count": 1, "metadata": {},
                                "data": {"text/plain": WARNS}}], DEFAULTS, 0),
    ]
    for name, outputs, patterns, want in table:
        book = case()
        book.page("page.md", notebook(cell(*outputs)))
        expect(f"{name}: count", book.check(patterns=patterns)[1], str(want))

    for name, text, want in (
            ("of several lines", LONG_A, "old_a() is deprecated, use new_a()"),
            ("that is indented", INDENTED.format(1), "old_1() is deprecated"),
            ("with no line of code, before other output", "a.py:1: FutureWarning: \nold_a()\ndone\n", "old_a()")):
        book = case()
        book.page("page.md", notebook(cell(stream(text))))
        _, _, log, summary = book.check()
        expect(f"a message {name}: in the annotation and the summary",
               (f"the cell printed FutureWarning: {want}. " in log, f"| FutureWarning: {want} |" in summary),
               (True, True))


def check_pages():
    """Which pages this build ran."""
    ran = notebook(cell(stream(WARNS)))

    book = case()
    book.page("page.md", ran)
    status, count, log, summary = book.check("warn")
    expect("a page just run, warn: status and count", (status, count), (0, "1"))
    expect("its annotation", "::warning file=lectures/page.md::lectures/page.md, code cell 1 (In [1]): the cell "
           "printed FutureWarning: harness: a warning. " in log, True)
    expect("its summary", "| `lectures/page.md` | 1 | FutureWarning: harness: a warning |" in summary, True)
    expect("a page just run, fail: status and count", book.check("fail")[:2], (1, "1"))
    book = case()
    book.page("page.md", notebook(cell(), cell(stream(WARNS))),
              "# Title\n\n```{code-cell} python3\n1\n```\n\n```{code-cell} python3\nf()\n```\n")
    _, _, log, summary = book.check()
    expect("the second cell's line, in the annotation and the summary",
           ("::warning file=lectures/page.md,line=7::" in log, "| 2 (line 7) |" in summary), (True, True))

    book = case()
    book.page("page.md", ran, at=NOW - 5)
    expect("a page an earlier build left: status and count", book.check("fail")[:2], (0, "0"))
    book = case()
    book.page("page.md", notebook(cell(count=None)))
    expect("a page from the execution cache: status and count", book.check("fail")[:2], (0, "0"))
    book = case()
    book.page("page.md", ran)
    (book.lectures / "page.md").unlink()
    expect("a notebook whose lecture is gone: status and count", book.check("fail")[:2], (0, "0"))

    # An .ipynb that stores its outputs is written with them in every case, so
    # the notebook alone can't tell.
    bare = notebook(cell(count=None))
    partly = notebook(cell(stream(WARNS)), cell(count=None))
    for name, config, source, want in (
            ("off", "execute_notebooks: off", ran, "0"),
            ("force", "execute_notebooks: force", ran, "1"),
            ("inline", "execute_notebooks: inline", ran, "1"),
            ("force but excluded", "execute_notebooks: force\n  exclude_patterns: ['pa*.ipynb']", ran, "0"),
            ("cache but excluded", "execute_notebooks: cache\n  exclude_patterns: ['pa*.ipynb']", ran, "0"),
            ("auto with every output stored", "execute_notebooks: auto", ran, "0"),
            ("auto with one not stored", "execute_notebooks: auto", partly, "1"),
            ("cache, with none in the cache", "execute_notebooks: cache", ran, "1"),
            ("cache, storing no outputs", "execute_notebooks: cache", bare, "1")):
        book = case(f"execute:\n  {config}\n")
        book.page("page.ipynb", ran if source is bare else source, source=source)
        expect(f"an .ipynb, {name}: count", book.check()[1], want)

    # The cache dates its record as it is made, which is now: so the build is
    # dated a minute to one side of that, and the notebook after it. The record
    # is in UTC, so the check runs 11 hours from it.
    for name, began, want in (("by this build", NOW - 60, "1"), ("by an earlier build", NOW + 60, "0")):
        book = case()
        book.page("page.ipynb", ran, source=ran, at=began + 90)
        os.utime(book.started, (began, began))
        book.cache("page.ipynb")
        expect(f"an .ipynb cached {name}: count", book.check(TZ="TEST-11")[1], want)

    # Two pages with the same code share a cache record. This build ran one of
    # them, which printed nothing, and took the other from the record.
    book = case()
    os.utime(book.started, (NOW - 60, NOW - 60))
    book.page("page.ipynb", ran, source=ran)
    book.cache("page.ipynb", stream("harness: printed now\n"))
    expect("an .ipynb from a record that another page's run made: count", book.check()[1], "0")
    # myst-nb changes the outputs of a page it ran after it makes the record:
    # with nb_merge_streams, and by glue().
    book = case()
    os.utime(book.started, (NOW - 60, NOW - 60))
    book.page("page.ipynb", notebook(cell(stream("x\n" + WARNS))), source=ran)
    book.cache("page.ipynb", stream("x\n"), stream(WARNS))
    expect("an .ipynb whose outputs changed after this build's record was made: count", book.check()[1], "1")
    # One that raised leaves no record of its own beside the others'.
    book = case()
    book.page("other.ipynb", notebook(cell(source="g()")), source=notebook(cell(source="g()")))
    book.cache("other.ipynb")
    book.page("page.ipynb", ran, source=ran)
    expect("an .ipynb with no record in a cache that holds others: count", book.check()[1], "1")

    # A skipped cell keeps what its .ipynb stores, on a page that ran.
    skipped = notebook(cell(stream("ran\n", "stdout"), source="print('ran')"),
                       cell(stream(WARNS), tags=["skip-execution"]))
    book = case()
    book.page("page.ipynb", skipped, source=skipped)
    expect("an .ipynb's cell tagged skip-execution: count", book.check()[1], "0")

    # jb build's --config names the book's settings in place of _config.yml.
    for name, args in (("--config path", "-W --config other.yml"), ("--config=path", "--config=other.yml -W"),
                       ("the last of two", "--config lectures/_config.yml --config other.yml")):
        book = case("execute:\n  execute_notebooks: off\n")
        (book.folder / "other.yml").write_text("execute:\n  execute_notebooks: force\n")
        book.page("page.ipynb", ran, source=ran)
        expect(f"an .ipynb, off in _config.yml and force in {name}: count", book.check(EXTRA_ARGS=args)[1], "1")


def check_tags():
    book = case()
    book.page("page.md", notebook(
        cell(stream(WARNS), tags=["prints-warning"]),
        *(cell(stream(WARNS), tags=[tag]) for tag in ("remove-stderr", "remove-output", "remove-cell"))))
    status, count, log, _ = book.check()
    expect("prints-warning allows, the tags that hide a cell's output don't: count", count, "3")
    expect("the allowed one is counted in the log", "1 allowed by the prints-warning tag" in log, True)
    book = case("execute:\n  execute_notebooks: cache\nsphinx:\n  config:\n    nb_output_stderr: remove\n")
    book.page("page.md", notebook(cell(stream(WARNS))))
    expect("nb_output_stderr: remove hides nothing from the check: count", book.check()[1], "1")


def check_robust():
    """With warn nothing fails the step; with fail what stops the check does."""
    ran = notebook(cell(stream(WARNS)))
    for name, written in (("cut short", '{"cells": ['), ("a list", "[]"),
                          ("with a cell of the wrong type", '{"cells": [1]}')):
        book = case()
        book.page("bad.md", written)
        book.page("good.md", ran)
        status, count, log, summary = book.check("warn")
        expect(f"a notebook {name}, warn: status and the other page's count", (status, count), (0, "1"))
        expect(f"a notebook {name}, warn: it is named", "::warning file=lectures/bad.md::" in log, True)
        expect(f"a notebook {name}, warn: in the summary", "`lectures/bad.md`" in summary, True)
        book = case()
        book.page("bad.md", written)
        status, count, log, _ = book.check("fail")
        expect(f"a notebook {name}, fail: status and count", (status, count), (1, "0"))
        expect(f"a notebook {name}, fail: it is named", "::error file=lectures/bad.md::" in log, True)

    for started in ("", "missing"):
        book = case()
        book.page("page.md", ran)
        status, count, log, _ = book.check("warn", started=started)
        expect(f"start file [{started}], warn: status and count", (status, count), (0, None))
        expect(f"start file [{started}], warn: it is said", log.startswith("::warning::"), True)
        status, count, log, _ = book.check("fail", started=started)
        expect(f"start file [{started}], fail: status and count", (status, count), (1, None))

    book = case("execute: [\n")
    book.page("page.md", ran)
    expect("a _config.yml that can't be read: status and count", book.check()[:2], (0, "1"))

    book = case()
    for path in (book.executed, book.executed.parent):
        path.rmdir()
    expect("a build that wrote no notebooks, fail: status and count", book.check("fail")[:2], (0, "0"))

    # What the notebook holds can't start a workflow command, nor fail on an
    # encoding with no bytes for it.
    book = case()
    book.page("page.md", notebook(cell(stream("a.py:1: FutureWarning: β %0A | <b>\n::error::injected\n"))))
    status, count, log, summary = book.check("warn", PYTHONIOENCODING="ascii", PYTHONUTF8="0")
    lines = log.splitlines()
    stop = next(i for i, line in enumerate(lines) if line.startswith("::stop-commands::"))
    resume = lines.index(f"::{lines[stop].split('::')[2]}::")
    expect("text that looks like a command: status and count", (status, count), (0, "1"))
    expect("it is printed only while commands are stopped",
           [stop < i < resume for i, line in enumerate(lines) if line == "::error::injected"], [True])
    expect("its annotation is escaped", "%250A | <b>" in log, True)
    expect("its table cell is escaped", "%0A \\| &lt;b&gt; |" in summary, True)

    book = case()
    book.page("page.md", notebook(*(cell(stream(f"a.py:1: FutureWarning: number {n}.\n")) for n in range(12))))
    _, count, _, summary = book.check()
    expect("twelve warnings: count, and the summary's rows", (count, summary.count("FutureWarning: number")),
           ("12", 12))


def step(name_or_id):
    action = yaml.safe_load((ACTION / "action.yml").read_text(encoding="utf-8"))
    return next(s for s in action["runs"]["steps"] if name_or_id in (s.get("id"), s.get("name")))


def run_step(name, env, path=None):
    """Run a step's script as the runner does, without the login shell. Gives status, outputs and log."""
    folder = Path(tempfile.mkdtemp(dir=TMP))
    (folder / "output").touch()
    script = folder / "script.sh"
    script.write_text(step(name)["run"], encoding="utf-8")
    environ = {**os.environ, "GITHUB_ACTION_PATH": str(ACTION), "GITHUB_OUTPUT": str(folder / "output"), **env}
    if path:
        environ["PATH"] = f"{path}:{environ['PATH']}"
    run = subprocess.run(["bash", str(script)], cwd=folder, env=environ, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, encoding="utf-8")
    outputs = dict(line.split("=", 1) for line in (folder / "output").read_text().splitlines() if "=" in line)
    return run.returncode, outputs, run.stdout


def check_steps():
    """The action's own steps: the inputs' check, and the step that runs the script."""
    # Every input the step reads, as action.yml defaults it.
    inputs = yaml.safe_load((ACTION / "action.yml").read_text(encoding="utf-8"))["inputs"]
    base = {name: inputs[match[1]].get("default", "") for name, value in step("check")["env"].items()
            if (match := re.fullmatch(r"\$\{\{ inputs\.([\w-]+) \}\}", str(value)))}
    for name, env, mode, patterns in (
            ("the defaults", {}, "warn", " ".join(DEFAULTS)),
            ("both empty", {"WARNING_OUTPUTS": "", "WARNING_PATTERNS": " \n"}, "warn", " ".join(DEFAULTS)),
            ("a list", {"WARNING_OUTPUTS": "fail", "WARNING_PATTERNS": "UserWarning\n  My_Warning2\n"}, "fail",
             "UserWarning My_Warning2")):
        status, outputs, log = run_step("check", {**base, **env})
        expect(f"inputs, {name}: status", status, 0)
        expect(f"inputs, {name}: resolved", (outputs.get("warning-mode"), outputs.get("warning-patterns")),
               (mode, patterns))
    for name, env in (
            ("warning-outputs: loud", {"WARNING_OUTPUTS": "loud"}),
            ("warning-outputs over two lines", {"WARNING_OUTPUTS": "warn\n::notice::injected"}),
            ("a pattern that is a command", {"WARNING_PATTERNS": "FutureWarning\n::notice::injected"}),
            ("a pattern with a module", {"WARNING_PATTERNS": "pandas.errors.Pandas4Warning"}),
            ("a pattern that is a glob", {"WARNING_PATTERNS": "*"})):
        status, outputs, log = run_step("check", {**base, **env})
        expect(f"inputs, {name}: refused, and nothing resolved", (status != 0, outputs), (True, {}))
        expect(f"inputs, {name}: an error and no other command",
               [line.split("::")[1].split(" ")[0] for line in log.splitlines() if line.startswith("::")], ["error"])

    # A Python that can't run the script at all.
    broken = Path(tempfile.mkdtemp(dir=TMP))
    (broken / "python").write_text("#!/bin/sh\nexit 127\n")
    (broken / "python").chmod(0o755)
    env = {"PATTERNS": "FutureWarning", "SOURCE_DIR": "lectures", "OUTPUT_DIR": ".", "STARTED": ""}
    status, _, log = run_step("warning-outputs", {**env, "MODE": "warn"}, path=broken)
    expect("no working Python, warn: status, and it is said", (status, "::warning::" in log), (0, True))
    expect("no working Python, fail: status", run_step("warning-outputs", {**env, "MODE": "fail"}, path=broken)[0],
           127)


def check_pass_through():
    action = yaml.safe_load((ROOT / "build-jupyter-cache" / "action.yml").read_text(encoding="utf-8"))
    builds = [s["with"] for s in action["runs"]["steps"] if "/build-lectures" in str(s.get("uses"))]
    expect("build-jupyter-cache's builds", len(builds), 3)
    for name in ("warning-outputs", "warning-patterns"):
        expect(f"each is passed {name}", [b.get(name) for b in builds], ["${{ inputs." + name + " }}"] * 3)


with tempfile.TemporaryDirectory() as TMP:
    for check in (check_lines, check_pages, check_tags, check_robust, check_steps, check_pass_through):
        print(f"--- {check.__name__}")
        check()
if failures:
    print(f"::error::{len(failures)} case(s) of warning-outputs failed: {'; '.join(failures)[:800]}")
    sys.exit(1)
print("✅ warning-outputs reports what a page printed in the build that ran it, and with warn fails nothing")
