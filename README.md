# Sensor Monitor (simulated) – Task 01: Define Interfaces

Deliverable: **virtual sensor interface specification** with units, plus a working validator, validation evidence and documentation. All inputs are fictional/synthetic.

## What is in this package
| Path | What it is |
|---|---|
| `docs/interface_spec.md` | **The interface spec** (fields, types, units, ranges, error codes, examples) |
| `docs/decisions_and_limitations.md` | Assumptions, decisions, limitations |
| `spec/sensors.json` | Units/ranges/statuses used by the validator |
| `spec/sensor_reading.schema.json` | JSON Schema of one reading |
| `spec/sensor_interface.h` | C header: the same contract for an embedded target |
| `src/validate_interface.py` | Validator / normaliser (Python 3, standard library only) |
| `src/run_validation.py` | Runs all test cases and writes the results + evidence |
| `input/original/` | Supplied files, **unmodified** |
| `input/synthetic/` | Labelled synthetic test inputs (see its README) |
| `output/` | Working output from `practice-data.csv`: `validated_readings.csv/.json`, `run_summary.json` |
| `validation/validation-results.csv` | Filled-in validation template (10 cases) |
| `validation/evidence/` | One log per test (command, validator output, expected vs observed) |
| `validation/runs/` | Raw output files of every test run |

## Original-to-output workflow
```
input/original/practice-data.csv   (24 records, untouched)
        |
        |  python3 src/validate_interface.py  (checks each field against spec/sensors.json)
        v
output/validated_readings.csv/.json   <- adds `unit` and `threshold_exceeded`
output/rejects.csv                    <- only created when a record is rejected (none for practice data)
output/run_summary.json               <- counts, error codes
```
Changes made to the data: only additions (`unit`, `threshold_exceeded`) and number normalisation. No values were altered, filled or removed.

## How to reproduce (Python 3.8+, no installs)
```bash
unzip sensor-monitor-interfaces.zip && cd sensor-monitor-interfaces
python3 src/run_validation.py                       # runs all 10 tests, prints PASS/FAIL, refreshes output/
python3 src/validate_interface.py input/original/practice-data.csv --outdir output   # single run
```
Optional header check: `gcc -std=c99 -Wall -Wextra -pedantic -fsyntax-only -I. test.c` with a file that includes `spec/sensor_interface.h`.

## Validation summary (all PASS)
| ID | Case | Expected → Observed |
|---|---|---|
| T01 | Normal input (practice-data.csv) | 24 accepted, 0 rejected → as expected |
| T02 | Empty input (header only) | fatal `E_EMPTY_INPUT`, no output → as expected |
| T03 | Constraint violation (300 °C, −5 V) | 2 × `E_OUT_OF_RANGE`, not clamped → as expected |
| T04 | Blank value/threshold | 2 × `E_MISSING_FIELD`, not imputed → as expected |
| T05 | Bad sensor/status/timestamp/number | 6 rejected with specific codes → as expected |
| T06 | Duplicate sample_id | `E_DUPLICATE_ID` → as expected |
| T07 | Same data as JSON | byte-identical output to T01 → as expected |
| T08 | Range limits and value == threshold | inclusive limits, equality → `false` → as expected |
| T09 | Independent recount of `value > threshold` | 13 = 13, units correct → as expected |
| T10 | Zero-byte file | fatal `E_EMPTY_INPUT` → as expected |

Details and evidence: `validation/validation-results.csv` and `validation/evidence/T0x.log`.

## Key assumptions (full list in `docs/decisions_and_limitations.md`)
Units are not given in the supplied data dictionary, so **V, mA and °C** and the ranges in the spec are documented assumptions; change them in `spec/sensors.json` if your course specifies otherwise.
