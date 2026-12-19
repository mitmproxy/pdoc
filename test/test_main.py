from pathlib import Path
from unittest.mock import call
from unittest.mock import patch
import warnings

import pytest

from pdoc import pdoc
from pdoc.__main__ import _nicer_showwarning
from pdoc.__main__ import cli

here = Path(__file__).parent


def test_cli(capsys, tmp_path):
    cli([str(here / "testdata" / "demo_long.py"), "-o", str(tmp_path)])
    assert (tmp_path / "demo_long.html").read_text().startswith("<!doctype html>")
    assert (tmp_path / "index.html").read_text().startswith("<!doctype html>")

    with pytest.raises(SystemExit, match="1"):
        cli([])
    assert capsys.readouterr().out.startswith("usage:")


def test_cli_version(capsys):
    cli(["--version"])
    assert "pdoc:" in capsys.readouterr().out


def test_cli_web(capsys):
    with patch("pdoc.web.open_browser") as open_browser:
        with patch(
            "pdoc.web.DocServer.serve_forever", side_effect=KeyboardInterrupt
        ) as serve_forever:
            cli([str(here / "testdata" / "demopackage" / "_child_d.py")])
    assert open_browser.call_args[0][0].startswith("http://localhost")
    assert serve_forever.call_args == call()
    assert capsys.readouterr().out.startswith("pdoc server ready")


def test_cli_web_port_used(capsys):
    with patch("pdoc.web.DocServer", side_effect=OSError):
        with pytest.raises(SystemExit, match="1"):
            cli(["dataclasses"])
    assert "Cannot start web server" in capsys.readouterr().out


def test_api(tmp_path):
    assert pdoc(here / "testdata" / "demo_long.py").startswith("<!doctype html>")

    with pytest.raises(ValueError, match="No modules found matching spec"):
        with pytest.warns(UserWarning, match="Cannot find spec"):
            pdoc(here / "notfound.py")

    with pytest.raises(RuntimeError, match="Error importing"):
        pdoc(here / "testdata" / "import_err_simple.py")

    # temporarily insert syntax error - we don't leave it permanently to not confuse mypy, flake8 and black.
    f = here / "syntax_err" / "syntax_err.py"
    f.write_bytes(b"class")
    try:
        with pytest.raises(RuntimeError, match="Error importing"):
            pdoc(here / "syntax_err", output_directory=tmp_path)
    finally:
        f.write_bytes(b"# syntax error will be inserted by test here\n")


def test_backported_type_alias(tmp_path):
    typing_extensions = pytest.importorskip("typing_extensions")
    if not hasattr(typing_extensions, "TypeAliasType"):
        pytest.skip("typing_extensions does not provide TypeAliasType")

    module = tmp_path / "backported_alias.py"
    module.write_text(
        "from typing_extensions import TypeAliasType\n"
        'Value = TypeAliasType("Value", str | bytes)\n'
        'example: Value = "sample"\n'
        "def convert(value: Value) -> str: ...\n",
        encoding="utf-8",
    )

    consumer = tmp_path / "alias_consumer.py"
    consumer.write_text(
        "import backported_alias\nclass Value: ...\nitem: backported_alias.Value\n",
        encoding="utf-8",
    )

    cli(
        [
            str(module),
            str(consumer),
            "--no-show-source",
            "--no-search",
            "-o",
            str(tmp_path),
        ]
    )
    usage = (tmp_path / "alias_consumer.html").read_text(encoding="utf-8")
    assert 'href="backported_alias.html#Value">backported_alias.Value</a>' in usage
    html = (tmp_path / "backported_alias.html").read_text(encoding="utf-8")
    assert '<span class="def">type</span> <span class="name">Value</span>' in html
    assert '<span class="default_value">str | bytes</span>' in html
    assert 'class="annotation">: <a href="#Value">Value</a>' in html
    assert '<span class="n">Value</span></span>' in html


def test_patch_showwarnings(capsys, monkeypatch):
    monkeypatch.setattr(warnings, "showwarning", _nicer_showwarning)

    warnings.warn("test")
    assert capsys.readouterr().err.startswith("Warn: test (")

    warnings.warn("test", RuntimeWarning)
    assert capsys.readouterr().err == "Warn: test\n"

    warnings.warn("test", SyntaxWarning)
    assert capsys.readouterr().err.startswith("SyntaxWarning: test (")
