import json
import argparse
from pathlib import Path
from collections import Counter, defaultdict


def safe_load_json(obj):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, str):
        obj = obj.strip()
        if not obj:
            return None
        try:
            return json.loads(obj)
        except Exception:
            return None
    return None


def normalize_text(text):
    if text is None:
        return ""
    return " ".join(str(text).strip().split())


def parse_gold(gold_output):
    data = safe_load_json(gold_output)
    if not data:
        return []

    entities = data.get("entities", [])
    results = []
    for e in entities:
        label = e.get("label")
        text = normalize_text(e.get("text"))
        if label and text:
            results.append((label, text))
    return results


def parse_pred(parsed_output):
    data = safe_load_json(parsed_output)
    if not data:
        return []

    results = []

    if "spans" in data:
        for e in data.get("spans", []):
            label = e.get("type") or e.get("label")
            text = normalize_text(e.get("text"))
            if label and text:
                results.append((label, text))

    elif "entities" in data:
        for e in data.get("entities", []):
            label = e.get("label") or e.get("type")
            text = normalize_text(e.get("text"))
            if label and text:
                results.append((label, text))

    return results


def counter_intersection(c1, c2):
    total = 0
    for k in c1:
        total += min(c1[k], c2.get(k, 0))
    return total


def prf(correct, pred, gold):
    precision = correct / pred if pred else 0.0
    recall = correct / gold if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=str, required=True)
    args = parser.parse_args()

    input_path = Path(args.input)

    total_docs = 0
    ok_docs = 0
    error_docs = 0

    total_gold = 0
    total_pred = 0
    total_correct = 0

    per_label_gold = defaultdict(int)
    per_label_pred = defaultdict(int)
    per_label_correct = defaultdict(int)

    with input_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            total_docs += 1
            row = json.loads(line)

            if row.get("status") != "ok":
                error_docs += 1
                continue

            ok_docs += 1

            gold_items = parse_gold(row.get("gold_output"))
            pred_items = parse_pred(row.get("teacher_output_parsed"))

            gold_counter = Counter(gold_items)
            pred_counter = Counter(pred_items)

            correct = counter_intersection(gold_counter, pred_counter)

            total_gold += sum(gold_counter.values())
            total_pred += sum(pred_counter.values())
            total_correct += correct

            for label, text in gold_items:
                per_label_gold[label] += 1

            for label, text in pred_items:
                per_label_pred[label] += 1

            for key in gold_counter:
                matched = min(gold_counter[key], pred_counter.get(key, 0))
                if matched > 0:
                    per_label_correct[key[0]] += matched

    precision, recall, f1 = prf(total_correct, total_pred, total_gold)

    print("=" * 60)
    print("DOC STATS")
    print("=" * 60)
    print(f"total_docs      : {total_docs}")
    print(f"ok_docs         : {ok_docs}")
    print(f"error_docs      : {error_docs}")
    print(f"parse_success   : {ok_docs / total_docs:.4f}" if total_docs else "parse_success   : 0.0000")

    print()
    print("=" * 60)
    print("GLOBAL ENTITY METRICS")
    print("=" * 60)
    print(f"gold_entities   : {total_gold}")
    print(f"pred_entities   : {total_pred}")
    print(f"correct_entities: {total_correct}")
    print(f"precision       : {precision:.4f}")
    print(f"recall          : {recall:.4f}")
    print(f"f1              : {f1:.4f}")

    print()
    print("=" * 60)
    print("PER-LABEL METRICS")
    print("=" * 60)

    labels = sorted(set(per_label_gold) | set(per_label_pred))
    for label in labels:
        g = per_label_gold[label]
        p = per_label_pred[label]
        c = per_label_correct[label]
        lp, lr, lf = prf(c, p, g)
        print(f"{label:20s} gold={g:5d} pred={p:5d} correct={c:5d} P={lp:.4f} R={lr:.4f} F1={lf:.4f}")


if __name__ == "__main__":
    main()