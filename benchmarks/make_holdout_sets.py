import argparse
import hashlib
import json
import random
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            row = json.loads(stripped)
            row.setdefault("sample_id", row.get("uid") or f"{path.stem}_{line_number}")
            row["_identity"] = identity_for(row)
            rows.append(row)
    return rows


def identity_for(row: dict[str, Any]) -> str:
    if row.get("uid"):
        return f"uid:{row['uid']}"
    payload = {
        "instruction": row.get("instruction", ""),
        "input": row.get("input", ""),
        "output": row.get("output", ""),
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def strip_internal_fields(row: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in row.items() if not key.startswith("_")}


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(strip_internal_fields(row), ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create fixed holdout sets for PII benchmark runs.")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--exclude", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sample-size", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    source_rows = load_jsonl(args.source)
    exclude_rows = load_jsonl(args.exclude)
    excluded = {row["_identity"] for row in exclude_rows}
    holdout_full = [row for row in source_rows if row["_identity"] not in excluded]

    if len(holdout_full) < args.sample_size:
        raise ValueError(f"Not enough holdout rows: requested {args.sample_size}, found {len(holdout_full)}")

    rng = random.Random(args.seed)
    holdout_2000 = holdout_full.copy()
    rng.shuffle(holdout_2000)
    holdout_2000 = holdout_2000[: args.sample_size]

    write_jsonl(args.output_dir / "holdout_2000.jsonl", holdout_2000)
    write_jsonl(args.output_dir / "holdout_full.jsonl", holdout_full)

    manifest = {
        "source": str(args.source),
        "excluded": str(args.exclude),
        "seed": args.seed,
        "sample_size": args.sample_size,
        "excluded_rows": len(exclude_rows),
        "holdout_2000_rows": len(holdout_2000),
        "holdout_full_rows": len(holdout_full),
        "identity_method": "uid if present, otherwise sha256(instruction,input,output)",
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
