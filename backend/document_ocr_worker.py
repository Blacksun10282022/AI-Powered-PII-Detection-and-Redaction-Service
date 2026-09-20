import argparse
import json
import sys
from pathlib import Path

from .document_ingestion import DocumentIngestionError, parse_ocr_path_for_worker
from .settings import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one PaddleOCR parse in an isolated worker process.")
    parser.add_argument("--input-path", type=Path, required=True)
    parser.add_argument("--suffix", required=True)
    parser.add_argument("--engine", required=True)
    args = parser.parse_args()

    try:
        payload = parse_ocr_path_for_worker(
            input_path=args.input_path,
            suffix=args.suffix,
            engine=args.engine,
            settings=get_settings(),
        )
    except DocumentIngestionError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
    except Exception as exc:
        print(f"Unexpected OCR worker failure: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
