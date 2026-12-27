# AI-Powered PII Detection and Redaction Service

Detect personally identifiable information (PII) in text, DOCX, PDFs and images. This FastAPI service extracts text, locates sensitive spans and applies a versioned masking policy. It returns **masked text and the original matches** in JSON. Uploaded files stay unchanged.

![Text and files feed one PII detector. Both policy modes mask selected text. JSON still contains the original matches and extracted file text. Model training and evaluation run separately.](docs/overview.svg)

[Try the local demo](#run-the-local-demo) · [API contract](docs/api.md) · [Request flow](docs/architecture.md#request-flow) · [Historical evaluation](#historical-evaluation)

**Python · FastAPI · Qwen / OpenAI-compatible inference · PaddleOCR · LoRA · Docker · GitHub Actions**

This is a curated portfolio edition of the CS45-2 team capstone project. It includes the service, tests, synthetic datasets, training configuration, and historical evaluation summaries. Model weights and machine-specific deployment material are not bundled.

## Features

- REST endpoints for plain text, DOCX, PDF, and common image formats.
- Embedded PDF text extraction, with optional PaddleOCR for scans and images.
- Local rule-based demo or inference through an OpenAI-compatible model server.
- Versioned entity taxonomies, `block` / `review` thresholds, span recovery, overlap handling, and deterministic masking.
- Exact-span metrics, high-risk entity metrics, error costs, latency, and throughput.
- Synthetic source data, a fixed training exclusion set, a text holdout, and 12 multi-format examples.

## Run the local demo

Use Python 3.11 or 3.12. Run commands from the repository root. The default demo needs no GPU, language-model download, or paid API. It detects a limited set of patterns; it does **not** reproduce the trained model's accuracy.

**Windows PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env
.venv\Scripts\python -m uvicorn backend.main:app --env-file .env --host 127.0.0.1 --port 8080
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
python -m uvicorn backend.main:app --env-file .env --host 127.0.0.1 --port 8080
```

![The synthetic student ID and email both meet their block thresholds. Each matched character becomes an asterisk. The JSON response remains sensitive because the spans contain the original values.](docs/redaction.svg)

Open [Swagger UI](http://127.0.0.1:8080/docs) and try `POST /v1/redact`:

```json
{
  "text": "Student ID: 540123456. Email: alex@example.com.",
  "mode": "block"
}
```

The returned `redacted_text` is:

```text
Student ID: *********. Email: ****************.
```

The response also includes entity labels, text, offsets, confidence values, and the active taxonomy, policy, and model versions. All bundled sample data is synthetic.

For a document, send its raw bytes to `POST /v1/redact-file` with `X-Filename` and `Content-Type` headers. The [file demo CLI](scripts/demo_redact_file_cli.py) drives the included examples. See the [API contract](docs/api.md).

### How the policy changes the result

With the same local detector, a date stays visible in `block` mode and gets masked in `review` mode. Each [v1 policy](configs/policies/v1.yaml) sets a threshold per label. A match qualifies for masking when its score reaches that threshold.

| Match from the demo rules | Score | `block` | `review` |
| --- | ---: | --- | --- |
| Date | 0.85 | Keep text (threshold 0.90) | Mask and flag for review (0.55) |
| Email | 0.99 | Mask (0.80) | Mask and flag for review (0.50) |

**Handle the full response as sensitive.** The file endpoint includes the extracted source in `document.text` and the original matches in `redaction.spans[].text`. The text endpoint includes matches in `spans[].text`. A `review` action flags a masked span for downstream processing.

## Use a language model or OCR

For language-model inference, edit your ignored local `.env`:

```dotenv
MODEL_BACKEND=openai
MODEL_VERSION=my-student-model
OPENAI_BASE_URL=http://127.0.0.1:8000/v1
OPENAI_API_KEY=EMPTY
OPENAI_MODEL=student-finetuned
```

Point these settings at a model server you operate. `OPENAI_MODEL` must match its served model name. Restart the API with `--env-file .env`. The client expects a compatible chat-completions endpoint with JSON output support. Replace `EMPTY` locally if the endpoint requires authentication.

Text, DOCX, and text-layer PDFs work with the base dependencies. Image and scanned-PDF ingestion additionally require the optional [OCR setup](docs/document_ingestion.md). Model and OCR downloads can be much larger than this source repository.

## Historical evaluation

These are **archived model results** from the original project, not measurements of the default demo or a new benchmark run for this portfolio edition.

| Dataset | Base student F1 | Fine-tuned student F1 | Teacher F1 |
|---|---:|---:|---:|
| 2,000-row text holdout | 0.9161 | **0.9759** | 0.9495 |
| 14,000-row text holdout | 0.9156 | **0.9775** | 0.9505 |
| 2,000-file document benchmark | 0.9012 | **0.9683** | 0.9499 |

The fine-tuned student improves overall F1 in these experiments. The teacher retains higher high-risk recall on the full text and document benchmarks. OCR errors and individual entity classes still matter; overall F1 alone is not a privacy guarantee.

Read [evaluation methodology and limits](docs/evaluation.md) for exact-span definitions, splits, latency conditions, source summaries, and reproduction requirements.

## Tests and Docker

After installing the base and development requirements:

```bash
python -m pytest
```

Tests cover the API, document parsing, mocked OCR integration and timeouts, span recovery, policies, and metrics. They do not require language-model weights. See [local validation](docs/validation.md) for the checks actually run on this edition.

```bash
docker build -t pii-redaction-service .
docker run --rm -p 127.0.0.1:8080:8080 pii-redaction-service
```

The default image is the lightweight demo. [Deployment notes](docs/deployment.md) explain the optional OCR image and external inference configuration. GitHub Actions is configured to run tests and build container images without publishing them.

## Repository map

| Path | Purpose |
|---|---|
| [backend/](backend/) | API, document parsing, model clients, policies, and redaction |
| [configs/](configs/) | Versioned taxonomy and thresholds |
| [tests/](tests/) | Unit and API integration tests |
| [benchmarks/](benchmarks/) | Holdout generation and model/API evaluation |
| [scripts/](scripts/) | Subset creation, annotation, evaluation, and file demo CLI |
| [data/](data/README.md) | Selected synthetic data and field/split documentation |
| [examples/](examples/README.md) | Synthetic TXT, DOCX, PDF, and PNG examples |
| [training/](training/README.md) | Portable LoRA configuration and dataset mapping |
| [docs/](docs/architecture.md) | Architecture, API, deployment, results, and validation |

## Scope and limitations

- The API returns masked **text**; it does not burn redaction boxes into PDFs or modify uploaded images.
- File responses include extracted source text, and entity spans contain matched text. Treat the entire response as sensitive when processing real data.
- `review` is a policy mode, not a complete human-review application. Model confidence values are not calibrated probabilities.
- Text recovery and overlapping entities can introduce missed or imperfect spans. Original core redaction behavior is preserved; see [architecture notes](docs/architecture.md).
- The application has no built-in authentication. Keep the demo on localhost; deployment behind an authenticated gateway is a separate operational step.

## Project context and attribution

This repository presents a team capstone system with a focus on backend/API integration, document ingestion, deployment, testing, and evaluation. It does not claim that all team or third-party work was written by one person.

Model experiments use the Qwen model family and LoRA training with [LLaMA-Factory](https://github.com/hiyouga/LLaMA-Factory). Document OCR uses [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR). Third-party models and tools retain their own licenses. This edition does not introduce a new license for the original team project's code or datasets.
