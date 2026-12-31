import json
from pathlib import Path
import shutil
import subprocess

import pytest

from pdoc import search
import pdoc.doc
import pdoc.render

here = Path(__file__).parent


def test_node_executable(monkeypatch):
    monkeypatch.setattr(
        shutil, "which", lambda x: "/usr/bin/nodejs" if x == "nodejs" else None
    )
    search.node_executable.cache_clear()
    assert search.node_executable() == "nodejs"

    monkeypatch.setattr(
        shutil, "which", lambda x: "/usr/bin/node" if x == "node" else None
    )
    search.node_executable.cache_clear()
    assert search.node_executable() == "node"

    monkeypatch.setattr(shutil, "which", lambda _: None)
    search.node_executable.cache_clear()
    assert search.node_executable() is None


def test_precompile_index(monkeypatch, capsys):
    docs = [
        {
            "fullname": "test.Test",
            "modulename": "test",
            "qualname": "Test",
            "type": "class",
            "doc": "a" * 3 * 1024 * 1024,  # we only warn if index size is meaningful.
        }
    ]
    raw = json.dumps(docs)
    compile_js = here / ".." / "pdoc" / "templates" / "build-search-index.js"

    monkeypatch.setattr(subprocess, "check_output", lambda *_, **__: '{"foo": 42}')
    monkeypatch.setattr(search, "node_executable", lambda: "nodejs")
    assert (
        search.precompile_index(docs, compile_js)
        == '{"foo": 42, "_isPrebuiltIndex": true}'
    )

    monkeypatch.setattr(search, "node_executable", lambda: None)
    assert search.precompile_index(docs, compile_js) == raw

    def _raise(*_, **__):
        raise subprocess.CalledProcessError(-1, ["cmd"], b"nodejs error")

    monkeypatch.setattr(search, "node_executable", lambda: "node")
    monkeypatch.setattr(subprocess, "check_output", _raise)
    assert search.precompile_index(docs, compile_js) == raw
    out = capsys.readouterr().out
    assert "pdoc failed to precompile the search index" in out
    assert "Node.js Output" in out


@pytest.mark.parametrize("precompiled", [False, True])
def test_search_word_separated_identifiers(tmp_path, monkeypatch, precompiled):
    node = shutil.which("nodejs") or shutil.which("node")
    if node is None:
        pytest.skip("Node.js required for executing the search index")

    source = tmp_path / "search_fixture.py"
    source.write_text(
        '''def fooBarFunction():
    """Return the selected item."""

def foo_bar_function():
    """Return another item."""

def foo_bar_function_helper():
    """Helper related to other tasks."""

def unrelated():
    """foo bar function"""

def HTTPServer():
    """Return the server."""
''',
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    module = pdoc.doc.Module.from_name("search_fixture")
    docs = search.make_index(
        {module.modulename: module},
        lambda item: not item.name.startswith("_"),
        "markdown",
    )
    if precompiled:
        monkeypatch.setattr(search, "node_executable", lambda: node)
        compile_js = here / ".." / "pdoc" / "templates" / "build-search-index.js"
        index = search.precompile_index(docs, compile_js)
        assert json.loads(index)["_isPrebuiltIndex"]
    else:
        index = json.dumps(docs)
    js = pdoc.render.env.get_template("search.js.jinja2").render(search_index=index)
    output = subprocess.check_output(
        [
            node,
            "-e",
            """
const vm = require("node:vm"), fs = require("node:fs");
const ctx = {window: {}, console: {info(){}, time(){}, timeEnd(){}}};
vm.runInNewContext(fs.readFileSync(0, "utf8"), ctx);
const queries = ["foo bar function", "fooBarFunction", "HTTP server", "unknown query", "search fixture"];
const results = queries.map(q => ctx.window.pdocSearch(q).map(r => r.ref));
console.log(JSON.stringify(results));
""",
        ],
        input=js.encode(),
    )
    spaced, exact, acronym, unknown, module_query = json.loads(output)
    assert set(spaced[:2]) == {
        "search_fixture.fooBarFunction",
        "search_fixture.foo_bar_function",
    }
    assert "search_fixture.foo_bar_function_helper" in spaced[2:]
    assert "search_fixture.unrelated" in spaced[2:]
    assert len(spaced) == len(set(spaced))
    assert exact[0] == "search_fixture.fooBarFunction"
    assert acronym[0] == "search_fixture.HTTPServer"
    assert not unknown
    assert "search_fixture" in module_query
