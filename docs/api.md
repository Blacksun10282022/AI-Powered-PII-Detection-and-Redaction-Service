# PII Redaction API

This document defines the contract for the AI-Powered PII Detection and Redaction Service.
The service is a FastAPI application that accepts plain text or common document
formats, detects PII spans, applies the configured threshold policy, and returns
deterministic redaction output.

Interactive OpenAPI documentation is available from a running service:

- Swagger UI: `GET /docs`
- ReDoc: `GET /redoc`
- OpenAPI JSON: `GET /openapi.json`

## Base URL and access control

The local demo runs at `http://127.0.0.1:8080`. Swagger UI is at `/docs`, the schema at `/openapi.json`, and deployment metadata at `/version`.

The application has no built-in authentication. Keep the demo on localhost. Deployment beyond localhost needs access control, TLS, request limits and appropriate logging. Full responses can contain source text and matched entity values.

## Modes

Every redaction request accepts a `mode`:

| Mode | Action | Intended use |
| --- | --- | --- |
| `block` | `redact` | Higher precision automatic masking. |
| `review` | `review` | Lower threshold detection for human review workflows. |

The active thresholds are configured in `configs/policies/v1.yaml`.

## Health and Version Endpoints

### `GET /healthz`

Liveness check.

Response `200`:

```json
{
  "status": "ok"
}
```

### `GET /readyz`

Application readiness check. This endpoint does not probe the model server or OCR assets.

Response `200`:

```json
{
  "status": "ok"
}
```

### `GET /version`

Returns the deployed model, taxonomy, policy, and backend metadata.

Response `200` values are deployment-specific. An example model deployment
returns:

```json
{
  "taxonomy_version": "v1",
  "policy_version": "v1",
  "model_version": "student_qwen35_finetuned",
  "model_backend": "openai"
}
```

Local default deployments return `rule-based-smoke-test` with the `rule_based`
backend unless `MODEL_VERSION` or `MODEL_BACKEND` is overridden.

## Redact Plain Text

### `POST /v1/redact`

Runs PII detection and redaction over a plain text string.

Request headers:

```http
Content-Type: application/json
```

Request body:

```json
{
  "text": "Student ID 540123456, email jane@sydney.edu.au",
  "mode": "block"
}
```

Request fields:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `text` | string | Yes | Non-empty text to inspect. |
| `mode` | string | No | `block` or `review`. Defaults to `block`. |

Example:

```bash
curl -s http://127.0.0.1:8080/v1/redact \
  -H "Content-Type: application/json" \
  -d '{"text":"Student ID 540123456, email jane@sydney.edu.au","mode":"block"}'
```

Response `200`:

```json
{
  "redacted_text": "Student ID *********, email ******************",
  "spans": [
    {
      "label": "student_id",
      "text": "540123456",
      "start": 11,
      "end": 20,
      "confidence": 0.95,
      "action": "redact"
    },
    {
      "label": "email",
      "text": "jane@sydney.edu.au",
      "start": 28,
      "end": 46,
      "confidence": 0.99,
      "action": "redact"
    }
  ],
  "mode": "block",
  "taxonomy_version": "v1",
  "policy_version": "v1",
  "model_version": "rule-based-smoke-test"
}
```

Response fields:

| Field | Type | Description |
| --- | --- | --- |
| `redacted_text` | string | Input text with selected spans replaced by the policy mask character. |
| `spans` | array | Selected PII spans after model normalization, offset recovery, overlap merge, and policy thresholds. |
| `spans[].label` | string | Taxonomy label, for example `student_id`, `email`, `phone_number`, or `au_tfn`. |
| `spans[].text` | string | Entity text returned by the backend; see the offset recovery limits in `architecture.md`. |
| `spans[].start` | integer | Inclusive character offset in the submitted text. |
| `spans[].end` | integer | Exclusive character offset in the submitted text. |
| `spans[].confidence` | number | Model confidence in the range `0.0` to `1.0`. |
| `spans[].action` | string | `redact` in `block` mode, or `review` in `review` mode. |
| `mode` | string | Policy mode used for this request. |
| `taxonomy_version` | string | Taxonomy version loaded by the service. |
| `policy_version` | string | Policy version loaded by the service. |
| `model_version` | string | Model version configured for the service. |

The schema examples in this document use the local default `model_version`.
Hosted deployments return their configured model version; call `/version` to
verify the active model before recording integration results.

Validation error `422` is returned when the JSON body is invalid, `text` is
empty, or `mode` is not one of `block` or `review`.

## Redact File

### `POST /v1/redact-file`

Accepts raw file bytes, extracts text, and runs the same redaction pipeline used
by `/v1/redact`.

Request headers:

| Header | Required | Description |
| --- | --- | --- |
| `X-Filename` | Yes | Original filename. The extension helps choose the parser. |
| `Content-Type` | Recommended | File content type. Used with the filename extension for parser inference. |

Query parameters:

| Parameter | Required | Description |
| --- | --- | --- |
| `mode` | No | `block` or `review`. Defaults to `block`. |

Supported inputs:

| File type | Parser behavior |
| --- | --- |
| `txt`, `text`, `md`, `csv`, `json`, `jsonl`, `yaml`, `yml`, `log` | Decode bytes directly. |
| `docx` | Extract text from the Word XML package. |
| `pdf` | Use embedded text when sufficient; otherwise try OCR. Mixed PDFs with some embedded text may leave image-only content unprocessed. |
| `png`, `jpg`, `jpeg`, `bmp`, `tif`, `tiff`, `webp` | OCR with PaddleOCR. |

The default maximum upload size is `25 MiB`, controlled by
`DOCUMENT_MAX_BYTES`.

Example:

```bash
curl -s "http://127.0.0.1:8080/v1/redact-file?mode=block" \
  -H "X-Filename: sample.txt" \
  -H "Content-Type: text/plain" \
  --data-binary @sample.txt
```

Response `200`:

```json
{
  "document": {
    "filename": "sample.txt",
    "content_type": "text/plain",
    "parser": "text",
    "text": "Student ID 540123456, email jane@sydney.edu.au",
    "elements": [
      {
        "type": "text",
        "text": "Student ID 540123456, email jane@sydney.edu.au",
        "start": 0,
        "end": 46,
        "page_no": null,
        "bbox": null,
        "confidence": null
      }
    ],
    "metadata": {
      "extension": ".txt",
      "quality": {
        "char_count": 46,
        "non_whitespace_char_count": 42,
        "element_count": 1,
        "avg_confidence": null,
        "min_confidence": null,
        "replacement_char_count": 0,
        "replacement_char_ratio": 0.0
      }
    }
  },
  "redaction": {
    "redacted_text": "Student ID *********, email ******************",
    "spans": [
      {
        "label": "student_id",
        "text": "540123456",
        "start": 11,
        "end": 20,
        "confidence": 0.95,
        "action": "redact"
      },
      {
        "label": "email",
        "text": "jane@sydney.edu.au",
        "start": 28,
        "end": 46,
        "confidence": 0.99,
        "action": "redact"
      }
    ],
    "mode": "block",
    "taxonomy_version": "v1",
    "policy_version": "v1",
    "model_version": "rule-based-smoke-test"
  }
}
```

File response fields:

| Field | Type | Description |
| --- | --- | --- |
| `document.filename` | string | Sanitized basename from `X-Filename`. |
| `document.content_type` | string | Request content type or inferred content type. |
| `document.parser` | string | Parser used to produce `document.text`. |
| `document.text` | string | Parsed text sent to the redaction pipeline. |
| `document.elements` | array | Source elements with offsets into `document.text`. |
| `document.elements[].page_no` | integer or null | One-based page number when available. |
| `document.elements[].bbox` | array or null | OCR layout coordinates when available. |
| `document.elements[].confidence` | number or null | OCR confidence when available. |
| `document.metadata` | object | Parser metadata, OCR attempts, and quality metrics. |
| `redaction` | object | Same schema as `/v1/redact` response, applied to `document.text`. |

Error responses:

| Status | Meaning |
| --- | --- |
| `400` | Empty file, unsupported file type, parsing failure, or parsed text below the configured quality threshold. |
| `422` | Missing `X-Filename` header or invalid `mode`. |
| `503` | OCR dependency is unavailable for PDF/image parsing. |

With the default subprocess/fallback path, missing OCR dependencies are wrapped as a parsing failure and currently return `400`. The `503` response applies when an `OCRUnavailableError` reaches the API route directly. Clients should handle both.

## Taxonomy Labels

The current taxonomy version is `v1`. Labels include:

| Label | Risk |
| --- | --- |
| `first_name` | standard |
| `last_name` | standard |
| `student_id` | high |
| `email` | high |
| `phone_number` | high |
| `street_address` | high |
| `date_of_birth` | highly_protected |
| `date` | standard |
| `au_tfn` | highly_protected |
| `au_medicare` | highly_protected |
| `au_passport` | highly_protected |
| `au_driver_licence` | highly_protected |
| `au_bank_bsb` | highly_protected |
| `au_bank_account` | highly_protected |

The deployed taxonomy can be changed by setting `TAXONOMY_PATH`.

## Operational Configuration

Common environment variables:

| Variable | Default | Description |
| --- | --- | --- |
| `MODEL_BACKEND` | `rule_based` | `rule_based` for smoke tests, `openai` for OpenAI-compatible model servers. |
| `MODEL_VERSION` | `rule-based-smoke-test` | Version string returned in API responses. |
| `OPENAI_BASE_URL` | `http://127.0.0.1:8000/v1` | OpenAI-compatible inference server URL. |
| `OPENAI_API_KEY` | `EMPTY` | API key for the inference server. |
| `OPENAI_MODEL` | empty | Required when `MODEL_BACKEND=openai`. |
| `TAXONOMY_PATH` | `configs/taxonomy/v1.json` | Taxonomy configuration path. |
| `POLICY_PATH` | `configs/policies/v1.yaml` | Threshold policy configuration path. |
| `REDACTION_CHUNK_CHARS` | `6000` | Chunk size for long text inputs. |
| `REDACTION_CHUNK_OVERLAP_CHARS` | `300` | Overlap used during long text chunking. |
| `DOCUMENT_MAX_BYTES` | `26214400` | Maximum file upload size. |
| `DOCUMENT_PDF_TEXT_FIRST` | `true` | Try embedded PDF text before OCR. |
| `DOCUMENT_OCR_ENGINE` | `pp_structurev3` | Primary OCR engine for PDF/image inputs. |
| `DOCUMENT_OCR_FALLBACK_ENGINES` | `paddleocr` | Comma-separated OCR fallback order. |
| `DOCUMENT_OCR_TIMEOUT_SECONDS` | `300` | OCR subprocess timeout. |
| `DOCUMENT_OCR_DEVICE` | `cpu` | PaddleOCR device, for example `cpu` or `gpu`. |

## Client Integration Notes

- Treat `start` and `end` as Python-style character offsets: start inclusive,
  end exclusive.
- `redacted_text` preserves original string length because each selected
  character is replaced one-for-one by the configured mask character.
- In `review` mode, spans are still returned in `redacted_text` according to the
  current implementation, but the span `action` is `review`. Client workflows
  should use `action` to decide whether to auto-apply or present for review.
- Use `/version` in integration tests to record the model, taxonomy, and policy
  versions that produced a response.
- For file requests, store the returned `document.parser` and
  `document.metadata.quality` values when investigating extraction quality.
- For page-based formats, the parser may include page markers such as
  `[Page 1]` in `document.text`. Offsets always refer to the exact returned
  `document.text`.
