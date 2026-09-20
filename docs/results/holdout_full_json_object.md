# Holdout Full Benchmark Summary

> Archived original-project result; not re-run for this edition. Some referenced prediction artifacts are not distributed.

- Dataset: all 14,000 examples after excluding the `subset_1000` training rows.
- Inference: local vLLM OpenAI-compatible endpoints, `temperature=0.0`, `enable_thinking=false`, `response_format=json_object`.
- Metric: recovered-offset exact span match after parsing model JSON output.
- Teacher source: fresh full rerun with `existing_predictions=0` and `new_predictions=14000`.

## Main Metrics

| Model | Dataset | Docs OK | Precision | Recall | F1 | High-Risk Precision | High-Risk Recall | High-Risk F1 | Parse Success |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Teacher Qwen3.6-35B-A3B | holdout_full | 13999/14000 | 0.9344 | 0.9672 | 0.9505 | 0.9661 | 0.9963 | 0.9810 | 0.9999 |
| Student Qwen3.5-4B base | holdout_full | 14000/14000 | 0.9364 | 0.8957 | 0.9156 | 0.9637 | 0.9834 | 0.9734 | 1.0000 |
| Student Qwen3.5-4B fine-tuned | holdout_full | 14000/14000 | 0.9857 | 0.9695 | 0.9775 | 0.9926 | 0.9882 | 0.9904 | 1.0000 |

## Error Cost And Throughput

| Model | Dataset | Over-Redaction Cost | Under-Redaction Cost | Mean Latency (s) | P95 Latency (s) | Throughput docs/s |
| --- | --- | --- | --- | --- | --- | --- |
| Teacher Qwen3.6-35B-A3B | holdout_full | 159390 | 55213.0 | 25.4966 | 34.5066 | 0.3137 |
| Student Qwen3.5-4B base | holdout_full | 148812 | 144664.0 | 10.5094 | 15.0806 | 0.7609 |
| Student Qwen3.5-4B fine-tuned | holdout_full | 23107 | 68316.0 | 13.0771 | 17.6302 | 0.6116 |

## Notes

- Fine-tuned student has the best overall precision, recall, and F1 on the full holdout set.
- Teacher has one parse error in the fresh full run; base and fine-tuned student both have 100% parse success.
- Teacher remains strongest on high-risk recall, while fine-tuned student is close and has much lower over-redaction cost.
- Teacher parse/error sample: `usyd_pii_extraction_sft_14248` (`error`): Expecting ',' delimiter: line 18 column 6 (char 280)
