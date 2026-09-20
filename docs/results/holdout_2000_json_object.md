# Holdout 2000 Benchmark Summary

> Archived original-project result; not re-run for this edition. Some referenced prediction artifacts are not distributed.

- Dataset: `data/evaluation/holdout_2000.jsonl`
- Selection: 2,000 rows from `usyd_pii_extraction_sft.jsonl` excluding the `subset_1000` training rows
- Inference: local vLLM OpenAI-compatible endpoints, `temperature=0.0`, `enable_thinking=false`, `response_format=json_object`
- Metric: recovered-offset exact span match after parsing model JSON output

| Model | Docs OK | Parse Success | Precision | Recall | F1 | High-Risk F1 | Over Cost | Under Cost | Throughput docs/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Teacher Qwen3.6-35B-A3B | 2000/2000 | 1.0000 | 0.9333 | 0.9662 | 0.9495 | 0.9812 | 22887 | 7602.0 | 0.3155 |
| Student Qwen3.5-4B base | 2000/2000 | 1.0000 | 0.9369 | 0.8961 | 0.9161 | 0.9744 | 20808 | 20370.0 | 0.7666 |
| Student Qwen3.5-4B fine-tuned | 2000/2000 | 1.0000 | 0.9845 | 0.9675 | 0.9759 | 0.9901 | 3382 | 10409.0 | 0.6164 |

## Key Deltas

- Fine-tuned student vs base student: F1 +0.0599, precision +0.0476, recall +0.0714.
- Fine-tuned student vs teacher: F1 +0.0265, precision +0.0512, recall +0.0013.
- High-risk F1: fine-tuned student 0.9901, teacher 0.9812, base student 0.9744.
