import json
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any

from backend.redaction import OffsetSpan, recover_offsets

HIGH_RISK_LABELS = {
    "student_id",
    "email",
    "phone_number",
    "street_address",
    "date_of_birth",
    "au_tfn",
    "au_medicare",
    "au_passport",
    "au_driver_licence",
    "au_bank_bsb",
    "au_bank_account",
}

UNDER_REDACTION_WEIGHTS = {
    "au_tfn": 5.0,
    "au_medicare": 5.0,
    "au_passport": 5.0,
    "au_driver_licence": 5.0,
    "au_bank_bsb": 5.0,
    "au_bank_account": 5.0,
    "date_of_birth": 4.0,
    "student_id": 3.0,
    "email": 2.0,
    "phone_number": 2.0,
    "street_address": 2.0,
}


@dataclass(frozen=True)
class MetricResult:
    precision: float
    recall: float
    f1: float
    correct: int
    predicted: int
    gold: int


def safe_load_json(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            return None
    return None


def normalize_text(text: Any) -> str:
    return " ".join(str(text or "").strip().split())


def parse_entities(value: Any) -> list[dict[str, Any]]:
    data = safe_load_json(value)
    if not data:
        return []

    key = "spans" if "spans" in data else "entities"
    entities = []
    for item in data.get(key, []):
        if not isinstance(item, dict):
            continue
        label = item.get("label") or item.get("type")
        text = normalize_text(item.get("text"))
        if label and text:
            entities.append(
                {
                    "label": label,
                    "text": text,
                    "start": item.get("start"),
                    "end": item.get("end"),
                    "confidence": item.get("confidence", 1.0),
                }
            )
    return entities


def entities_to_offset_spans(document: str, entities: list[dict[str, Any]]) -> list[OffsetSpan]:
    return recover_offsets(document, entities)


def entity_key(entity: dict[str, Any]) -> tuple[str, str]:
    return (str(entity.get("label") or entity.get("type") or ""), normalize_text(entity.get("text")))


def missing_entity_counts(entities: list[dict[str, Any]], spans: list[OffsetSpan]) -> Counter[tuple[str, str]]:
    entity_counter = Counter(entity_key(entity) for entity in entities)
    span_counter = Counter((span.label, normalize_text(span.text)) for span in spans)
    return entity_counter - span_counter


def span_key(span: OffsetSpan) -> tuple[str, int, int, str]:
    return (span.label, span.start, span.end, normalize_text(span.text))


def prf(correct: int, predicted: int, gold: int) -> MetricResult:
    precision = correct / predicted if predicted else 0.0
    recall = correct / gold if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return MetricResult(
        precision=precision,
        recall=recall,
        f1=f1,
        correct=correct,
        predicted=predicted,
        gold=gold,
    )


class SpanMetrics:
    def __init__(self) -> None:
        self.total_docs = 0
        self.ok_docs = 0
        self.error_docs = 0
        self.gold_count = 0
        self.pred_count = 0
        self.correct_count = 0
        self.per_label_gold: Counter[str] = Counter()
        self.per_label_pred: Counter[str] = Counter()
        self.per_label_correct: Counter[str] = Counter()
        self.false_positives: Counter[str] = Counter()
        self.false_negatives: Counter[str] = Counter()
        self.over_redaction_cost = 0
        self.under_redaction_cost = 0.0

    def add_document(self, document: str, gold_output: Any, predicted_output: Any, status: str = "ok") -> None:
        self.total_docs += 1
        gold_entities = parse_entities(gold_output)
        gold_spans = entities_to_offset_spans(document, gold_entities)
        missing_gold = missing_entity_counts(gold_entities, gold_spans)

        if status != "ok":
            self.error_docs += 1
            self.gold_count += len(gold_spans)
            for span in gold_spans:
                self.per_label_gold[span.label] += 1
                self.false_negatives[span.label] += 1
                self.under_redaction_cost += _under_redaction_cost(span)
            self._add_missing_gold(missing_gold)
            return

        self.ok_docs += 1
        pred_entities = parse_entities(predicted_output)
        pred_spans = entities_to_offset_spans(document, pred_entities)
        missing_pred = missing_entity_counts(pred_entities, pred_spans)

        gold_counter = Counter(span_key(span) for span in gold_spans)
        pred_counter = Counter(span_key(span) for span in pred_spans)
        matched_counter: Counter[tuple[str, int, int, str]] = Counter()

        for key, gold_value in gold_counter.items():
            matched_counter[key] = min(gold_value, pred_counter.get(key, 0))

        self.gold_count += sum(gold_counter.values())
        self.pred_count += sum(pred_counter.values())
        self.correct_count += sum(matched_counter.values())
        self._add_missing_gold(missing_gold)
        self._add_missing_pred(missing_pred)

        for span in gold_spans:
            self.per_label_gold[span.label] += 1
        for span in pred_spans:
            self.per_label_pred[span.label] += 1

        for key, matched in matched_counter.items():
            if matched:
                self.per_label_correct[key[0]] += matched

        for key, count in (pred_counter - gold_counter).items():
            label, start, end, _ = key
            self.false_positives[label] += count
            self.over_redaction_cost += (end - start) * count

        for key, count in (gold_counter - pred_counter).items():
            label, start, end, text = key
            self.false_negatives[label] += count
            self.under_redaction_cost += _under_redaction_cost(
                OffsetSpan(label=label, text=text, start=start, end=end, confidence=1.0)
            ) * count

    def _add_missing_gold(self, missing: Counter[tuple[str, str]]) -> None:
        for (label, text), count in missing.items():
            if not label or not text:
                continue
            self.gold_count += count
            self.per_label_gold[label] += count
            self.false_negatives[label] += count
            self.under_redaction_cost += len(text) * UNDER_REDACTION_WEIGHTS.get(label, 1.0) * count

    def _add_missing_pred(self, missing: Counter[tuple[str, str]]) -> None:
        for (label, text), count in missing.items():
            if not label or not text:
                continue
            self.pred_count += count
            self.per_label_pred[label] += count
            self.false_positives[label] += count
            self.over_redaction_cost += len(text) * count

    def to_dict(self) -> dict[str, Any]:
        global_metrics = prf(self.correct_count, self.pred_count, self.gold_count)
        labels = sorted(set(self.per_label_gold) | set(self.per_label_pred))
        per_label = {}
        for label in labels:
            result = prf(self.per_label_correct[label], self.per_label_pred[label], self.per_label_gold[label])
            per_label[label] = asdict(result)

        high_risk_labels = sorted(set(labels) & HIGH_RISK_LABELS)
        high_risk_correct = sum(self.per_label_correct[label] for label in high_risk_labels)
        high_risk_pred = sum(self.per_label_pred[label] for label in high_risk_labels)
        high_risk_gold = sum(self.per_label_gold[label] for label in high_risk_labels)

        return {
            "documents": {
                "total": self.total_docs,
                "ok": self.ok_docs,
                "error": self.error_docs,
                "parse_success": self.ok_docs / self.total_docs if self.total_docs else 0.0,
            },
            "global": asdict(global_metrics),
            "high_risk": asdict(prf(high_risk_correct, high_risk_pred, high_risk_gold)),
            "per_label": per_label,
            "costs": {
                "over_redaction_cost": self.over_redaction_cost,
                "under_redaction_cost": self.under_redaction_cost,
            },
            "false_positives": dict(self.false_positives),
            "false_negatives": dict(self.false_negatives),
        }


def _under_redaction_cost(span: OffsetSpan) -> float:
    return (span.end - span.start) * UNDER_REDACTION_WEIGHTS.get(span.label, 1.0)
