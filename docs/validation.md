# Local validation

Validated on 20 September 2026 from this curated repository on Windows with Python 3.12.4, in a fresh virtual environment containing the base and development requirements. No trained language model or real OCR pipeline was used.

| Check | Result |
|---|---|
| Existing pytest suite | 13 passed |
| Python syntax | All 26 Python files parsed |
| Live HTTP service | `/healthz`, `/readyz`, `/version`, `/docs`, `/openapi.json` returned 200 |
| Environment template | Uvicorn loaded `.env.example` and used the rule-based backend |
| README request | Returned exactly the documented masked text |
| Actual document examples | All 9 TXT, DOCX and text-layer PDF files returned 200 and parsed text |
| File demonstration CLI | Completed successfully and wrote UTF-8 JSON |
| API benchmark CLI | 20 requests completed successfully using the rule-based backend |
| Invalid requests | Empty text: 422; empty file and unsupported extension: 400 |
| Optional OCR missing | PNG request returned a controlled 400 error; no OCR success or accuracy claimed |
| Included JSONL data | Parsed 15,000 source, 1,000 subset, 1,000 training, 2,000 holdout and 12 document records |
| Split reproduction | Seed 42 regenerated every included holdout row in the same order; full remainder has 14,000 rows |
| Train/holdout separation | Zero shared input texts; training inputs match the fixed exclusion subset |
| Training configuration | Dataset registration resolves to the included file and uses `gold_output` |

The document and API checks establish that the packaged entry points work. They do not establish the detection quality of a trained model. The three image examples require the optional OCR runtime for successful processing.

## Dependency snapshot

| Package | Version used |
|---|---|
| FastAPI | 0.141.1 |
| Uvicorn | 0.53.0 |
| Pydantic | 2.13.5 |
| HTTPX | 0.28.1 |
| OpenAI client | 1.109.1 |
| pypdfium2 | 5.13.0 |
| pytest | 8.4.2 |

Requirements specify version ranges. This table records the validation environment, not a complete dependency lock. Two dependency deprecation warnings were emitted by the Starlette test client (HTTPX integration and an AnyIO alias); they did not fail the suite.

## Checks still requiring the target environment

- Actual PaddleOCR inference and model-asset downloads.
- Qwen inference, LoRA training, and reproduction of the archived model scores.
- Docker image builds and hosted GitHub Actions. The local Docker engine was unavailable, so a successful build is not claimed. CI is configured for Python 3.11/3.12 and Linux container builds, but has not run for this repository yet.

The original backend logic is preserved; only trailing whitespace and excess final blank lines were normalized where needed. Packaging changes concern documentation, portable configuration, dependency profiles, CI and utility-script portability. See [architecture](architecture.md) for the retained algorithmic limits and [evaluation](evaluation.md) for the historical results.
