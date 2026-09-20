from dataclasses import dataclass


@dataclass(frozen=True)
class OffsetSpan:
    label: str
    text: str
    start: int
    end: int
    confidence: float


def recover_offsets(document: str, spans: list[dict]) -> list[OffsetSpan]:
    recovered: list[OffsetSpan] = []
    cursor = 0

    for span in spans:
        label = str(span.get("label") or span.get("type") or "")
        span_text = str(span.get("text") or "")
        confidence = float(span.get("confidence", 1.0))
        if not label or not span_text:
            continue

        if isinstance(span.get("start"), int) and isinstance(span.get("end"), int):
            start = int(span["start"])
            end = int(span["end"])
            if 0 <= start < end <= len(document):
                recovered.append(OffsetSpan(label, document[start:end], start, end, confidence))
                cursor = max(cursor, end)
                continue

        start = document.find(span_text, cursor)
        if start == -1:
            start = document.find(span_text)
        if start == -1:
            continue

        end = start + len(span_text)
        recovered.append(OffsetSpan(label, span_text, start, end, confidence))
        cursor = end

    return recovered


def merge_overlapping_spans(spans: list[OffsetSpan]) -> list[OffsetSpan]:
    ordered = sorted(spans, key=lambda item: (item.start, -(item.end - item.start), -item.confidence))
    merged: list[OffsetSpan] = []

    for span in ordered:
        if not merged:
            merged.append(span)
            continue

        previous = merged[-1]
        if span.start >= previous.end:
            merged.append(span)
            continue

        previous_score = (previous.end - previous.start, previous.confidence)
        current_score = (span.end - span.start, span.confidence)
        if current_score > previous_score:
            merged[-1] = span

    return merged


def redact_text(document: str, spans: list[OffsetSpan], mask_char: str = "*") -> str:
    chars = list(document)
    replacement = mask_char[:1] if mask_char else "*"
    for span in spans:
        for index in range(span.start, span.end):
            chars[index] = replacement
    return "".join(chars)
