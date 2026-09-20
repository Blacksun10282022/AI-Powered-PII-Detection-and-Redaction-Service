from benchmarks.metrics import SpanMetrics


def test_span_metrics_compute_perfect_score_for_exact_match() -> None:
    document = "Email jane@sydney.edu.au and call 0412 345 678."
    gold = {
        "entities": [
            {"label": "email", "text": "jane@sydney.edu.au"},
            {"label": "phone_number", "text": "0412 345 678"},
        ]
    }
    pred = {
        "spans": [
            {"label": "email", "text": "jane@sydney.edu.au", "confidence": 0.99},
            {"label": "phone_number", "text": "0412 345 678", "confidence": 0.99},
        ]
    }

    metrics = SpanMetrics()
    metrics.add_document(document, gold, pred)
    report = metrics.to_dict()

    assert report["global"]["precision"] == 1.0
    assert report["global"]["recall"] == 1.0
    assert report["global"]["f1"] == 1.0


def test_span_metrics_counts_unrecoverable_gold_as_false_negative() -> None:
    metrics = SpanMetrics()

    metrics.add_document(
        document="OCR text lost the identifier.",
        gold_output={"entities": [{"label": "student_id", "text": "540123456"}]},
        predicted_output={"spans": []},
    )
    report = metrics.to_dict()

    assert report["global"]["gold"] == 1
    assert report["global"]["recall"] == 0.0
    assert report["false_negatives"] == {"student_id": 1}


def test_span_metrics_counts_unrecoverable_prediction_as_false_positive() -> None:
    metrics = SpanMetrics()

    metrics.add_document(
        document="No identifier here.",
        gold_output={"entities": []},
        predicted_output={"spans": [{"label": "student_id", "text": "540123456"}]},
    )
    report = metrics.to_dict()

    assert report["global"]["predicted"] == 1
    assert report["global"]["precision"] == 0.0
    assert report["false_positives"] == {"student_id": 1}
