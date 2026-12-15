# Assumptions, decisions and limitations

## Inputs used
* Supplied: `practice-data.csv` (24 records × 6 fields), `data-dictionary.csv`, `validation-template.csv`, `mock-input.json`.
* `mock-input_1.json` was also uploaded; it is byte-identical to `mock-input.json` (checked with `cmp`) so only one copy is kept.
* Synthetic (clearly labelled, in `input/synthetic/`): small CSVs written to trigger the failure paths required by the brief. No real, licensed-third-party or personal data is used.

## Assumptions
| ID | Assumption | Why / risk |
|---|---|---|
| A1 | Units: voltage = V, current = mA, temperature = °C. | The data dictionary only says "fictional practice value". These are the most natural units for the three sensor names. **If the course intends other units (e.g. A, K), only `spec/sensors.json` needs to change.** |
| A2 | Valid ranges: voltage 0–100 V, current 0–100 mA, temperature −40–125 °C. | Chosen to contain all practice data (observed 6–92) with margin, and −40…125 °C is the common industrial component range. They are design decisions, not facts from the data. |
| A3 | `threshold` uses the same unit and range as `value`. | The practice file has one threshold column and no unit for it. |
| A4 | `status` (open/pending/closed) is a workflow state, not an alarm. | Its values do not describe a measurement condition. The alarm-like meaning is provided separately by `threshold_exceeded`. |
| A5 | Timestamps are UTC with a `Z` suffix. | The practice data all end in `Z`. |
| A6 | `sample_id` is text with pattern `SAMPLE-NNNN` and unique per input. | Dictionary says "preserve as text"; all practice IDs follow this pattern. |

## Key decisions
1. **Reject, don't repair** – follows the learning guide ("do not silently replace missing values"). Out-of-range values are not clamped.
2. **Per-record rejection, fatal only for unusable files** – one bad row does not block the good ones, but empty/unreadable input produces no output at all.
3. **Strict equality for the derived flag** – `value > threshold` (not ≥); boundary tested in T08.
4. **Inclusive range limits** – tested at both ends in T08.
5. **One spec, three forms** – human (`interface_spec.md`), machine (`sensors.json` + JSON Schema) and embedded (`sensor_interface.h`), so the contract is the same everywhere.
6. **Standard-library Python only** – nothing to install, easier to reproduce.

## Limitations
* Units and ranges (A1–A3) are assumptions; they should be confirmed with the course/reviewer.
* The JSON Schema file was written to mirror the validator but was **not executed** against a schema library (none installed here). The Python validator is the tested reference.
* The C header was only syntax-checked; there is no C implementation or hardware test.
* The validator checks each record in isolation plus ID uniqueness. It does not check timestamp ordering, gaps, sampling rate or sensor-specific rate-of-change.
* Value precision/resolution (e.g. ADC bits) is not specified because the practice data are integers with no hardware context.
* Only the 10 cases in `validation/validation-results.csv` were run; they cover the required normal/empty/violation cases plus extras but are not exhaustive.
