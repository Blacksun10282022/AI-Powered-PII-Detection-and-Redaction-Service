from .model import ModelClient
from .policy import PolicyConfig
from .postprocess import normalize_raw_spans
from .redaction import OffsetSpan, merge_overlapping_spans, redact_text
from .schemas import Mode, RedactResponse, Span
from .settings import Settings
from .taxonomy import Taxonomy


class RedactionPipeline:
    def __init__(self, model_client: ModelClient, taxonomy: Taxonomy, policy: PolicyConfig, settings: Settings):
        self._model_client = model_client
        self._taxonomy = taxonomy
        self._policy = policy
        self._settings = settings

    def redact(self, text: str, mode: Mode) -> RedactResponse:
        normalized = self._predict_normalized_spans(text)
        selected = self._apply_thresholds(normalized, mode)
        selected = merge_overlapping_spans(selected)
        redacted_text = redact_text(text, selected, self._policy.default_mask_char)
        action = self._policy.action_for(mode)

        return RedactResponse(
            redacted_text=redacted_text,
            spans=[
                Span(
                    label=span.label,
                    text=span.text,
                    start=span.start,
                    end=span.end,
                    confidence=span.confidence,
                    action=action,  # type: ignore[arg-type]
                )
                for span in selected
            ],
            mode=mode,
            taxonomy_version=self._taxonomy.version,
            policy_version=self._policy.version,
            model_version=self._settings.model_version,
        )

    def _apply_thresholds(self, spans: list[OffsetSpan], mode: Mode) -> list[OffsetSpan]:
        selected = []
        for span in spans:
            if span.confidence >= self._policy.threshold_for(mode, span.label):
                selected.append(span)
        return selected

    def _predict_normalized_spans(self, text: str) -> list[OffsetSpan]:
        chunk_chars = self._settings.redaction_chunk_chars
        if chunk_chars <= 0 or len(text) <= chunk_chars:
            raw_spans = self._model_client.predict_spans(text)
            return normalize_raw_spans(raw_spans, text, self._taxonomy)

        spans: list[OffsetSpan] = []
        for start, chunk in _iter_text_chunks(
            text,
            chunk_chars=chunk_chars,
            overlap_chars=self._settings.redaction_chunk_overlap_chars,
        ):
            raw_spans = self._model_client.predict_spans(chunk)
            for span in normalize_raw_spans(raw_spans, chunk, self._taxonomy):
                spans.append(
                    OffsetSpan(
                        label=span.label,
                        text=span.text,
                        start=start + span.start,
                        end=start + span.end,
                        confidence=span.confidence,
                    )
                )
        return merge_overlapping_spans(spans)


def _iter_text_chunks(text: str, chunk_chars: int, overlap_chars: int) -> list[tuple[int, str]]:
    chunks: list[tuple[int, str]] = []
    start = 0
    text_length = len(text)
    overlap = max(0, min(overlap_chars, chunk_chars // 3))

    while start < text_length:
        target_end = min(text_length, start + chunk_chars)
        end = _find_chunk_boundary(text, start, target_end)
        if end <= start:
            end = target_end
        chunks.append((start, text[start:end]))
        if end >= text_length:
            break
        start = max(end - overlap, start + 1)
    return chunks


def _find_chunk_boundary(text: str, start: int, target_end: int) -> int:
    if target_end >= len(text):
        return len(text)
    window_start = max(start, target_end - 1000)
    for marker in ("\n\n", "\n", ". "):
        index = text.rfind(marker, window_start, target_end)
        if index > start:
            return index + len(marker)
    return target_end
