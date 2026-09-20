# Synthetic document examples

Three synthetic documents are represented as TXT, DOCX, PDF and PNG: 12 files total.

- `clean`: contains target entity classes.
- `hard_negative`: operational references that resemble identifiers.
- `no_pii`: text without target PII entities.

`clean` describes the document/noise scenario; it does not mean the text is already redacted. All identities and identifiers are synthetic.

Start the API and pass TXT, DOCX or text-layer PDF files to the CLI. Add PNG/scanned documents after installing optional OCR.

```bash
python scripts/demo_redact_file_cli.py --file examples/txt/0000_f849fa343e5a49519fc8f1b86ff3cc55_clean.txt --output-dir outputs/file-demo
```

The CLI reports parsed/masked text, spans and timing. It returns diagnostic JSON and does not create physically redacted PDF/image files.
