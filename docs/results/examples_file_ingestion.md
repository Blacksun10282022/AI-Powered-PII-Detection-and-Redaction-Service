# Examples File Ingestion Benchmark Summary

> Archived original-project result; not re-run for this edition. Some referenced prediction artifacts are not distributed.

- Dataset: 12 files from `examples/{docx,pdf,png,txt}`.
- Ingestion: `docx`, text-layer PDF via `pypdfium2`, text, and PaddleOCR PPStructureV3 for PNG.
- Inference: local vLLM OpenAI-compatible endpoints, `temperature=0.0`, `enable_thinking=false`, `response_format=json_object`.
- Metric: recovered-offset exact span match after parsing model JSON output; unrecoverable gold spans count as false negatives and unrecoverable predictions count as false positives.

## Parse Coverage

| Files | Parsed | Errors | Parse Success |
| ---: | ---: | ---: | ---: |
| 12 | 12 | 0 | 1.0000 |

## Main Metrics

| Model | Dataset | Docs OK | Precision | Recall | F1 | High-Risk Precision | High-Risk Recall | High-Risk F1 | Parse Success |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Student Qwen3.5-4B fine-tuned | examples_files | 12/12 | 0.9545 | 0.8750 | 0.9130 | 0.9167 | 0.7857 | 0.8462 | 1.0000 |
| Student Qwen3.5-4B base | examples_files | 12/12 | 0.8889 | 0.6667 | 0.7619 | 0.9286 | 0.9286 | 0.9286 | 1.0000 |
| Teacher Qwen3.6-35B-A3B | examples_files | 12/12 | 0.9524 | 0.8333 | 0.8889 | 0.9259 | 0.8929 | 0.9091 | 1.0000 |

## Error Cost And Throughput

| Model | Dataset | Over-Redaction Cost | Under-Redaction Cost | Mean Latency (s) | Median Latency (s) | P95 Latency (s) | Throughput docs/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Student Qwen3.5-4B fine-tuned | examples_files | 43 | 306.0 | 5.2807 | 0.3436 | 15.0370 | 0.1894 |
| Student Qwen3.5-4B base | examples_files | 77 | 212.0 | 3.2987 | 0.3479 | 8.2517 | 0.3031 |
| Teacher Qwen3.6-35B-A3B | examples_files | 43 | 218.0 | 4.2245 | 0.5572 | 12.2215 | 0.2367 |

## Per-Label Metrics

| Label | Fine-Tuned P/R/F1 | Base P/R/F1 | Teacher P/R/F1 |
| --- | ---: | ---: | ---: |
| au_bank_account | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 |
| au_bank_bsb | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 |
| au_driver_licence | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 |
| au_tfn | 0.0000 / 0.0000 / 0.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 |
| date | 1.0000 / 1.0000 / 1.0000 | 0.0000 / 0.0000 / 0.0000 | 1.0000 / 0.7500 / 0.8571 |
| email | 0.7500 / 0.7500 / 0.7500 | 0.7500 / 0.7500 / 0.7500 | 0.7500 / 0.7500 / 0.7500 |
| first_name | 1.0000 / 1.0000 / 1.0000 | 0.5000 / 0.2500 / 0.3333 | 1.0000 / 0.7500 / 0.8571 |
| last_name | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 0.5000 / 0.6667 | 1.0000 / 0.7500 / 0.8571 |
| phone_number | 0.7500 / 0.7500 / 0.7500 | 0.7500 / 0.7500 / 0.7500 | 0.7500 / 0.7500 / 0.7500 |
| street_address | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 0.7500 / 0.8571 |

## False Positives And False Negatives

| Model | False Positives | False Negatives |
| --- | --- | --- |
| Student Qwen3.5-4B fine-tuned | phone_number: 1, email: 1 | au_tfn: 4, phone_number: 1, email: 1 |
| Student Qwen3.5-4B base | first_name: 2, phone_number: 1, email: 1 | date: 4, first_name: 6, last_name: 4, phone_number: 1, email: 1 |
| Teacher Qwen3.6-35B-A3B | phone_number: 1, email: 1 | phone_number: 1, email: 1, first_name: 2, last_name: 2, date: 1, street_address: 1 |

## Notes

- Fine-tuned student has the best overall F1 on this file-ingestion set.
- Base student has the best high-risk recall/F1 here, mainly because the fine-tuned student missed all four TFNs.
- Teacher sits between the two on overall F1 and high-risk F1 for these 12 parsed examples.
- This is a very small smoke/regression set, so treat ranking as a pipeline sanity check rather than a stable model-quality conclusion.
