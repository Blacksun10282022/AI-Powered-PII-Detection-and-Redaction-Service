from .redaction import OffsetSpan, merge_overlapping_spans, recover_offsets
from .taxonomy import Taxonomy


def normalize_raw_spans(raw_spans: list[dict], document: str, taxonomy: Taxonomy) -> list[OffsetSpan]:
    valid_raw: list[dict] = []
    for span in raw_spans:
        label = span.get("label") or span.get("type")
        if label not in taxonomy.label_names:
            continue
        span["confidence"] = max(0.0, min(1.0, float(span.get("confidence", 1.0))))
        valid_raw.append(span)

    return merge_overlapping_spans(recover_offsets(document, valid_raw))
