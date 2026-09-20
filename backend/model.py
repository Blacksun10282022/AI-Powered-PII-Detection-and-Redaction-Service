import json
import re
from abc import ABC, abstractmethod
from typing import Any

from openai import OpenAI

from .settings import Settings
from .taxonomy import Taxonomy


class ModelClient(ABC):
    @abstractmethod
    def predict_spans(self, text: str) -> list[dict[str, Any]]:
        raise NotImplementedError


class RuleBasedModelClient(ModelClient):
    def predict_spans(self, text: str) -> list[dict[str, Any]]:
        patterns = [
            ("email", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", 0.99),
            ("phone_number", r"(?:\+61\s?)?(?:\(?0\d\)?[\s-]?)?\d{4}[\s-]?\d{4}", 0.90),
            ("student_id", r"\b540\d{6}\b", 0.95),
            ("au_bank_bsb", r"\b\d{3}-\d{3}\b", 0.95),
            ("au_tfn", r"\b\d{3}[\s-]?\d{3}[\s-]?\d{3}\b", 0.70),
            ("date", r"\b\d{1,2}/\d{1,2}/\d{4}\b", 0.85),
        ]
        spans: list[dict[str, Any]] = []
        for label, pattern, confidence in patterns:
            for match in re.finditer(pattern, text):
                spans.append(
                    {
                        "label": label,
                        "text": match.group(0),
                        "start": match.start(),
                        "end": match.end(),
                        "confidence": confidence,
                    }
                )
        return sorted(spans, key=lambda item: item["start"])


class OpenAICompatibleModelClient(ModelClient):
    def __init__(self, settings: Settings, taxonomy: Taxonomy):
        if not settings.openai_model:
            raise ValueError("OPENAI_MODEL must be set when MODEL_BACKEND=openai.")

        self._client = OpenAI(
            base_url=settings.openai_base_url,
            api_key=settings.openai_api_key,
            timeout=settings.request_timeout_seconds,
        )
        self._model = settings.openai_model
        self._labels = sorted(taxonomy.label_names)

    def predict_spans(self, text: str) -> list[dict[str, Any]]:
        system_prompt = (
            "You are a strict PII extraction assistant. Return JSON only. "
            "Use only labels from the provided taxonomy. "
            "The response must have the shape {\"spans\":[{\"text\":\"...\",\"label\":\"...\",\"confidence\":0.0}]}."
        )
        user_prompt = f"Labels: {self._labels}\n\nText:\n{text}"
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
            max_tokens=1500,
            response_format={"type": "json_object"},
            extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        )
        content = response.choices[0].message.content or "{}"
        parsed = _extract_json(content)
        if "spans" in parsed:
            return list(parsed.get("spans", []))
        if "entities" in parsed:
            return list(parsed.get("entities", []))
        return []


def _extract_json(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```json"):
        stripped = stripped[len("```json") :].strip()
    elif stripped.startswith("```"):
        stripped = stripped[len("```") :].strip()
    if stripped.endswith("```"):
        stripped = stripped[:-3].strip()

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start >= 0 and end > start:
        stripped = stripped[start : end + 1]
    return json.loads(stripped)


def build_model_client(settings: Settings, taxonomy: Taxonomy) -> ModelClient:
    if settings.model_backend == "openai":
        return OpenAICompatibleModelClient(settings, taxonomy)
    if settings.model_backend == "rule_based":
        return RuleBasedModelClient()
    raise ValueError(f"Unsupported MODEL_BACKEND: {settings.model_backend}")
