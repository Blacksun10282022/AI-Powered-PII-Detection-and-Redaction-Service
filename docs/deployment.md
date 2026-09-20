# Running and deploying

## Local demo

Follow the root README. Base requirements support text, DOCX and text-layer PDFs. The default rule-based backend makes no external model requests.

Load `.env` explicitly with `python -m uvicorn backend.main:app --env-file .env --host 127.0.0.1 --port 8080`. Settings are read at import time; restart after changing them. Verify `/healthz`, `/version`, and a synthetic `/v1/redact` request. `/readyz` does not probe the model server.

## Docker

```bash
docker build -t pii-redaction-service .
docker run --rm -p 127.0.0.1:8080:8080 pii-redaction-service
```

The build context excludes datasets, credentials, local environments and model weights. Only runtime source and configuration enter the image.

Optional CPU OCR profile:

```bash
docker build --build-arg INSTALL_OCR=true -t pii-redaction-service:ocr .
docker run --rm -p 127.0.0.1:8080:8080 -v pii-ocr-cache:/app/.paddlex pii-redaction-service:ocr
```

This larger profile may download OCR assets on first use. Select a PaddlePaddle build compatible with your platform; see [document ingestion](document_ingestion.md).

## External inference

Set `MODEL_BACKEND=openai`, `OPENAI_BASE_URL`, `OPENAI_MODEL` and, if required, `OPENAI_API_KEY`. `OPENAI_MODEL` is the model name served by your inference endpoint. Use `MODEL_VERSION` to label the checkpoint in responses.

Inside Docker, localhost refers to the API container. Use a reachable service name on a container network or an appropriate host address. The compatible chat client requests JSON output and sends `enable_thinking=false`, as in the original Qwen/vLLM setup; confirm your server supports these options.

## Deployment boundary

The application has no built-in authentication. Use an authenticated gateway, TLS and request/body limits beyond localhost. Do not log entire responses when processing real data: source text and matched entity values can remain present even though `redacted_text` is masked.

Weights, serving runtime, GPU configuration and access controls are external requirements. Historical DGX-class results do not establish performance on every target.

See [validation](validation.md) for locally executed checks. The CI file specifies intended hosted checks; it is not evidence that those checks have already run.
