import argparse
import asyncio
import json
import statistics
import time
from pathlib import Path
from typing import Any

import httpx
import yaml
from openai import AsyncOpenAI, OpenAI

from benchmarks.metrics import SpanMetrics

LABELS = [
    "first_name",
    "last_name",
    "student_id",
    "email",
    "phone_number",
    "street_address",
    "date_of_birth",
    "date",
    "au_tfn",
    "au_medicare",
    "au_passport",
    "au_driver_licence",
    "au_bank_bsb",
    "au_bank_account",
]

PII_RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "pii_extraction_response",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "spans": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string"},
                            "label": {"type": "string", "enum": LABELS},
                            "confidence": {"type": "number"},
                        },
                        "required": ["text", "label", "confidence"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["spans"],
            "additionalProperties": False,
        },
    },
}


def load_jsonl(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            stripped = line.strip()
            if not stripped:
                continue
            rows.append(json.loads(stripped))
            if limit and len(rows) >= limit:
                break
    return rows


def extract_json(text: str) -> dict[str, Any]:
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


class OpenAIChatAdapter:
    def __init__(self, config: dict[str, Any], max_tokens: int, response_format: str):
        self.name = config["name"]
        self.model = config["model"]
        self.max_tokens = max_tokens
        self.response_format = response_format
        self.client = OpenAI(
            base_url=config["base_url"],
            api_key=config.get("api_key", "EMPTY"),
            timeout=config.get("timeout_seconds", 120),
        )
        self.async_client = AsyncOpenAI(
            base_url=config["base_url"],
            api_key=config.get("api_key", "EMPTY"),
            timeout=config.get("timeout_seconds", 120),
        )

    def _request_kwargs(self, row: dict[str, Any]) -> dict[str, Any]:
        system_prompt = (
            "You are a strict PII extraction assistant. Return JSON only. "
            "Use only the provided labels. The response must have the shape "
            "{\"spans\":[{\"text\":\"...\",\"label\":\"...\",\"confidence\":0.0}]}."
        )
        user_prompt = f"Labels: {LABELS}\n\nInstruction:\n{row['instruction']}\n\nText:\n{row['input']}"
        kwargs = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": self.max_tokens,
            "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
        }
        if self.response_format == "json_object":
            kwargs["response_format"] = {"type": "json_object"}
        elif self.response_format == "json_schema":
            kwargs["response_format"] = PII_RESPONSE_FORMAT
        return kwargs

    def predict(self, row: dict[str, Any]) -> dict[str, Any]:
        response = self.client.chat.completions.create(**self._request_kwargs(row))
        raw = response.choices[0].message.content or ""
        return extract_json(raw)

    async def predict_async(self, row: dict[str, Any]) -> dict[str, Any]:
        response = await self.async_client.chat.completions.create(**self._request_kwargs(row))
        raw = response.choices[0].message.content or ""
        return extract_json(raw)

    async def aclose(self) -> None:
        await self.async_client.close()


class RedactionAPIAdapter:
    def __init__(self, config: dict[str, Any]):
        self.name = config["name"]
        self.base_url = config["base_url"].rstrip("/")
        self.mode = config.get("mode", "block")
        self.timeout = config.get("timeout_seconds", 120)

    def predict(self, row: dict[str, Any]) -> dict[str, Any]:
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base_url}/v1/redact",
                json={"text": row["input"], "mode": self.mode},
            )
            response.raise_for_status()
            data = response.json()
        return {"spans": data.get("spans", [])}

    async def predict_async(self, row: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/v1/redact",
                json={"text": row["input"], "mode": self.mode},
            )
            response.raise_for_status()
            data = response.json()
        return {"spans": data.get("spans", [])}


def build_adapter(config: dict[str, Any], max_tokens: int, response_format: str):
    adapter = config["adapter"]
    if adapter == "openai_chat":
        return OpenAIChatAdapter(config, max_tokens=max_tokens, response_format=response_format)
    if adapter == "redaction_api":
        return RedactionAPIAdapter(config)
    raise ValueError(f"Unsupported adapter: {adapter}")


def sample_id_for(row: dict[str, Any], index: int) -> str:
    return row.get("sample_id") or row.get("uid") or f"sample_{index}"


def load_existing_predictions(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}

    predictions = {}
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            stripped = line.strip()
            if not stripped:
                continue
            item = json.loads(stripped)
            sample_id = item.get("sample_id")
            if sample_id:
                predictions[sample_id] = item
    return predictions


def run_model(adapter: Any, rows: list[dict[str, Any]], output_path: Path, sleep_seconds: float) -> dict[str, Any]:
    metrics = SpanMetrics()
    latencies = []
    wall_started = time.perf_counter()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        for index, row in enumerate(rows, start=1):
            started = time.perf_counter()
            status = "ok"
            error = None
            prediction: dict[str, Any] | None = None
            try:
                prediction = adapter.predict(row)
            except Exception as exc:
                status = "error"
                error = str(exc)

            elapsed = time.perf_counter() - started
            latencies.append(elapsed)
            metrics.add_document(
                document=row["input"],
                gold_output=row.get("output"),
                predicted_output=prediction,
                status=status,
            )
            file.write(
                json.dumps(
                    {
                        "sample_id": row.get("sample_id") or row.get("uid") or f"sample_{index}",
                        "input": row["input"],
                        "gold_output": row.get("output"),
                        "prediction": prediction,
                        "status": status,
                        "error": error,
                        "latency_seconds": elapsed,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            file.flush()
            if sleep_seconds:
                time.sleep(sleep_seconds)

    report = metrics.to_dict()
    report["latency"] = latency_report(latencies, time.perf_counter() - wall_started)
    return report


async def run_model_concurrent(
    adapter: Any,
    rows: list[dict[str, Any]],
    output_path: Path,
    sleep_seconds: float,
    concurrency: int,
    resume: bool = False,
) -> dict[str, Any]:
    metrics = SpanMetrics()
    latencies = []
    semaphore = asyncio.Semaphore(concurrency)
    wall_started = time.perf_counter()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    existing_predictions = load_existing_predictions(output_path) if resume else {}

    for item in existing_predictions.values():
        latencies.append(item.get("latency_seconds", 0.0))
        metrics.add_document(
            document=item["input"],
            gold_output=item.get("gold_output"),
            predicted_output=item.get("prediction"),
            status=item.get("status", "error"),
        )

    pending_rows = [
        (index, row)
        for index, row in enumerate(rows, start=1)
        if sample_id_for(row, index) not in existing_predictions
    ]

    async def predict_one(index: int, row: dict[str, Any]) -> dict[str, Any]:
        async with semaphore:
            started = time.perf_counter()
            status = "ok"
            error = None
            prediction: dict[str, Any] | None = None
            try:
                if hasattr(adapter, "predict_async"):
                    prediction = await adapter.predict_async(row)
                else:
                    prediction = await asyncio.to_thread(adapter.predict, row)
            except Exception as exc:
                status = "error"
                error = str(exc)

            if sleep_seconds:
                await asyncio.sleep(sleep_seconds)

            return {
                "index": index,
                "row": row,
                "status": status,
                "error": error,
                "prediction": prediction,
                "latency_seconds": time.perf_counter() - started,
            }

    tasks = [asyncio.create_task(predict_one(index, row)) for index, row in pending_rows]
    mode = "a" if resume and existing_predictions else "w"
    with output_path.open(mode, encoding="utf-8") as file:
        for completed, task in enumerate(asyncio.as_completed(tasks), start=1):
            result = await task
            row = result["row"]
            elapsed = result["latency_seconds"]
            latencies.append(elapsed)
            metrics.add_document(
                document=row["input"],
                gold_output=row.get("output"),
                predicted_output=result["prediction"],
                status=result["status"],
            )
            file.write(
                json.dumps(
                    {
                        "sample_id": sample_id_for(row, result["index"]),
                        "input": row["input"],
                        "gold_output": row.get("output"),
                        "prediction": result["prediction"],
                        "status": result["status"],
                        "error": result["error"],
                        "latency_seconds": elapsed,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            file.flush()
            total_completed = len(existing_predictions) + completed
            if total_completed % 100 == 0:
                print(f"{adapter.name}: completed {total_completed}/{len(rows)} documents", flush=True)

    if hasattr(adapter, "aclose"):
        await adapter.aclose()

    report = metrics.to_dict()
    report["latency"] = latency_report(latencies, time.perf_counter() - wall_started)
    report["resume"] = {
        "existing_predictions": len(existing_predictions),
        "new_predictions": len(pending_rows),
    }
    return report


def latency_report(latencies: list[float], wall_seconds: float) -> dict[str, float]:
    return {
        "mean_seconds": statistics.mean(latencies) if latencies else 0.0,
        "median_seconds": statistics.median(latencies) if latencies else 0.0,
        "p95_seconds": percentile(latencies, 95),
        "wall_seconds": wall_seconds,
        "throughput_docs_per_second": len(latencies) / wall_seconds if latencies and wall_seconds else 0.0,
    }


def percentile(values: list[float], percentile_value: int) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = round((percentile_value / 100) * (len(ordered) - 1))
    return ordered[index]


def write_markdown_report(path: Path, reports: dict[str, Any]) -> None:
    lines = ["# PII Benchmark Report", ""]
    for model_name, report in reports.items():
        global_metrics = report["global"]
        docs = report["documents"]
        latency = report["latency"]
        lines.extend(
            [
                f"## {model_name}",
                "",
                f"- Documents: {docs['total']} total, {docs['ok']} ok, {docs['error']} error",
                f"- Parse success: {docs['parse_success']:.4f}",
                f"- Precision: {global_metrics['precision']:.4f}",
                f"- Recall: {global_metrics['recall']:.4f}",
                f"- F1: {global_metrics['f1']:.4f}",
                f"- Mean latency: {latency['mean_seconds']:.4f}s",
                f"- P95 latency: {latency['p95_seconds']:.4f}s",
                f"- Throughput: {latency['throughput_docs_per_second']:.4f} docs/s",
                "",
                "| Label | Precision | Recall | F1 | Gold | Predicted | Correct |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for label, item in report["per_label"].items():
            lines.append(
                f"| {label} | {item['precision']:.4f} | {item['recall']:.4f} | {item['f1']:.4f} | "
                f"{item['gold']} | {item['predicted']} | {item['correct']} |"
            )
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run comparable PII extraction benchmarks across model endpoints.")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--models-config", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--sleep", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=1500)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument(
        "--response-format",
        choices=["none", "json_object", "json_schema"],
        default="json_object",
    )
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    rows = load_jsonl(args.dataset, limit=args.limit)
    model_configs = yaml.safe_load(args.models_config.read_text(encoding="utf-8"))["models"]
    all_reports: dict[str, Any] = {}

    for model_config in model_configs:
        adapter = build_adapter(
            model_config,
            max_tokens=args.max_tokens,
            response_format=args.response_format,
        )
        predictions_path = args.output_dir / f"{adapter.name}_predictions.jsonl"
        if args.concurrency > 1:
            report = asyncio.run(
                run_model_concurrent(
                    adapter,
                    rows,
                    predictions_path,
                    sleep_seconds=args.sleep,
                    concurrency=args.concurrency,
                    resume=args.resume,
                )
            )
        else:
            report = run_model(adapter, rows, predictions_path, sleep_seconds=args.sleep)
        all_reports[adapter.name] = report

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "report.json").write_text(json.dumps(all_reports, indent=2), encoding="utf-8")
    write_markdown_report(args.output_dir / "report.md", all_reports)
    print(json.dumps(all_reports, indent=2))


if __name__ == "__main__":
    main()
