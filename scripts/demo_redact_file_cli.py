#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import mimetypes
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

SOURCE_TYPE_BY_SUFFIX = {
    ".docx": "docx",
    ".pdf": "pdf",
    ".png": "png",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".bmp": "image",
    ".tif": "image",
    ".tiff": "image",
    ".txt": "txt",
    ".md": "txt",
    ".csv": "txt",
    ".json": "txt",
    ".jsonl": "txt",
    ".yaml": "txt",
    ".yml": "txt",
    ".log": "txt",
}
CONTENT_TYPE_BY_SUFFIX = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".json": "application/json",
    ".jsonl": "application/jsonl",
    ".yaml": "application/yaml",
    ".yml": "application/yaml",
    ".log": "text/plain",
}
SAMPLE_KIND_RE = re.compile(r"_(clean|table|ocr_noise|scan|hard_negative|no_pii)(?:\.[^.]+)?$")
SAMPLE_KIND_PRIORITY = {
    "clean": 0,
    "table": 1,
    "ocr_noise": 2,
    "scan": 3,
    "no_pii": 4,
    "hard_negative": 5,
}
SOURCE_TYPE_PRIORITY = {
    "txt": 0,
    "docx": 1,
    "pdf": 2,
    "png": 3,
    "image": 4,
}


@dataclass(frozen=True)
class DemoSample:
    path: Path
    source_type: str
    sample_kind: str


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pick demo files, call the FastAPI /v1/redact-file endpoint, and print a concise trace."
    )
    parser.add_argument("--api-url", default="http://127.0.0.1:8080", help="FastAPI base URL.")
    parser.add_argument("--input-dir", default="examples", help="Directory containing demo files.")
    parser.add_argument(
        "--group-by",
        choices=("source_type", "sample_kind"),
        default="source_type",
        help="Pick one sample per file type or one sample per robustness sample kind.",
    )
    parser.add_argument("--mode", choices=("block", "review"), default="block", help="Redaction mode.")
    parser.add_argument("--output-dir", default="reports/finetuned_file_demo", help="Directory for JSON outputs.")
    parser.add_argument("--file", action="append", default=[], help="Explicit file to send. Can be used repeatedly.")
    parser.add_argument("--timeout", type=float, default=600.0, help="HTTP request timeout in seconds.")
    parser.add_argument("--max-preview-chars", type=int, default=900, help="Preview length for parsed/redacted text.")
    parser.add_argument("--dry-run", action="store_true", help="Only print selected samples; do not call the API.")
    args = parser.parse_args()

    samples = _explicit_samples(args.file) if args.file else _select_samples(Path(args.input_dir), args.group_by)
    if not samples:
        print("No supported demo files found.", file=sys.stderr)
        return 2

    print(f"API: {args.api_url}")
    print(f"Mode: {args.mode}")
    print("Selected samples:")
    for sample in samples:
        print(f"  - {sample.source_type:5s} {sample.sample_kind:13s} {sample.path}")
    print()

    if args.dry_run:
        return 0

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    summary: list[dict[str, Any]] = []
    with httpx.Client(timeout=args.timeout) as client:
        for index, sample in enumerate(samples, start=1):
            result = _call_redact_file(client, args.api_url, sample, args.mode)
            response = result["response"]
            output_path = output_dir / f"{index:02d}_{sample.source_type}_{sample.sample_kind}_{sample.path.stem}.json"
            output_path.write_text(json.dumps(response, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

            item = _summarize_response(sample, result["elapsed_seconds"], response, output_path)
            summary.append(item)
            _print_result(item, response, args.max_preview_chars)

    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved summary: {summary_path}")
    return 0


def _explicit_samples(paths: list[str]) -> list[DemoSample]:
    samples: list[DemoSample] = []
    for raw_path in paths:
        path = Path(raw_path)
        source_type = _source_type(path)
        if source_type is None:
            raise SystemExit(f"Unsupported file type: {path}")
        samples.append(DemoSample(path=path, source_type=source_type, sample_kind=_sample_kind(path)))
    return samples


def _select_samples(input_dir: Path, group_by: str) -> list[DemoSample]:
    candidates = []
    for path in sorted(input_dir.rglob("*")):
        if not path.is_file() or path.name.startswith("."):
            continue
        source_type = _source_type(path)
        if source_type is None:
            continue
        candidates.append(DemoSample(path=path, source_type=source_type, sample_kind=_sample_kind(path)))

    grouped: dict[str, list[DemoSample]] = {}
    for candidate in candidates:
        key = candidate.source_type if group_by == "source_type" else candidate.sample_kind
        grouped.setdefault(key, []).append(candidate)

    selected = []
    for key in sorted(grouped):
        selected.append(min(grouped[key], key=_sample_sort_key))
    return sorted(selected, key=_sample_sort_key)


def _source_type(path: Path) -> str | None:
    return SOURCE_TYPE_BY_SUFFIX.get(path.suffix.lower())


def _sample_kind(path: Path) -> str:
    match = SAMPLE_KIND_RE.search(path.name)
    return match.group(1) if match else "sample"


def _sample_sort_key(sample: DemoSample) -> tuple[int, int, str]:
    return (
        SOURCE_TYPE_PRIORITY.get(sample.source_type, 99),
        SAMPLE_KIND_PRIORITY.get(sample.sample_kind, 99),
        str(sample.path),
    )


def _content_type(path: Path) -> str:
    return CONTENT_TYPE_BY_SUFFIX.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def _call_redact_file(client: httpx.Client, api_url: str, sample: DemoSample, mode: str) -> dict[str, Any]:
    url = f"{api_url.rstrip('/')}/v1/redact-file"
    headers = {
        "X-Filename": sample.path.name,
        "Content-Type": _content_type(sample.path),
    }
    started = time.perf_counter()
    response = client.post(url, params={"mode": mode}, headers=headers, content=sample.path.read_bytes())
    elapsed_seconds = time.perf_counter() - started
    response.raise_for_status()
    return {"elapsed_seconds": elapsed_seconds, "response": response.json()}


def _summarize_response(
    sample: DemoSample, elapsed_seconds: float, response: dict[str, Any], output_path: Path
) -> dict[str, Any]:
    document = response.get("document", {})
    redaction = response.get("redaction", {})
    spans = redaction.get("spans", [])
    label_counts = {}
    for span in spans:
        label = span.get("label", "unknown")
        label_counts[label] = label_counts.get(label, 0) + 1
    return {
        "file": str(sample.path),
        "source_type": sample.source_type,
        "sample_kind": sample.sample_kind,
        "elapsed_seconds": elapsed_seconds,
        "parser": document.get("parser"),
        "text_chars": len(document.get("text", "")),
        "elements": len(document.get("elements", [])),
        "metadata": document.get("metadata", {}),
        "span_count": len(spans),
        "label_counts": dict(sorted(label_counts.items())),
        "output": str(output_path),
    }


def _print_result(item: dict[str, Any], response: dict[str, Any], max_preview_chars: int) -> None:
    document = response.get("document", {})
    redaction = response.get("redaction", {})
    spans = redaction.get("spans", [])

    print("=" * 88)
    print(f"File: {item['file']}")
    print(
        "Parse: "
        f"parser={item['parser']} chars={item['text_chars']} elements={item['elements']} "
        f"elapsed={item['elapsed_seconds']:.2f}s"
    )
    quality = document.get("metadata", {}).get("quality", {})
    if quality:
        confidence = quality.get("avg_confidence")
        confidence_text = "n/a" if confidence is None else f"{confidence:.4f}"
        print(
            "Quality: "
            f"avg_confidence={confidence_text} "
            f"non_whitespace={quality.get('non_whitespace_char_count')} "
            f"replacement_ratio={quality.get('replacement_char_ratio')}"
        )

    print(f"Model: {redaction.get('model_version')} mode={redaction.get('mode')} spans={len(spans)}")
    print("Labels:", item["label_counts"] or "{}")
    print()
    print("Parsed text preview:")
    print(_preview(document.get("text", ""), max_preview_chars))
    print()
    print("Redacted text preview:")
    print(_preview(redaction.get("redacted_text", ""), max_preview_chars))
    print()
    print("Detected spans:")
    if not spans:
        print("  (none)")
    else:
        for span in spans[:30]:
            print(
                "  "
                f"{span.get('label', ''):18s} "
                f"{span.get('confidence', 0):.3f} "
                f"[{span.get('start')},{span.get('end')}) "
                f"{span.get('text', '')}"
            )
        if len(spans) > 30:
            print(f"  ... {len(spans) - 30} more")
    print(f"JSON: {item['output']}")
    print()


def _preview(text: str, max_chars: int) -> str:
    text = text.strip()
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip() + "\n...[truncated]"


if __name__ == "__main__":
    raise SystemExit(main())
