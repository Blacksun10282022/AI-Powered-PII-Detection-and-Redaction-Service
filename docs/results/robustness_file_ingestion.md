# Robustness File Ingestion Benchmark

> Archived original-project result; not re-run for this edition. Some referenced prediction artifacts are not distributed.

## Dataset and parsing

- Dataset: `data/evaluation/robustness_files.jsonl`
- Files: 2000/2000 parsed, 0 errors, parse success 1.0000
- OCR engine: `pp_structurev3`, fallback: `paddleocr`, timeout: `300.0` seconds
- OCR subprocess isolation for this batch: `False`
- Dataset build wall time: 12800.6s

| Sample kind | Count |
| --- | ---: |
| clean | 300 |
| hard_negative | 400 |
| no_pii | 400 |
| ocr_noise | 300 |
| scan | 300 |
| table | 300 |

| Parser | Count | Sum s | Mean s | P95 s |
| --- | ---: | ---: | ---: | ---: |
| docx | 500 | 0.1 | 0.0002 | 0.0004 |
| paddleocr_pp_structurev3 | 500 | 11037.2 | 22.0744 | 24.6952 |
| paddleocr_pp_structurev3_pdf_rendered | 75 | 1761.8 | 23.4905 | 26.0743 |
| pdf_text_pypdfium2 | 425 | 0.3 | 0.0008 | 0.0012 |
| text | 500 | 0.0 | 0.0001 | 0.0002 |

## Model summary

| Model | Global P | Global R | Global F1 | High-risk P | High-risk R | High-risk F1 | Correct | Pred | Gold |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fine-tuned student | 0.9711 | 0.9656 | 0.9683 | 0.9648 | 0.9640 | 0.9644 | 11861 | 12214 | 12284 |
| Base student | 0.9210 | 0.8823 | 0.9012 | 0.9499 | 0.9595 | 0.9547 | 10838 | 11768 | 12284 |
| Teacher | 0.9321 | 0.9683 | 0.9499 | 0.9566 | 0.9790 | 0.9676 | 11895 | 12761 | 12284 |

| Model | Over-redaction cost | Under-redaction cost | Mean s | Median s | P95 s | Wall s | Docs/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fine-tuned student | 6225.0 | 15249.0 | 8.0056 | 10.5036 | 16.6499 | 2001.6 | 0.9992 |
| Base student | 16494.0 | 21183.0 | 6.3103 | 7.3100 | 15.0429 | 1577.8 | 1.2676 |
| Teacher | 14980.0 | 11186.0 | 15.9531 | 20.6147 | 31.2019 | 3988.7 | 0.5014 |

## Top errors

| Model | Top false positives | Top false negatives |
| --- | --- | --- |
| Fine-tuned student | student_id=89, street_address=62, date=46, email=43, first_name=37 | first_name=103, au_tfn=66, street_address=60, last_name=57, au_medicare=26 |
| Base student | date=332, first_name=213, email=188, street_address=65, student_id=27 | first_name=666, last_name=426, phone_number=88, street_address=72, date=67 |
| Teacher | date=470, email=197, street_address=57, first_name=54, last_name=27 | first_name=122, last_name=104, street_address=78, phone_number=23, date=14 |

## Per-label metrics

### Fine-tuned student

| Label | Precision | Recall | F1 | Gold | Predicted | Correct | FP | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| au_bank_account | 0.9933 | 0.9770 | 0.9851 | 304 | 299 | 297 | 2 | 7 |
| au_bank_bsb | 0.9933 | 0.9770 | 0.9851 | 304 | 299 | 297 | 2 | 7 |
| au_driver_licence | 0.9699 | 0.9539 | 0.9619 | 304 | 299 | 290 | 9 | 14 |
| au_medicare | 0.9859 | 0.9309 | 0.9576 | 376 | 355 | 350 | 5 | 26 |
| au_passport | 0.9850 | 0.9792 | 0.9821 | 336 | 334 | 329 | 5 | 7 |
| au_tfn | 0.9889 | 0.7295 | 0.8396 | 244 | 180 | 178 | 2 | 66 |
| date | 0.9605 | 0.9929 | 0.9765 | 1128 | 1166 | 1120 | 46 | 8 |
| date_of_birth | 0.9902 | 0.9902 | 0.9902 | 712 | 712 | 705 | 7 | 7 |
| email | 0.9676 | 0.9854 | 0.9764 | 1304 | 1328 | 1285 | 43 | 19 |
| first_name | 0.9816 | 0.9503 | 0.9657 | 2072 | 2006 | 1969 | 37 | 103 |
| last_name | 0.9893 | 0.9714 | 0.9803 | 1996 | 1960 | 1939 | 21 | 57 |
| phone_number | 0.9847 | 0.9840 | 0.9843 | 1500 | 1499 | 1476 | 23 | 24 |
| street_address | 0.9260 | 0.9282 | 0.9271 | 836 | 838 | 776 | 62 | 60 |
| student_id | 0.9052 | 0.9793 | 0.9408 | 868 | 939 | 850 | 89 | 18 |

### Base student

| Label | Precision | Recall | F1 | Gold | Predicted | Correct | FP | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| au_bank_account | 0.9932 | 0.9605 | 0.9766 | 304 | 294 | 292 | 2 | 12 |
| au_bank_bsb | 0.9830 | 0.9507 | 0.9666 | 304 | 294 | 289 | 5 | 15 |
| au_driver_licence | 0.9567 | 0.9441 | 0.9503 | 304 | 300 | 287 | 13 | 17 |
| au_medicare | 0.9840 | 0.9814 | 0.9827 | 376 | 375 | 369 | 6 | 7 |
| au_passport | 0.9851 | 0.9851 | 0.9851 | 336 | 336 | 331 | 5 | 5 |
| au_tfn | 0.9710 | 0.9590 | 0.9649 | 244 | 241 | 234 | 7 | 10 |
| city | 0.0000 | 0.0000 | 0.0000 | 0 | 2 | 0 | 2 | 0 |
| date | 0.7617 | 0.9406 | 0.8417 | 1128 | 1393 | 1061 | 332 | 67 |
| date_of_birth | 0.9764 | 0.9874 | 0.9818 | 712 | 720 | 703 | 17 | 9 |
| email | 0.8726 | 0.9877 | 0.9266 | 1304 | 1476 | 1288 | 188 | 16 |
| first_name | 0.8684 | 0.6786 | 0.7619 | 2072 | 1619 | 1406 | 213 | 666 |
| last_name | 0.9874 | 0.7866 | 0.8756 | 1996 | 1590 | 1570 | 20 | 426 |
| phone_number | 0.9833 | 0.9413 | 0.9619 | 1500 | 1436 | 1412 | 24 | 88 |
| postal_code | 0.0000 | 0.0000 | 0.0000 | 0 | 2 | 0 | 2 | 0 |
| state | 0.0000 | 0.0000 | 0.0000 | 0 | 2 | 0 | 2 | 0 |
| street_address | 0.9216 | 0.9139 | 0.9177 | 836 | 829 | 764 | 65 | 72 |
| student_id | 0.9686 | 0.9585 | 0.9635 | 868 | 859 | 832 | 27 | 36 |

### Teacher

| Label | Precision | Recall | F1 | Gold | Predicted | Correct | FP | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| au_bank_account | 0.9934 | 0.9934 | 0.9934 | 304 | 304 | 302 | 2 | 2 |
| au_bank_bsb | 0.9934 | 0.9934 | 0.9934 | 304 | 304 | 302 | 2 | 2 |
| au_driver_licence | 0.9737 | 0.9737 | 0.9737 | 304 | 304 | 296 | 8 | 8 |
| au_medicare | 0.9920 | 0.9920 | 0.9920 | 376 | 376 | 373 | 3 | 3 |
| au_passport | 0.9851 | 0.9851 | 0.9851 | 336 | 336 | 331 | 5 | 5 |
| au_tfn | 0.9795 | 0.9795 | 0.9795 | 244 | 244 | 239 | 5 | 5 |
| date | 0.7033 | 0.9876 | 0.8215 | 1128 | 1584 | 1114 | 470 | 14 |
| date_of_birth | 0.9902 | 0.9902 | 0.9902 | 712 | 712 | 705 | 7 | 7 |
| email | 0.8680 | 0.9931 | 0.9263 | 1304 | 1492 | 1295 | 197 | 9 |
| first_name | 0.9731 | 0.9411 | 0.9568 | 2072 | 2004 | 1950 | 54 | 122 |
| last_name | 0.9859 | 0.9479 | 0.9665 | 1996 | 1919 | 1892 | 27 | 104 |
| phone_number | 0.9847 | 0.9847 | 0.9847 | 1500 | 1500 | 1477 | 23 | 23 |
| street_address | 0.9301 | 0.9067 | 0.9182 | 836 | 815 | 758 | 57 | 78 |
| student_id | 0.9931 | 0.9919 | 0.9925 | 868 | 867 | 861 | 6 | 7 |

## Files

- `summary.json`: machine-readable combined report
- `parse_report.json`: file parser/OCR coverage and quality report
- `student_qwen35_finetuned/report.json`, `student_qwen35_finetuned/report.md`, `student_qwen35_finetuned/student_qwen35_finetuned_predictions.jsonl`
- `student_qwen35_base/report.json`, `student_qwen35_base/report.md`, `student_qwen35_base/student_qwen35_base_predictions.jsonl`
- `teacher_qwen36/report.json`, `teacher_qwen36/report.md`, `teacher_qwen36/teacher_qwen36_predictions.jsonl`
