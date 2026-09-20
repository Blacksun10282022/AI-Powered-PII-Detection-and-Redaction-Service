from backend.redaction import recover_offsets, redact_text


def test_recover_offsets_preserves_document_order_for_repeated_text() -> None:
    document = "John emailed John at john@example.edu."
    spans = [
        {"label": "first_name", "text": "John", "confidence": 0.99},
        {"label": "first_name", "text": "John", "confidence": 0.99},
    ]

    recovered = recover_offsets(document, spans)

    assert [(span.start, span.end) for span in recovered] == [(0, 4), (13, 17)]


def test_redact_text_masks_only_span_offsets() -> None:
    document = "Student ID: 540123456."
    spans = recover_offsets(document, [{"label": "student_id", "text": "540123456", "confidence": 0.99}])

    redacted = redact_text(document, spans, mask_char="*")

    assert redacted == "Student ID: *********."
