from textwrap import dedent
from typing import Annotated
from typing import get_origin

import pdoc


def test_pydantic_field_annotation(tmp_path):
    model = tmp_path / "field_annotations.py"
    model.write_text(
        dedent(
            '''
            from typing import Annotated, ClassVar

            from pydantic import AfterValidator, BaseModel


            def _validate(value: bytes) -> bytes:
                return value


            class Record(BaseModel):
                payload: Annotated[bytes, AfterValidator(_validate)]
                """The validated payload."""

                reference: bytes
                """An ordinary field."""

                kind: Annotated[ClassVar[str], "class metadata"] = "record"
                """A class variable outside the Pydantic fields."""


            class Plain:
                payload: Annotated[bytes, "plain metadata"]
                """A non-Pydantic annotation."""
            '''
        ),
        encoding="utf-8",
    )

    html = pdoc.pdoc(model)

    def field_header(name):
        return html.split(f'id="{name}" class="classattr">', 1)[1].split("</div>", 1)[0]

    assert '<span class="annotation">: bytes</span>' in field_header("Record.payload")
    assert '<span class="annotation">: bytes</span>' in field_header("Record.reference")
    assert "class metadata" in field_header("Record.kind")
    assert "plain metadata" in field_header("Plain.payload")

    payload = pdoc.doc.Module.from_name("field_annotations").get("Record.payload")
    assert isinstance(payload, pdoc.doc.Variable)
    assert get_origin(payload.annotation) is Annotated
