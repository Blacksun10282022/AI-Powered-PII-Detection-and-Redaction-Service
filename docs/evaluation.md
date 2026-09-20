# Evaluation and reproducibility

Summaries in [results/](results/) are archived from the original project snapshot retained through May 2026. They have not been re-measured with this edition's dependency versions.

## Data and metrics

- All bundled datasets and documents are synthetic.
- The source has 15,000 rows. The fixed 1,000-row subset is excluded by identity before holdout selection.
- The 2,000-row holdout is included. The 14,000-row full holdout can be regenerated.
- Benchmark metrics use exact recovered character spans after JSON parsing. Unrecoverable gold/predicted entities count toward false negatives/positives.
- Reports separate overall and high-risk P/R/F1, per-label errors, weighted error costs, parse success, latency and throughput.
- `scripts/evaluate_teacher_outputs.py` uses label/text entity matching; its results are not interchangeable with exact-offset metrics.

| Experiment | Summary | Included data |
|---|---|---|
| Text holdout, 2,000 rows | [Report](results/holdout_2000_json_object.md) | Fixed holdout |
| Text holdout, 14,000 rows | [Report](results/holdout_full_json_object.md) | Rebuild from source |
| File smoke set, 12 files | [Report](results/examples_file_ingestion.md) | Files and parsed records |
| Document benchmark, 2,000 files | [Report](results/robustness_file_ingestion.md) | Summary only |

Fine-tuned student overall F1 on the full text holdout was 0.9775 versus teacher 0.9505. Teacher high-risk recall was higher: 0.9963 versus 0.9882. Teacher high-risk recall was also higher on the document benchmark: 0.9790 versus 0.9640.

The 12-file smoke set is too small for stable rankings and exposed missed TFNs in the fine-tuned student. Keep per-class limitations alongside overall scores.

Throughput reflects the original hardware, serving setup and concurrency. The retained material does not include a complete same-condition comparison of all training checkpoints. These results are not hardware-independent guarantees.

## Recreate holdouts

Run from the repository root:

```bash
python -m benchmarks.make_holdout_sets --source data/train/usyd_pii_extraction_sft.jsonl --exclude data/subsets/subset_1000.jsonl --output-dir outputs/holdouts --sample-size 2000 --seed 42
```

This writes the 2,000-row and 14,000-row holdouts plus a manifest under ignored `outputs/`, preserving bundled data.

## Check the API benchmark path

Start the default API, then:

```bash
python -m benchmarks.benchmark_models --dataset data/evaluation/holdout_2000.jsonl --models-config benchmarks/api_smoke.example.yaml --output-dir outputs/api-smoke --limit 20
```

With the default backend this is a rule-based integration check, not a Qwen quality reproduction.

## Compare models

Copy `benchmarks/model_endpoints.example.yaml` to ignored `benchmarks/model_endpoints.local.yaml`. Configure server URLs, served model names and credentials locally, then:

```bash
python -m benchmarks.benchmark_models --dataset data/evaluation/holdout_2000.jsonl --models-config benchmarks/model_endpoints.local.yaml --output-dir outputs/holdout-2000
```

Reproducing archived results additionally requires the original model weights, serving configuration and compatible hardware. See [training](../training/README.md). Those weights are not bundled, and no fresh trained-model score is claimed.
