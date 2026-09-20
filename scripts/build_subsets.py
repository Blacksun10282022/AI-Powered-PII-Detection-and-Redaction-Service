import json
import random
import argparse
from pathlib import Path


def load_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                if not all(k in row for k in ("instruction", "input", "output")):
                    continue
                rows.append(row)
            except Exception:
                print(f"skip bad line: {i}")
    return rows


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=str, required=True)
    parser.add_argument("--output_dir", type=str, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--mode", type=str, default="nested", choices=["nested", "disjoint"])
    args = parser.parse_args()

    input_path = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = load_jsonl(input_path)
    total = len(rows)

    if total < 1000:
        raise ValueError(f"dataset too small: {total}")

    random.seed(args.seed)
    random.shuffle(rows)

    if args.mode == "nested":
        subset_1000 = rows[:1000]
        subset_500 = subset_1000[:500]
        subset_200 = subset_1000[:200]
    else:
        subset_200 = rows[:200]
        subset_500 = rows[200:700]
        subset_1000 = rows[700:1700]

    write_jsonl(output_dir / "subset_200.jsonl", subset_200)
    write_jsonl(output_dir / "subset_500.jsonl", subset_500)
    write_jsonl(output_dir / "subset_1000.jsonl", subset_1000)

    print(f"total valid rows: {total}")
    print(f"saved: {output_dir / 'subset_200.jsonl'}")
    print(f"saved: {output_dir / 'subset_500.jsonl'}")
    print(f"saved: {output_dir / 'subset_1000.jsonl'}")


if __name__ == "__main__":
    main()
'''
python scripts/build_subsets.py \
  --input data/train/usyd_pii_extraction_sft.jsonl \
  --output_dir outputs/subsets \
  --seed 42 \
  --mode nested
'''
