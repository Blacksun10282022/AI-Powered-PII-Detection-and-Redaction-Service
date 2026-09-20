import subprocess
import sys
import types
import zipfile
from io import BytesIO

import pytest
from backend.document_ingestion import DocumentIngestionError, parse_document_bytes, reset_ocr_pipelines_for_tests
from backend.settings import Settings


def test_parse_text_document_builds_model_text() -> None:
    document = parse_document_bytes(
        b"Student ID 540123456\nemail jane@sydney.edu.au",
        filename="note.txt",
        content_type="text/plain",
        settings=Settings(),
    )

    assert document.parser == "text"
    assert "540123456" in document.text
    assert document.elements[0].start == 0


def test_parse_docx_extracts_paragraphs_and_tables() -> None:
    content = _minimal_docx(
        """
        <w:p><w:r><w:t>Student ID 540123456</w:t></w:r></w:p>
        <w:tbl>
          <w:tr>
            <w:tc><w:p><w:r><w:t>Name</w:t></w:r></w:p></w:tc>
            <w:tc><w:p><w:r><w:t>Jane</w:t></w:r></w:p></w:tc>
          </w:tr>
        </w:tbl>
        """
    )

    document = parse_document_bytes(
        content,
        filename="sample.docx",
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        settings=Settings(),
    )

    assert document.parser == "docx"
    assert "Student ID 540123456" in document.text
    assert "Name | Jane" in document.text
    assert [element.type for element in document.elements] == ["paragraph", "table"]


def test_parse_image_uses_paddleocr_pp_structure(monkeypatch) -> None:
    class FakeResult:
        markdown = {"markdown_texts": "Scanned Student ID 540123456"}
        json = {"res": {"page_index": 0}}

    class FakePPStructureV3:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def predict(self, input):
            assert input.endswith(".png")
            return [FakeResult()]

    reset_ocr_pipelines_for_tests()
    monkeypatch.setitem(sys.modules, "paddleocr", types.SimpleNamespace(PPStructureV3=FakePPStructureV3))

    document = parse_document_bytes(
        b"fake image bytes",
        filename="scan.png",
        content_type="image/png",
        settings=Settings(document_ocr_engine="pp_structurev3", document_ocr_subprocess=False),
    )

    assert document.parser == "paddleocr_pp_structurev3"
    assert document.text == "[Page 1]\nScanned Student ID 540123456"
    assert document.elements[0].page_no == 1
    assert document.metadata["quality"]["char_count"] == len(document.text)


def test_parse_image_times_out_ocr_subprocess(monkeypatch) -> None:
    def raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="ocr", timeout=1)

    monkeypatch.setattr(subprocess, "run", raise_timeout)

    with pytest.raises(DocumentIngestionError, match="timed out"):
        parse_document_bytes(
            b"fake image bytes",
            filename="scan.png",
            content_type="image/png",
            settings=Settings(document_ocr_timeout_seconds=1),
        )


def _minimal_docx(body_inner_xml: str) -> bytes:
    document_xml = f"""
    <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
      <w:body>
        {body_inner_xml}
      </w:body>
    </w:document>
    """
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", document_xml)
    return buffer.getvalue()
