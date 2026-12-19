from __future__ import annotations

from collections.abc import Mapping

import pytest

from pdoc.docstrings import rst
import pdoc.render
from pdoc.render_helpers import edit_url
from pdoc.render_helpers import module_candidates
from pdoc.render_helpers import possible_sources
from pdoc.render_helpers import qualname_candidates
from pdoc.render_helpers import relative_link
from pdoc.render_helpers import split_identifier
from pdoc.render_helpers import to_html


@pytest.mark.parametrize(
    "current,target,relative",
    [
        ("foo", "foo", ""),
        ("foo", "bar", "bar.html"),
        ("foo.foo", "foo", "../foo.html"),
        ("foo.foo", "bar", "../bar.html"),
        ("foo.bar", "foo.bar.baz", "bar/baz.html"),
        ("foo.bar.baz", "foo.qux.quux", "../qux/quux.html"),
    ],
)
def test_relative_link(current, target, relative):
    assert relative_link(current, target) == relative


@pytest.mark.parametrize(
    "context,candidates",
    [
        ("", ["qux"]),
        ("foo", ["foo.qux", "qux"]),
        ("foo.bar", ["foo.bar.qux", "foo.qux", "qux"]),
    ],
)
def test_qualname_candidates(context, candidates):
    assert qualname_candidates("qux", context) == candidates


@pytest.mark.parametrize(
    "identifier,current_module,candidates",
    [
        ["foo.bar.baz", "qux", ["qux", "foo", "foo.bar", "foo.bar.baz"]],
        ["foo.bar.baz", "foo.bar", ["foo.bar", "foo", "foo.bar.baz"]],
        ["foo.bar.baz", "foo", ["foo", "foo.bar", "foo.bar.baz"]],
    ],
)
def test_module_candidates(identifier, current_module, candidates):
    assert list(module_candidates(identifier, current_module)) == candidates


@pytest.mark.parametrize(
    "modulename,is_package,mapping,result",
    [
        ["demo", False, {"dem": "abc"}, None],
        [
            "demo",
            False,
            {"demo": "https://github.com/mhils/pdoc/blob/master/test/testdata/demo"},
            "https://github.com/mhils/pdoc/blob/master/test/testdata/demo.py",
        ],
        [
            "demo",
            True,
            {"demo": "https://github.com/mhils/pdoc/blob/master/test/testdata/demo/"},
            "https://github.com/mhils/pdoc/blob/master/test/testdata/demo/__init__.py",
        ],
    ],
)
def test_edit_url(
    modulename: str, is_package: bool, mapping: Mapping[str, str], result: str | None
):
    assert edit_url(modulename, is_package, mapping) == result


@pytest.mark.parametrize(
    "all_modules,fullname,result",
    [
        [["a", "a.b", "c"], "a.b.c.d", ("a.b", "c.d")],
        [["a", "a.b", "c"], "a.c.b.d", ("a", "c.b.d")],
    ],
)
def test_split_identifier(all_modules, fullname, result):
    with pytest.warns(DeprecationWarning):
        assert split_identifier(all_modules, fullname) == result


@pytest.mark.parametrize(
    "all_modules,fullname,result",
    [
        [["a"], "a.B", [("a", "B")]],
        [["a", "a.b"], "a.b", [("a.b", "")]],
        [["a"], "a", [("a", "")]],
        [["a", "a.b"], "a.b.c.d", [("a.b.c", "d"), ("a.b", "c.d")]],
    ],
)
def test_possible_sources(all_modules, fullname, result):
    assert list(possible_sources(all_modules, fullname)) == result


def test_markdown_toc():
    """
    markdown2 has this weird property that it return a str-like object with a hidden `toc_html` attr.

    It's easy to introduce a `.strip()` in there and this gets washed away, so let's test that it works properly.
    """
    assert to_html("#foo\n#bar").toc_html  # type: ignore


def test_mixed_toc():
    """
    markdown2 can handle mixed markdown and HTML headings.

    Let's test that this works as expected.
    """
    expected = [
        "<ul>",
        '  <li><a href="#foo">foo</a></li>',
        '  <li><a href="#bar">bar</a></li>',
        "</ul>",
        "",
    ]
    assert to_html("#foo\n<h1>bar</h1>").toc_html == "\n".join(expected)


@pytest.mark.parametrize(
    "md,html",
    [
        (
            "https://example.com/",
            '<p><a href="https://example.com/">https://example.com/</a></p>\n',
        ),
        (
            "<https://example.com>",
            '<p><a href="https://example.com">https://example.com</a></p>\n',
        ),
        (
            '<a href="https://example.com">link</a>',
            '<p><a href="https://example.com">link</a></p>\n',
        ),
        (
            "[link](https://example.com)",
            '<p><a href="https://example.com">link</a></p>\n',
        ),
        (
            "See the [Python home page ](https://www.python.org) for info.",
            '<p>See the <a href="https://www.python.org">Python home page </a> for info.</p>\n',
        ),
        (
            "See https://www.python.org.",
            '<p>See <a href="https://www.python.org">https://www.python.org</a>.</p>\n',
        ),
        (
            "See **https://www.python.org**.",
            "<p>See <strong>https://www.python.org</strong>.</p>\n",
        ),
    ],
)
def test_markdown_autolink(md, html):
    assert to_html(md) == html


def test_display_math(monkeypatch):
    md = r"""**Matrix**

$$
\begin{bmatrix}
a & b \\
c & d
\end{bmatrix}
$$."""
    plain = to_html(md)
    with monkeypatch.context() as m:
        m.setitem(pdoc.render.env.globals, "math", True)
        html = to_html(md)
        assert "<strong>Matrix</strong>" in html
        assert r"a &amp; b \\" in html.splitlines()
        assert "$$.</p>" in html
        assert html != plain
    assert to_html(md) == plain


def test_rst_display_math(monkeypatch):
    monkeypatch.setitem(pdoc.render.env.globals, "math", True)
    md = rst(r".. math:: \begin{align*} x &< y \end{align*}", None)
    assert to_html(md) == (
        r"<p>$$\begin{align*} x &amp;&lt; y \end{align*}$$</p>" + "\n"
    )


@pytest.mark.parametrize(
    "md",
    [
        "```\n$$\na & b\n$$\n```",
        "$$\n\n```\nexample\n```\n\n$$",
        "$$\n\n<div>example</div>\n\n$$",
        "    $$\n    a & b\n    $$",
        "$$\n**unfinished**",
        "A price of $5 and **another** of $10.",
    ],
)
def test_display_math_ignores_non_math(md, monkeypatch):
    plain = to_html(md)
    monkeypatch.setitem(pdoc.render.env.globals, "math", True)
    assert to_html(md) == plain


def test_display_math_in_list(monkeypatch):
    monkeypatch.setitem(pdoc.render.env.globals, "math", True)
    html = to_html("- item\n\n  $$\n  *x*\n  $$")
    assert html.index("*x*") < html.index("</li>")


def test_display_math_html_escaping(monkeypatch):
    monkeypatch.setitem(pdoc.render.env.globals, "math", True)
    md = r"$$a &lt; b &amp; c &gt; d <x> \& y$$"
    assert (
        to_html(md) == r"<p>$$a &lt; b &amp; c &gt; d &lt;x&gt; \&amp; y$$</p>" + "\n"
    )


@pytest.mark.parametrize(
    "example",
    [
        "The energy is $$E = mc^2\n$$",
        "`$$`",
        "``a ` $$``",
        "A lone `",
        "    echo $$",
        '>>> "$$" in s\nTrue',
        ">>> print(s)\n$$",
        "Use $$ for display math.",
    ],
)
def test_display_math_delimiter_pairing(example, monkeypatch):
    monkeypatch.setitem(pdoc.render.env.globals, "math", True)
    md = rf"""Example:

{example}

$$
a \\ b
$$

See **x** and `code`.

$$
c \\ d
$$"""
    html = to_html(md)
    assert "<p>See <strong>x</strong> and <code>code</code>.</p>" in html
    assert r"a \\ b" in html.splitlines()
    assert r"c \\ d" in html.splitlines()
