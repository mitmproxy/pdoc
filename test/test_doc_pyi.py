import __future__

from pathlib import Path
import sys
import types
from unittest import mock

import pytest

from pdoc import doc
from pdoc import doc_pyi

here = Path(__file__).parent.absolute()


def test_type_stub_mismatch():
    def foo_func():
        """I'm a func"""

    class foo_cls:
        """I'm a cls"""

    target = types.ModuleType("test")
    target.__dict__["foo"] = foo_func
    target.__dict__["__all__"] = ["foo"]

    stub = types.ModuleType("test")
    stub.__dict__["foo"] = foo_cls
    stub.__dict__["__all__"] = ["foo"]

    with pytest.warns(UserWarning, match="Error processing type stub"):
        doc_pyi._patch_doc(doc.Module(target), doc.Module(stub))


def test_invalid_stub_file(monkeypatch):
    monkeypatch.setattr(
        doc_pyi, "find_stub_file", lambda m: here / "import_err/err/__init__.py"
    )
    with pytest.warns(
        UserWarning, match=r"Error parsing type stubs[\s\S]+RuntimeError"
    ):
        _ = doc.Module(doc).members


def test_stub_forward_references(tmp_path, monkeypatch):
    stub_file = tmp_path / "stub_fwd_ref_mod.pyi"
    stub_file.write_text(
        "top_var: Later\n"
        "class Early:\n"
        "    field: Later\n"
        "    def format(self, arg: Later) -> Later: ...\n"
        "class Later: ...\n",
        encoding="utf-8",
    )

    loader = doc_pyi._StubFileLoader("stub_fwd_ref_mod", str(stub_file))
    code = loader.get_code("stub_fwd_ref_mod")
    assert code.co_flags & __future__.annotations.compiler_flag

    # Verify postponed string annotations (even on Python 3.14 PEP 649) and resolution
    imported_stub = doc_pyi._import_stub_file("stub_fwd_ref_mod", stub_file)
    assert imported_stub.Early.format.__annotations__["return"] == "Later"
    assert not (tmp_path / "__pycache__").exists()

    real_mod = types.ModuleType("stub_fwd_ref_mod")

    class Early:
        field = None

        def format(self, arg):
            pass

    class Later:
        pass

    Early.__module__ = "stub_fwd_ref_mod"
    Later.__module__ = "stub_fwd_ref_mod"
    real_mod.__dict__.update(
        {
            "top_var": None,
            "Early": Early,
            "Later": Later,
            "__all__": ["top_var", "Early", "Later"],
        }
    )

    monkeypatch.setattr(doc_pyi, "find_stub_file", lambda _m: stub_file)
    with mock.patch.dict(sys.modules, {"stub_fwd_ref_mod": real_mod}):
        mod_doc = doc.Module(real_mod)
        early_doc = mod_doc.members["Early"]
        assert isinstance(early_doc, doc.Class)
        format_doc = early_doc.members["format"]
        assert isinstance(format_doc, doc.Function)
        assert isinstance(format_doc.signature.return_annotation, type)
        assert format_doc.signature.return_annotation.__name__ == "Later"
        assert format_doc.signature.return_annotation.__module__ == "stub_fwd_ref_mod"
        arg_ann = format_doc.signature.parameters["arg"].annotation
        assert isinstance(arg_ann, type) and arg_ann.__name__ == "Later"
        top_ann = mod_doc.members["top_var"].annotation
        assert isinstance(top_ann, type) and top_ann.__name__ == "Later"
        field_ann = early_doc.members["field"].annotation
        assert isinstance(field_ann, type) and field_ann.__name__ == "Later"
