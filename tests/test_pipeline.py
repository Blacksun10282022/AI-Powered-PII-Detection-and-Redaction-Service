from typing import Any

from backend.model import ModelClient
from backend.pipeline import RedactionPipeline
from backend.policy import load_policy
from backend.settings import Settings
from backend.taxonomy import load_taxonomy


class EchoStudentIdModel(ModelClient):
    def predict_spans(self, text: str) -> list[dict[str, Any]]:
        if "540123456" not in text:
            return []
        return [{"label": "student_id", "text": "540123456", "confidence": 0.99}]


def test_pipeline_chunks_long_documents_and_preserves_offsets() -> None:
    text = "Intro text.\n\n" + ("x" * 80) + "\n\nStudent ID 540123456"
    pipeline = RedactionPipeline(
        model_client=EchoStudentIdModel(),
        taxonomy=load_taxonomy("configs/taxonomy/v1.json"),
        policy=load_policy("configs/policies/v1.yaml"),
        settings=Settings(redaction_chunk_chars=60, redaction_chunk_overlap_chars=10),
    )

    response = pipeline.redact(text, "block")

    assert response.spans[0].start == text.index("540123456")
    assert response.redacted_text.endswith("Student ID *********")
