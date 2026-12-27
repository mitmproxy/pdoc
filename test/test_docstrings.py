from pathlib import Path

from hypothesis import given
from hypothesis.strategies import text
import pytest

from pdoc import docstrings

# The important tests are in test_snapshot.py (and, by extension, testdata/)
# mostly some fuzzing here.


here = Path(__file__).parent.absolute()


@given(text())
def test_google(s):
    ret = docstrings.google(s)
    assert not s or ret


@given(text())
def test_numpy(s):
    ret = docstrings.numpy(s)
    assert not s or ret


@given(text())
def test_rst(s):
    ret = docstrings.rst(s, None)
    assert not s or ret


@given(text())
def test_rst_extract_options_fuzz(s):
    content, options = docstrings._rst_extract_options(s)
    assert not s or content or options


def test_convert_exception(monkeypatch):
    def raise_(*_):
        raise Exception

    monkeypatch.setattr(docstrings, "rst", raise_)
    with pytest.raises(RuntimeError, match="Docstring processing failed"):
        docstrings.convert(
            "Valid minimal docstring without in- or output.",
            "numpy",
            None,
        )


def test_rst_extract_options():
    content = (
        ":alpha: beta\n"
        ":charlie:delta:foxtrot\n"
        "rest of content\n"
        ":option ignored: as follows content\n"
    )
    content, options = docstrings._rst_extract_options(content)
    assert options == {
        "alpha": "beta",
        "charlie": "delta:foxtrot",
    }
    assert content == ("\nrest of content\n:option ignored: as follows content\n")


def test_rst_include_trim_lines():
    content = "alpha\nbeta\ncharlie\ndelta\necho"
    trimmed = docstrings._rst_include_trim(
        content, {"start-line": "2", "end-line": "4"}
    )
    assert trimmed == "charlie\ndelta"


def test_rst_include_trim_pattern():
    content = "alpha\nbeta\ncharlie\ndelta\necho"
    trimmed = docstrings._rst_include_trim(
        content, {"start-after": "beta", "end-before": "echo"}
    )
    assert trimmed == "\ncharlie\ndelta\n"


def test_rst_include_trim_start_after_applied_first():
    content = 'alpha\n"""\nbeta\ncharlie\ndelta\n"""\necho'
    trimmed = docstrings._rst_include_trim(
        content, {"start-after": '"""\n', "end-before": '"""'}
    )
    assert trimmed == "beta\ncharlie\ndelta\n"


def test_rst_include_trim_mixture():
    content = "alpha\nbeta\ncharlie\ndelta\necho"
    trimmed = docstrings._rst_include_trim(
        content, {"start-after": "beta", "end-line": "4"}
    )
    assert trimmed == "\ncharlie\ndelta"


def test_rst_include_nonexistent():
    with pytest.warns(UserWarning, match="Cannot include 'nonexistent.txt'"):
        docstrings.rst(".. include:: nonexistent.txt", None)


def test_rst_include_invalid_options():
    with pytest.warns(UserWarning, match="Failed to process include options"):
        docstrings.rst(
            ".. include:: ../README.md\n   :start-line: invalid",
            here / "test_docstrings.py",
        )


@pytest.mark.parametrize("embed", [True, False])
def test_embed_images_in_include(tmp_path, monkeypatch, embed):
    if embed:
        monkeypatch.delenv("PDOC_EMBED_IMAGES", raising=False)
    else:
        monkeypatch.setenv("PDOC_EMBED_IMAGES", "0")

    svg = '<svg xmlns="http://www.w3.org/2000/svg"/>'
    (tmp_path / "figure.svg").write_text(svg)
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "chart.svg").write_text(svg)
    (docs / "README.md").write_text("![Included](chart.svg)")
    rendered = docstrings.convert(
        "![Direct](figure.svg)\n\n.. include:: docs/README.md",
        "restructuredtext",
        tmp_path / "example.py",
    )
    if embed:
        assert rendered.count("data:image/svg+xml;base64,") == 2
    else:
        assert "![Direct](figure.svg)" in rendered
        assert "![Included](chart.svg)" in rendered
