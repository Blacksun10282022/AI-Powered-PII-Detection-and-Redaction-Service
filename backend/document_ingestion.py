from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from .schemas import DocumentElement, ParsedDocument
from .settings import Settings

TEXT_SUFFIXES = {".txt", ".text", ".md", ".csv", ".json", ".jsonl", ".yaml", ".yml", ".log"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
PDF_SUFFIXES = {".pdf"}
DOCX_SUFFIXES = {".docx"}

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
WORD_NAMESPACE = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PADDLEX_CACHE_HOME = REPO_ROOT / ".paddlex"

_PP_STRUCTURE_PIPELINE: Any | None = None
_PADDLE_OCR_PIPELINE: Any | None = None


class DocumentIngestionError(ValueError):
    pass


class UnsupportedDocumentTypeError(DocumentIngestionError):
    pass


class OCRUnavailableError(DocumentIngestionError):
    pass


class DocumentQualityError(DocumentIngestionError):
    pass


@dataclass(frozen=True)
class RawDocumentElement:
    type: str
    text: str
    page_no: int | None = None
    bbox: list[float] | None = None
    confidence: float | None = None


def parse_document_bytes(
    content: bytes,
    filename: str,
    content_type: str | None,
    settings: Settings,
) -> ParsedDocument:
    if not content:
        raise DocumentIngestionError("Uploaded document is empty.")
    if len(content) > settings.document_max_bytes:
        raise DocumentIngestionError(
            f"Uploaded document is {len(content)} bytes, above DOCUMENT_MAX_BYTES={settings.document_max_bytes}."
        )

    suffix = _infer_suffix(filename, content_type)
    normalized_content_type = content_type or _content_type_for_suffix(suffix)

    if suffix in TEXT_SUFFIXES:
        elements = [RawDocumentElement(type="text", text=_decode_text(content))]
        return _build_parsed_document(filename, normalized_content_type, "text", elements, {"extension": suffix})

    if suffix in DOCX_SUFFIXES:
        elements = _parse_docx(content)
        return _build_parsed_document(filename, normalized_content_type, "docx", elements, {"extension": suffix})

    if suffix in PDF_SUFFIXES and settings.document_pdf_text_first:
        elements = _parse_pdf_text(content)
        if elements:
            try:
                return _build_parsed_document(
                    filename,
                    normalized_content_type,
                    "pdf_text_pypdfium2",
                    elements,
                    {"extension": suffix, "pdf_text_first": True},
                    min_text_chars=settings.document_min_text_chars,
                )
            except DocumentQualityError:
                pass

    if suffix in PDF_SUFFIXES or suffix in IMAGE_SUFFIXES:
        return _parse_with_paddle(content, filename, normalized_content_type, suffix, settings)

    raise UnsupportedDocumentTypeError(
        f"Unsupported document type for {filename!r}. Supported: txt, docx, pdf, png, jpg, jpeg, bmp, tif, tiff, webp."
    )


def reset_ocr_pipelines_for_tests() -> None:
    global _PADDLE_OCR_PIPELINE, _PP_STRUCTURE_PIPELINE
    _PADDLE_OCR_PIPELINE = None
    _PP_STRUCTURE_PIPELINE = None


def _parse_docx(content: bytes) -> list[RawDocumentElement]:
    try:
        with tempfile.TemporaryFile() as buffer:
            buffer.write(content)
            buffer.seek(0)
            with zipfile.ZipFile(buffer) as archive:
                document_xml = archive.read("word/document.xml")
    except (KeyError, zipfile.BadZipFile) as exc:
        raise DocumentIngestionError("DOCX could not be read as a Word document.") from exc

    root = ElementTree.fromstring(document_xml)
    body = root.find(_word_tag("body"))
    if body is None:
        raise DocumentIngestionError("DOCX document body is missing.")

    elements: list[RawDocumentElement] = []
    for node in list(body):
        local_name = _local_name(node.tag)
        if local_name == "p":
            text = _extract_docx_text(node)
            if text:
                elements.append(RawDocumentElement(type="paragraph", text=text))
        elif local_name == "tbl":
            rows = []
            for row in node.findall(f".//{_word_tag('tr')}"):
                cells = []
                for cell in row.findall(f"./{_word_tag('tc')}"):
                    cell_text = _extract_docx_text(cell)
                    if cell_text:
                        cells.append(cell_text)
                if cells:
                    rows.append(" | ".join(cells))
            if rows:
                elements.append(RawDocumentElement(type="table", text="\n".join(rows)))

    if not elements:
        raise DocumentIngestionError("DOCX did not contain extractable text.")
    return elements


def _parse_pdf_text(content: bytes) -> list[RawDocumentElement]:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return []

    with tempfile.NamedTemporaryFile(prefix="cs45_pdf_", suffix=".pdf", delete=False) as handle:
        handle.write(content)
        temp_path = Path(handle.name)

    elements: list[RawDocumentElement] = []
    try:
        document = pdfium.PdfDocument(str(temp_path))
        for page_index in range(len(document)):
            page = document[page_index]
            text_page = page.get_textpage()
            text = text_page.get_text_range().strip()
            if text:
                elements.append(RawDocumentElement(type="pdf_text", text=text, page_no=page_index + 1))
            text_page.close()
            page.close()
        document.close()
    except Exception:
        return []
    finally:
        temp_path.unlink(missing_ok=True)
    return elements


def _parse_with_paddle(
    content: bytes,
    filename: str,
    content_type: str,
    suffix: str,
    settings: Settings,
) -> ParsedDocument:
    with tempfile.NamedTemporaryFile(prefix="cs45_doc_", suffix=suffix, delete=False) as handle:
        handle.write(content)
        temp_path = Path(handle.name)

    attempts = []
    try:
        for engine in _ocr_engine_order(settings, suffix):
            try:
                result = _run_ocr_engine(temp_path, suffix, engine, settings)
                metadata = {
                    "extension": suffix,
                    "ocr_engine": engine,
                    "ocr_device": settings.document_ocr_device,
                    "ocr_attempts": attempts + [{"engine": engine, "status": "ok"}],
                    **result["metadata"],
                }
                return _build_parsed_document(
                    filename,
                    content_type,
                    result["parser"],
                    result["elements"],
                    metadata,
                    min_text_chars=settings.document_min_text_chars,
                )
            except DocumentIngestionError as exc:
                attempts.append({"engine": engine, "status": "error", "error": str(exc)})

        raise DocumentIngestionError(
            "All OCR engines failed: "
            + "; ".join(f"{item['engine']}={item['error']}" for item in attempts)
        )
    finally:
        temp_path.unlink(missing_ok=True)


def parse_ocr_path_for_worker(input_path: Path, suffix: str, engine: str, settings: Settings) -> dict[str, Any]:
    result = _run_ocr_engine_direct(input_path, suffix, engine, settings)
    return {
        "parser": result["parser"],
        "metadata": result["metadata"],
        "elements": [asdict(element) for element in result["elements"]],
    }


def _run_ocr_engine(input_path: Path, suffix: str, engine: str, settings: Settings) -> dict[str, Any]:
    if settings.document_ocr_subprocess and settings.document_ocr_timeout_seconds > 0:
        return _run_ocr_engine_subprocess(input_path, suffix, engine, settings)
    return _run_ocr_engine_direct(input_path, suffix, engine, settings)


def _run_ocr_engine_subprocess(input_path: Path, suffix: str, engine: str, settings: Settings) -> dict[str, Any]:
    env = os.environ.copy()
    repo_root = str(REPO_ROOT)
    env["PYTHONPATH"] = repo_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    _ensure_paddlex_cache_env(env)
    command = [
        sys.executable,
        "-m",
        "backend.document_ocr_worker",
        "--input-path",
        str(input_path),
        "--suffix",
        suffix,
        "--engine",
        engine,
    ]

    try:
        completed = subprocess.run(
            command,
            check=False,
            cwd=repo_root,
            env=env,
            capture_output=True,
            text=True,
            timeout=settings.document_ocr_timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise DocumentIngestionError(
            f"OCR engine {engine!r} timed out after {settings.document_ocr_timeout_seconds:.0f}s."
        ) from exc

    if completed.returncode != 0:
        detail = _tail_text((completed.stderr or completed.stdout).strip())
        raise DocumentIngestionError(f"OCR engine {engine!r} failed: {detail}")

    payload = _extract_worker_payload(completed.stdout)
    metadata = dict(payload.get("metadata", {}))
    metadata["subprocess"] = True
    return {
        "parser": payload["parser"],
        "metadata": metadata,
        "elements": [RawDocumentElement(**item) for item in payload.get("elements", [])],
    }


def _run_ocr_engine_direct(input_path: Path, suffix: str, engine: str, settings: Settings) -> dict[str, Any]:
    if suffix in PDF_SUFFIXES:
        return _run_rendered_pdf_ocr_engine(input_path, engine, settings)
    return _run_image_ocr_engine_direct(input_path, suffix, engine, settings)


def _run_rendered_pdf_ocr_engine(input_path: Path, engine: str, settings: Settings) -> dict[str, Any]:
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise OCRUnavailableError("pypdfium2 is required to OCR image-only PDFs.") from exc

    elements: list[RawDocumentElement] = []
    parser = ""

    with tempfile.TemporaryDirectory(prefix="cs45_pdf_ocr_") as temp_dir:
        temp_root = Path(temp_dir)
        try:
            document = pdfium.PdfDocument(str(input_path))
            page_count = len(document)
            for page_index in range(page_count):
                page = document[page_index]
                bitmap = page.render(scale=2.0)
                image_path = temp_root / f"page_{page_index + 1}.png"
                bitmap.to_pil().save(image_path)
                page.close()

                result = _run_image_ocr_engine_direct(image_path, ".png", engine, settings)
                parser = result["parser"]
                for element in result["elements"]:
                    elements.append(
                        RawDocumentElement(
                            type=element.type,
                            text=element.text,
                            page_no=page_index + 1,
                            bbox=element.bbox,
                            confidence=element.confidence,
                        )
                    )
            document.close()
        except DocumentIngestionError:
            raise
        except Exception as exc:
            raise DocumentIngestionError(f"PDF OCR rendering failed: {exc}") from exc

    if not elements:
        raise DocumentIngestionError("Rendered PDF OCR did not return extractable text.")

    return {
        "parser": f"{parser}_pdf_rendered",
        "elements": elements,
        "metadata": {
            "subprocess": False,
            "source_extension": ".pdf",
            "pdf_ocr_rendered": True,
        },
    }


def _run_image_ocr_engine_direct(input_path: Path, suffix: str, engine: str, settings: Settings) -> dict[str, Any]:
    normalized = _normalize_ocr_engine(engine)
    if normalized == "pp_structurev3":
        elements = _parse_with_pp_structure(input_path, settings)
        parser = "paddleocr_pp_structurev3"
    elif normalized == "paddleocr":
        elements = _parse_with_general_paddleocr(input_path, settings)
        parser = "paddleocr"
    else:
        raise DocumentIngestionError(
            "DOCUMENT_OCR_ENGINE must be 'auto', 'pp_structurev3', 'paddleocr', or a comma-separated list. "
            f"Current value: {engine!r}."
        )

    return {
        "parser": parser,
        "elements": elements,
        "metadata": {
            "subprocess": False,
            "source_extension": suffix,
        },
    }


def _ocr_engine_order(settings: Settings, suffix: str) -> list[str]:
    requested = _split_engines(settings.document_ocr_engine)
    if not requested or requested == ["auto"]:
        requested = ["paddleocr"]

    expanded: list[str] = []
    for engine in requested + _split_engines(settings.document_ocr_fallback_engines):
        normalized = _normalize_ocr_engine(engine)
        if normalized == "auto":
            normalized = "paddleocr"
        if normalized not in expanded:
            expanded.append(normalized)

    if not expanded:
        expanded.append("paddleocr")
    return expanded


def _split_engines(value: str) -> list[str]:
    return [item.strip().lower() for item in value.split(",") if item.strip()]


def _normalize_ocr_engine(engine: str) -> str:
    normalized = engine.strip().lower()
    if normalized in {"pp-structurev3", "pp_structure", "structure"}:
        return "pp_structurev3"
    if normalized in {"ocr", "general", "general_ocr"}:
        return "paddleocr"
    return normalized


def _extract_worker_payload(stdout: str) -> dict[str, Any]:
    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if not stripped.startswith("{"):
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            return payload
    raise DocumentIngestionError("OCR worker did not return JSON output.")


def _tail_text(text: str, max_chars: int = 1200) -> str:
    if not text:
        return "no error output"
    return text[-max_chars:]


def _raw_elements_from_payload(items: Sequence[Mapping[str, Any]]) -> list[RawDocumentElement]:
    return [
        RawDocumentElement(
            type=str(item.get("type") or "ocr_line"),
            text=str(item.get("text") or ""),
            page_no=item.get("page_no") if isinstance(item.get("page_no"), int) else None,
            bbox=_float_list_or_none(item.get("bbox")),
            confidence=_float_or_none(item.get("confidence")),
        )
        for item in items
    ]


def _float_list_or_none(value: Any) -> list[float] | None:
    if not isinstance(value, Sequence) or isinstance(value, bytes | bytearray | str):
        return None
    try:
        return [float(item) for item in value]
    except (TypeError, ValueError):
        return None


def _float_or_none(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _pp_structure_kwargs(settings: Settings) -> dict[str, Any]:
    kwargs = _paddle_common_kwargs(settings)
    kwargs.update(
        {
            "use_table_recognition": settings.document_ocr_use_table_recognition,
            "use_formula_recognition": settings.document_ocr_use_formula_recognition,
            "use_chart_recognition": settings.document_ocr_use_chart_recognition,
            "use_region_detection": settings.document_ocr_use_region_detection,
        }
    )
    return kwargs


def _document_quality(text: str, elements: list[DocumentElement]) -> dict[str, Any]:
    confidences = [element.confidence for element in elements if element.confidence is not None]
    replacement_chars = text.count("\ufffd")
    return {
        "char_count": len(text),
        "non_whitespace_char_count": sum(1 for char in text if not char.isspace()),
        "element_count": len(elements),
        "avg_confidence": sum(confidences) / len(confidences) if confidences else None,
        "min_confidence": min(confidences) if confidences else None,
        "replacement_char_count": replacement_chars,
        "replacement_char_ratio": replacement_chars / len(text) if text else 0.0,
    }


def _validate_document_quality(text: str, min_text_chars: int) -> None:
    if len(text.strip()) < min_text_chars:
        raise DocumentQualityError(
            f"Parsed document text is too short: {len(text.strip())} chars, minimum is {min_text_chars}."
        )


def _parse_with_pp_structure(input_path: Path, settings: Settings) -> list[RawDocumentElement]:
    pipeline = _get_pp_structure_pipeline(settings)
    try:
        output = list(pipeline.predict(input=str(input_path)))
    except TypeError:
        output = list(pipeline.predict(str(input_path)))

    markdown_elements = _elements_from_markdown_results(output)
    if markdown_elements:
        return markdown_elements

    ocr_elements = _elements_from_ocr_results(output)
    if ocr_elements:
        return ocr_elements

    raise DocumentIngestionError("PaddleOCR PP-StructureV3 did not return extractable text.")


def _parse_with_general_paddleocr(input_path: Path, settings: Settings) -> list[RawDocumentElement]:
    ocr = _get_general_paddleocr_pipeline(settings)
    try:
        output = list(ocr.predict(input=str(input_path)))
    except TypeError:
        output = list(ocr.predict(str(input_path)))

    elements = _elements_from_ocr_results(output)
    if not elements:
        raise DocumentIngestionError("PaddleOCR did not return extractable text.")
    return elements


def _get_pp_structure_pipeline(settings: Settings) -> Any:
    global _PP_STRUCTURE_PIPELINE
    if _PP_STRUCTURE_PIPELINE is not None:
        return _PP_STRUCTURE_PIPELINE

    _ensure_paddlex_cache_env()
    try:
        from paddleocr import PPStructureV3
    except ImportError as exc:
        raise OCRUnavailableError(
            "PaddleOCR PP-StructureV3 is not installed. Install OCR dependencies with "
            "`pip install -r requirements.txt`."
        ) from exc

    kwargs = _pp_structure_kwargs(settings)
    _PP_STRUCTURE_PIPELINE = PPStructureV3(**kwargs)
    return _PP_STRUCTURE_PIPELINE


def _get_general_paddleocr_pipeline(settings: Settings) -> Any:
    global _PADDLE_OCR_PIPELINE
    if _PADDLE_OCR_PIPELINE is not None:
        return _PADDLE_OCR_PIPELINE

    _ensure_paddlex_cache_env()
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise OCRUnavailableError(
            "PaddleOCR is not installed. Install OCR dependencies with `pip install -r requirements.txt`."
        ) from exc

    kwargs = _paddle_common_kwargs(settings)
    _PADDLE_OCR_PIPELINE = PaddleOCR(**kwargs)
    return _PADDLE_OCR_PIPELINE


def _paddle_common_kwargs(settings: Settings) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "use_doc_orientation_classify": settings.document_ocr_use_doc_orientation_classify,
        "use_doc_unwarping": settings.document_ocr_use_doc_unwarping,
        "use_textline_orientation": settings.document_ocr_use_textline_orientation,
    }
    if settings.document_ocr_device:
        kwargs["device"] = settings.document_ocr_device
    if settings.document_ocr_lang:
        kwargs["lang"] = settings.document_ocr_lang
    if settings.document_ocr_text_det_limit_side_len:
        kwargs["text_det_limit_side_len"] = settings.document_ocr_text_det_limit_side_len
    return kwargs


def _ensure_paddlex_cache_env(env: dict[str, str] | None = None) -> None:
    target = env if env is not None else os.environ
    target.setdefault("PADDLE_PDX_CACHE_HOME", str(DEFAULT_PADDLEX_CACHE_HOME))
    target.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")


def _elements_from_markdown_results(results: Sequence[Any]) -> list[RawDocumentElement]:
    elements: list[RawDocumentElement] = []
    for index, result in enumerate(results, start=1):
        markdown = getattr(result, "markdown", None)
        text = _markdown_to_text(markdown)
        if text:
            page_no = _page_no_from_result(result, index)
            elements.append(RawDocumentElement(type="markdown", text=text, page_no=page_no))
    return elements


def _markdown_to_text(markdown: Any) -> str:
    if isinstance(markdown, str):
        return markdown.strip()
    if not isinstance(markdown, Mapping):
        return ""

    for key in ("markdown_texts", "markdown_text", "markdown", "text", "content"):
        value = markdown.get(key)
        text = _stringify_text_value(value)
        if text:
            return text
    return ""


def _elements_from_ocr_results(results: Sequence[Any]) -> list[RawDocumentElement]:
    elements: list[RawDocumentElement] = []
    for index, result in enumerate(results, start=1):
        mapping = _result_mapping(result)
        page_no = _page_no_from_result(result, index)
        elements.extend(_elements_from_ocr_mapping(mapping, page_no))
    return elements


def _elements_from_ocr_mapping(mapping: Mapping[str, Any], page_no: int | None) -> list[RawDocumentElement]:
    payload = mapping.get("res", mapping)
    if not isinstance(payload, Mapping):
        return []

    candidates = [payload]
    for key in ("overall_ocr_res", "ocr_res", "general_ocr_res"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            candidates.insert(0, value)

    for candidate in candidates:
        texts = _first_list_value(candidate, "rec_texts", "texts")
        if not texts:
            continue
        scores = _first_list_value(candidate, "rec_scores", "scores")
        boxes = _first_list_value(candidate, "rec_boxes", "rec_polys", "dt_polys")
        elements = []
        for idx, item in enumerate(texts):
            text = str(item).strip()
            if not text:
                continue
            elements.append(
                RawDocumentElement(
                    type="ocr_line",
                    text=text,
                    page_no=page_no,
                    bbox=_bbox_at(boxes, idx),
                    confidence=_score_at(scores, idx),
                )
            )
        if elements:
            return elements

    return []


def _first_list_value(mapping: Mapping[str, Any], *keys: str) -> list[Any]:
    for key in keys:
        value = mapping.get(key)
        if value is None:
            continue
        items = _list_value(value)
        if items:
            return items
    return []


def _build_parsed_document(
    filename: str,
    content_type: str,
    parser: str,
    elements: Iterable[RawDocumentElement],
    metadata: dict[str, Any],
    min_text_chars: int = 1,
) -> ParsedDocument:
    rendered = ""
    rendered_elements: list[DocumentElement] = []
    current_page: int | None = None

    for element in elements:
        text = element.text.strip()
        if not text:
            continue

        if element.page_no is not None and element.page_no != current_page:
            if rendered:
                rendered += "\n\n"
            rendered += f"[Page {element.page_no}]\n"
            current_page = element.page_no
        elif rendered:
            rendered += "\n\n"

        start = len(rendered)
        rendered += text
        end = len(rendered)
        rendered_elements.append(
            DocumentElement(
                type=element.type,
                text=text,
                page_no=element.page_no,
                bbox=element.bbox,
                confidence=element.confidence,
                start=start,
                end=end,
            )
        )

    if not rendered:
        raise DocumentIngestionError("Document did not contain extractable text.")
    _validate_document_quality(rendered, min_text_chars)
    metadata = {**metadata, "quality": _document_quality(rendered, rendered_elements)}

    return ParsedDocument(
        filename=Path(filename).name,
        content_type=content_type,
        parser=parser,
        text=rendered,
        elements=rendered_elements,
        metadata=metadata,
    )


def _infer_suffix(filename: str, content_type: str | None) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix:
        return suffix

    if content_type == DOCX_CONTENT_TYPE:
        return ".docx"
    if content_type == "application/pdf":
        return ".pdf"
    if content_type and content_type.startswith("image/"):
        image_type = content_type.split("/", 1)[1].split(";", 1)[0].lower()
        return ".jpg" if image_type == "jpeg" else f".{image_type}"
    if content_type and content_type.startswith("text/"):
        return ".txt"
    return ""


def _content_type_for_suffix(suffix: str) -> str:
    if suffix in DOCX_SUFFIXES:
        return DOCX_CONTENT_TYPE
    if suffix in PDF_SUFFIXES:
        return "application/pdf"
    if suffix in IMAGE_SUFFIXES:
        image_type = "jpeg" if suffix in {".jpg", ".jpeg"} else suffix.lstrip(".")
        return f"image/{image_type}"
    if suffix in TEXT_SUFFIXES:
        return "text/plain"
    return "application/octet-stream"


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "utf-16-le", "utf-16-be"):
        try:
            text = content.decode(encoding)
            return text.replace("\r\n", "\n").replace("\r", "\n").strip()
        except UnicodeDecodeError:
            continue
    return content.decode("latin-1").replace("\r\n", "\n").replace("\r", "\n").strip()


def _word_tag(local_name: str) -> str:
    return f"{{{WORD_NAMESPACE}}}{local_name}"


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _extract_docx_text(node: ElementTree.Element) -> str:
    pieces = []
    for child in node.iter():
        if child.tag == _word_tag("t") and child.text:
            pieces.append(child.text)
        elif child.tag == _word_tag("tab"):
            pieces.append("\t")
        elif child.tag in {_word_tag("br"), _word_tag("cr")}:
            pieces.append("\n")
    return "".join(pieces).strip()


def _result_mapping(result: Any) -> Mapping[str, Any]:
    if isinstance(result, Mapping):
        return result
    for attr in ("json", "res"):
        value = getattr(result, attr, None)
        if callable(value):
            try:
                value = value()
            except TypeError:
                value = None
        if isinstance(value, Mapping):
            return value
    to_dict = getattr(result, "to_dict", None)
    if callable(to_dict):
        value = to_dict()
        if isinstance(value, Mapping):
            return value
    return {}


def _page_no_from_result(result: Any, fallback: int) -> int | None:
    mapping = _result_mapping(result)
    payload = mapping.get("res", mapping)
    if isinstance(payload, Mapping):
        page_index = payload.get("page_index")
        if isinstance(page_index, int):
            return page_index + 1
    return fallback


def _stringify_text_value(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, Sequence) and not isinstance(value, bytes | bytearray | str):
        return "\n\n".join(str(item).strip() for item in value if str(item).strip())
    return ""


def _list_value(value: Any) -> list[Any]:
    if value is None:
        return []
    if hasattr(value, "tolist"):
        return value.tolist()
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return []


def _score_at(scores: Sequence[Any], index: int) -> float | None:
    if index >= len(scores):
        return None
    try:
        score = float(scores[index])
    except (TypeError, ValueError):
        return None
    return max(0.0, min(1.0, score))


def _bbox_at(boxes: Sequence[Any], index: int) -> list[float] | None:
    if index >= len(boxes):
        return None
    value = boxes[index]
    if hasattr(value, "tolist"):
        value = value.tolist()
    if not isinstance(value, Sequence) or isinstance(value, bytes | bytearray | str):
        return None

    numbers = _flatten_numbers(value)
    if len(numbers) == 4:
        return numbers
    if len(numbers) >= 8 and len(numbers) % 2 == 0:
        xs = numbers[0::2]
        ys = numbers[1::2]
        return [min(xs), min(ys), max(xs), max(ys)]
    return None


def _flatten_numbers(value: Any) -> list[float]:
    if isinstance(value, int | float):
        return [float(value)]
    if isinstance(value, Sequence) and not isinstance(value, bytes | bytearray | str):
        numbers: list[float] = []
        for item in value:
            numbers.extend(_flatten_numbers(item))
        return numbers
    return []
