import os
from dataclasses import dataclass


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    taxonomy_path: str = os.getenv("TAXONOMY_PATH", "configs/taxonomy/v1.json")
    policy_path: str = os.getenv("POLICY_PATH", "configs/policies/v1.yaml")
    model_backend: str = os.getenv("MODEL_BACKEND", "rule_based")
    model_version: str = os.getenv("MODEL_VERSION", "rule-based-smoke-test")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "http://127.0.0.1:8000/v1")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "EMPTY")
    openai_model: str = os.getenv("OPENAI_MODEL", "")
    request_timeout_seconds: float = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "60"))
    redaction_chunk_chars: int = int(os.getenv("REDACTION_CHUNK_CHARS", "6000"))
    redaction_chunk_overlap_chars: int = int(os.getenv("REDACTION_CHUNK_OVERLAP_CHARS", "300"))
    document_ocr_engine: str = os.getenv("DOCUMENT_OCR_ENGINE", "pp_structurev3")
    document_ocr_fallback_engines: str = os.getenv("DOCUMENT_OCR_FALLBACK_ENGINES", "paddleocr")
    document_ocr_device: str = os.getenv("DOCUMENT_OCR_DEVICE", "cpu")
    document_ocr_lang: str = os.getenv("DOCUMENT_OCR_LANG", "")
    document_ocr_timeout_seconds: float = float(os.getenv("DOCUMENT_OCR_TIMEOUT_SECONDS", "300"))
    document_ocr_subprocess: bool = _env_bool("DOCUMENT_OCR_SUBPROCESS", True)
    document_ocr_use_doc_orientation_classify: bool = _env_bool("DOCUMENT_OCR_USE_DOC_ORIENTATION_CLASSIFY", False)
    document_ocr_use_doc_unwarping: bool = _env_bool("DOCUMENT_OCR_USE_DOC_UNWARPING", False)
    document_ocr_use_textline_orientation: bool = _env_bool("DOCUMENT_OCR_USE_TEXTLINE_ORIENTATION", False)
    document_ocr_use_table_recognition: bool = _env_bool("DOCUMENT_OCR_USE_TABLE_RECOGNITION", True)
    document_ocr_use_formula_recognition: bool = _env_bool("DOCUMENT_OCR_USE_FORMULA_RECOGNITION", False)
    document_ocr_use_chart_recognition: bool = _env_bool("DOCUMENT_OCR_USE_CHART_RECOGNITION", False)
    document_ocr_use_region_detection: bool = _env_bool("DOCUMENT_OCR_USE_REGION_DETECTION", False)
    document_ocr_text_det_limit_side_len: int = int(os.getenv("DOCUMENT_OCR_TEXT_DET_LIMIT_SIDE_LEN", "1280"))
    document_pdf_text_first: bool = _env_bool("DOCUMENT_PDF_TEXT_FIRST", True)
    document_min_text_chars: int = int(os.getenv("DOCUMENT_MIN_TEXT_CHARS", "1"))
    document_max_bytes: int = int(os.getenv("DOCUMENT_MAX_BYTES", str(25 * 1024 * 1024)))


def get_settings() -> Settings:
    return Settings()
