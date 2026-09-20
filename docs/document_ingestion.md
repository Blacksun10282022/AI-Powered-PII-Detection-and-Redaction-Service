# Document ingestion and OCR

`POST /v1/redact-file` accepts raw bytes and an `X-Filename` header. JSON returns parsed text, page/element metadata and the redaction result. See the [API contract](api.md).

| Input | Base installation | Optional OCR profile |
|---|---|---|
| TXT and other text formats | Direct decoding | Not needed |
| DOCX | Paragraph/table XML extraction | Not needed |
| PDF with embedded text | pypdfium2 text extraction | Fallback for insufficient text |
| Scanned PDF | OCR assets not included | Render pages and use PaddleOCR |
| Images | OCR assets not included | PPStructureV3 and configured fallback |

## Optional CPU installation

After base dependencies:

```bash
python -m pip install -r requirements-ocr.txt
```

This requests PaddlePaddle 3.x and PaddleOCR's `doc-parser` group. Consult [PaddlePaddle installation](https://www.paddlepaddle.org.cn/documentation/docs/en/install/index_en.html) and [PaddleOCR installation](https://www.paddleocr.ai/main/en/version3.x/installation.html) for your platform. GPU deployments require the appropriate GPU package instead of the CPU build.

The first real OCR call may download model files. Assets are cached under `.paddlex/` by default; use `PADDLE_PDX_CACHE_HOME` for a prepared deployment cache. These assets are not tracked by Git.

| Setting | Default |
|---|---|
| `DOCUMENT_PDF_TEXT_FIRST` | `true` |
| `DOCUMENT_OCR_ENGINE` | `pp_structurev3` |
| `DOCUMENT_OCR_FALLBACK_ENGINES` | `paddleocr` |
| `DOCUMENT_OCR_DEVICE` | `cpu` |
| `DOCUMENT_OCR_TIMEOUT_SECONDS` | `300` |
| `DOCUMENT_OCR_SUBPROCESS` | `true` |
| `DOCUMENT_MAX_BYTES` | `26214400` |

Missing OCR dependencies produce an error, not a successful image-redaction result. The test suite mocks OCR for deterministic integration and timeout coverage. Real OCR validation needs the optional runtime and models.

The [12 included examples](../examples/README.md) represent three synthetic documents in four formats. Their parsed records are in `data/evaluation/examples_files.jsonl`. Original 2,000-file stress-test assets are not bundled; historical metrics remain in [evaluation](evaluation.md).
