from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Mode = Literal["block", "review"]
SpanAction = Literal["redact", "review"]


class RedactRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "text": "Student ID 540123456, email jane@sydney.edu.au",
                    "mode": "block",
                }
            ]
        }
    )

    text: str = Field(
        ...,
        min_length=1,
        description="Plain text to inspect for personally identifiable information.",
        examples=["Student ID 540123456, email jane@sydney.edu.au"],
    )
    mode: Mode = Field(
        default="block",
        description="Policy mode. Use 'block' for automatic masking and 'review' for lower-threshold human review.",
    )


class DocumentElement(BaseModel):
    type: str = Field(
        description="Parser element type, such as text, paragraph, table, pdf_text, markdown, or ocr_line."
    )
    text: str = Field(description="Element text after parser normalization.")
    start: int = Field(..., ge=0, description="Inclusive character offset in document.text.")
    end: int = Field(..., ge=0, description="Exclusive character offset in document.text.")
    page_no: int | None = Field(default=None, ge=1, description="One-based page number when available.")
    bbox: list[float] | None = Field(
        default=None,
        description="OCR bounding box coordinates when the OCR engine returns layout geometry.",
    )
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="OCR confidence for this element when available.",
    )


class ParsedDocument(BaseModel):
    filename: str = Field(description="Sanitized basename from the X-Filename header.")
    content_type: str = Field(description="Request content type, or the type inferred from filename extension.")
    parser: str = Field(description="Parser used to extract document text.")
    text: str = Field(..., min_length=1, description="Full text sent into the redaction pipeline.")
    elements: list[DocumentElement] = Field(description="Structured source elements used to render document.text.")
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Parser metadata, OCR attempts, and quality metrics."
    )


class Span(BaseModel):
    label: str = Field(description="PII taxonomy label, for example student_id, email, phone_number, or au_tfn.")
    text: str = Field(description="Exact source text matched by the model after offset recovery.")
    start: int = Field(
        ..., ge=0, description="Inclusive character offset in the submitted text or parsed document text."
    )
    end: int = Field(
        ..., ge=0, description="Exclusive character offset in the submitted text or parsed document text."
    )
    confidence: float = Field(..., ge=0.0, le=1.0, description="Model confidence after normalization.")
    action: SpanAction = Field(description="Policy action selected for this span.")


class RedactResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "redacted_text": "Student ID *********, email ******************",
                    "spans": [
                        {
                            "label": "student_id",
                            "text": "540123456",
                            "start": 11,
                            "end": 20,
                            "confidence": 0.95,
                            "action": "redact",
                        },
                        {
                            "label": "email",
                            "text": "jane@sydney.edu.au",
                            "start": 28,
                            "end": 46,
                            "confidence": 0.99,
                            "action": "redact",
                        },
                    ],
                    "mode": "block",
                    "taxonomy_version": "v1",
                    "policy_version": "v1",
                    "model_version": "rule-based-smoke-test",
                }
            ]
        }
    )

    redacted_text: str = Field(description="Input text with selected spans replaced by the policy mask character.")
    spans: list[Span] = Field(description="Selected PII spans after model output normalization and policy thresholds.")
    mode: Mode = Field(description="Policy mode used for this response.")
    taxonomy_version: str = Field(description="Taxonomy version loaded by the service.")
    policy_version: str = Field(description="Policy version loaded by the service.")
    model_version: str = Field(description="Model version configured for the service.")


class RedactFileResponse(BaseModel):
    document: ParsedDocument = Field(description="Parsed document text, element offsets, and parser metadata.")
    redaction: RedactResponse = Field(description="Redaction result produced from document.text.")


class HealthResponse(BaseModel):
    status: Literal["ok"] = Field(description="Service health status.")


class VersionResponse(BaseModel):
    taxonomy_version: str = Field(description="Loaded taxonomy version.")
    policy_version: str = Field(description="Loaded policy version.")
    model_version: str = Field(description="Configured model version.")
    model_backend: str = Field(description="Configured model backend, usually rule_based or openai.")
