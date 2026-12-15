# Synthetic test inputs

Every file here is **synthetic** and was written for this task only (sample IDs SAMPLE-9xxx, dates in
Feb 2026). They exist to exercise the validator's failure paths, as allowed by the task brief
("create clearly labeled synthetic examples and document them"). No real data is used.

| File | Purpose |
|---|---|
| t02_empty_header_only.csv | Header but zero data rows |
| t02b_zero_byte.csv | Completely empty file |
| t03_constraint_violation.csv | Out-of-range values (300 degC, -5 V) mixed with 2 good rows |
| t04_missing_value.csv | Empty `value` and empty `threshold` cells |
| t05_bad_labels.csv | Wrong-case sensor, unknown sensor, bad status, impossible date, wrong timestamp format, non-numeric value |
| t06_duplicate_id.csv | Repeated sample_id |
| t08_boundaries.csv | Exact range limits (accepted), just beyond limit (rejected), value == threshold |
