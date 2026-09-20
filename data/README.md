# Synthetic datasets

All datasets are synthetically generated for PII detection and redaction experiments. Names, contact details and identity/financial identifiers are synthetic test values, not supplied as records about real students, customers or patients.

Original filenames are retained for traceability.

| File | Rows | Purpose |
|---|---:|---|
| `train/usyd_pii_extraction_sft.jsonl` | 15,000 | Canonical source: instruction/input/output |
| `subsets/subset_1000.jsonl` | 1,000 | Fixed subset excluded from holdouts |
| `auto_labeled/subset_1000_teacher_v9.jsonl` | 1,000 | Gold labels, teacher predictions and status |
| `evaluation/holdout_2000.jsonl` | 2,000 | Fixed text benchmark |
| `evaluation/examples_files.jsonl` | 12 | Parsed examples with gold labels |
| `evaluation/manifest.json` | — | Split paths, seed and counts |

## Training targets and splits

Training maps `gold_output` from `subset_1000_teacher_v9.jsonl` to the response column. Teacher predictions in that file are not the configured training response. The 15,000-row source does not imply 15,000 successful teacher annotations.

Holdout exclusion uses uid when available, otherwise a hash of instruction/input/output. Sampling uses seed 42. Regenerate the 14,000-row full holdout with the command in [evaluation](../docs/evaluation.md).

Identical backups, intermediate annotations, full prediction dumps and the large multi-format stress set are omitted. The 12-file examples remain available.

The bundled material does not include a complete record of the original synthetic generation process. The supplied subset and holdout scripts reproduce selection/splitting, not the original generation of identities and documents.
