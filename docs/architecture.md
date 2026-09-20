# Architecture

The service separates document parsing, model inference, policy decisions, and masking.

| Module | Responsibility |
|---|---|
| `backend/main.py` | FastAPI routes, schemas, parser error responses |
| `backend/document_ingestion.py` | Text/DOCX/PDF extraction, OCR dispatch, page/element offsets, quality checks |
| `backend/document_ocr_worker.py` | Isolated OCR subprocess worker |
| `backend/model.py` | Rule-based demo and OpenAI-compatible chat client |
| `backend/pipeline.py` | Chunking, inference, threshold selection, overlaps, response assembly |
| `backend/postprocess.py` | Label filtering and offset recovery |
| `backend/redaction.py` | Character spans, overlap selection, deterministic masking |
| `backend/policy.py` and `backend/taxonomy.py` | Versioned configuration |
| `benchmarks/metrics.py` | Exact-span/per-label evaluation and error costs |

## Request flow

1. Parse an input file into text with element/page metadata, or use supplied plain text.
2. Split long text into overlapping chunks.
3. Predict spans using one configured backend.
4. Filter labels and recover character offsets.
5. Select spans using per-label thresholds for `block` or `review`.
6. Resolve overlaps and mask selected character ranges.
7. Return JSON with masked text, spans, versions, and optional document metadata.

## Teacher and student

The experiments compare a teacher, a base student and a fine-tuned student. The online API selects one backend. It does not automatically call the teacher for low-confidence student predictions. Teacher inference is also used through offline annotation and benchmark tools.

The training mapping uses `gold_output` as its response column. Teacher predictions in the same JSONL file are not the configured training target.

## Current limits

- Offset recovery searches for missing text offsets; unrecoverable spans can be dropped. In-range supplied offsets are accepted without comparing their substring with the model's supplied text.
- Overlap handling selects spans using length/confidence rules; it does not take the union of all overlapping ranges.
- `review` lowers thresholds and marks selected spans for review; it still masks their text in `redacted_text`.
- `/readyz` reports application readiness only. It does not probe the model endpoint or check downloaded OCR assets.
- OCR subprocess timeouts and parser limits exist; deployment also needs request limits and access controls.

This portfolio packaging preserves the original inference and redaction algorithms. Interpret overall metrics alongside missed-entity cases and per-label recall.
