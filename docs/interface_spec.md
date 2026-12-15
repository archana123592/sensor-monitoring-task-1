# Virtual Sensor Interface Specification (v1.0.0)

**Project:** Sensor monitor (simulated) | **Task:** 01 – Define interfaces
**Scope:** the data contract between a *virtual sensor* (producer) and the *monitor* (consumer): fields, types, units, ranges, error handling and file formats. Inputs are fictional practice data only.

## 1. Interface overview

A virtual sensor emits **readings**. One reading = one record with six fields. The monitor accepts a batch of readings as CSV or JSON, validates each reading, and emits a validated record (with unit and a derived flag) or a rejection with a reason code.

```
virtual sensor  --(reading)-->  validator/monitor  --> validated_readings.(csv|json)
                                                   --> rejects.csv  (reason codes)
                                                   --> run_summary.json
```

Machine-readable forms of this spec: `spec/sensors.json` (units/ranges, used by the validator), `spec/sensor_reading.schema.json` (JSON Schema), `spec/sensor_interface.h` (C contract for an embedded target).

## 2. Input record (reading)

| Field | Type | Unit | Required | Constraint |
|---|---|---|---|---|
| `sample_id` | string | – | yes | Pattern `SAMPLE-NNNN` (4 digits). Unique within one input. Kept as text. |
| `timestamp` | string | UTC | yes | `YYYY-MM-DDTHH:MM:SSZ`, must be a real calendar date/time; `Z` mandatory. |
| `sensor` | string (enum) | – | yes | `voltage`, `current`, `temperature` (lower-case, exact). |
| `value` | number | per sensor (§3) | yes | Finite; within the sensor's inclusive range. |
| `threshold` | number | same as `value` | yes | Finite; within the same range as `value`. |
| `status` | string (enum) | – | yes | `open`, `pending`, `closed`. Workflow state of the sample – **not** an alarm state. |

No other fields are allowed (`E_UNKNOWN_FIELD`; for CSV the header must match exactly).

## 3. Sensors, units and ranges

| `sensor` | Unit | Symbol in output | Valid range (inclusive) |
|---|---|---|---|
| `voltage` | volt | `V` | 0 … 100 |
| `current` | milliampere | `mA` | 0 … 100 |
| `temperature` | degree Celsius | `degC` | −40 … 125 |

`value` and `threshold` are always in the unit of their sensor. The supplied data dictionary does **not** state units, so these are documented assumptions (see `decisions_and_limitations.md`, A1). All 24 practice values and thresholds fall inside these ranges.

## 4. Output record (validated reading)

Accepted readings keep all input fields (numbers normalised: `42` not `42.0`) and add two:

| Field | Type | Meaning |
|---|---|---|
| `unit` | string | `V`, `mA` or `degC` (from §3) |
| `threshold_exceeded` | boolean | `true` iff `value > threshold` (strictly greater; equality is `false`) |

Column order: `sample_id, timestamp, sensor, value, unit, threshold, status, threshold_exceeded`.

## 5. Missing / invalid data policy

1. **Never silently repaired.** No imputation of missing values, no clamping of out-of-range values, no case-folding of names, no re-formatting of timestamps.
2. A bad record is **rejected** and listed in `rejects.csv` (one row per problem, with location, field, code, message and the raw record). Good records in the same file are still processed.
3. **Empty input** (zero-byte file, header only, empty JSON array) or an unusable file (wrong header, invalid JSON) is a **fatal** condition: no data output is produced and stale outputs are deleted.

| Code | Meaning | Severity |
|---|---|---|
| `E_EMPTY_INPUT` | No header or no data records | fatal (exit 2) |
| `E_HEADER_MISMATCH` | CSV header differs from the six field names | fatal (exit 2) |
| `E_BAD_STRUCTURE` | Invalid JSON / root not an array / unsupported file type | fatal (exit 2) |
| `E_INPUT_NOT_FOUND` | File does not exist | fatal (exit 2) |
| `E_MISSING_FIELD` | Required field absent or blank | record rejected |
| `E_UNKNOWN_FIELD` | Field not in the interface | record rejected |
| `E_MALFORMED_ROW` | JSON item is not an object | record rejected |
| `E_BAD_SAMPLE_ID` | `sample_id` pattern mismatch | record rejected |
| `E_DUPLICATE_ID` | `sample_id` already seen in this input (2nd+ occurrence rejected) | record rejected |
| `E_BAD_TIMESTAMP` | Not `YYYY-MM-DDTHH:MM:SSZ` or not a real date | record rejected |
| `E_UNKNOWN_SENSOR` | Not one of the three sensor names | record rejected |
| `E_BAD_STATUS` | Not `open`/`pending`/`closed` | record rejected |
| `E_BAD_NUMBER` | `value`/`threshold` not a finite number | record rejected |
| `E_OUT_OF_RANGE` | `value`/`threshold` outside the sensor range | record rejected |

**Exit codes of the validator:** `0` all valid · `1` some records rejected · `2` fatal.

## 6. Serialisation

* **CSV:** UTF-8, comma separated, header row = the six field names in the order above, `\n` line ends, no quoting needed for the current fields.
* **JSON:** array of objects with the same six keys; `value`/`threshold` as JSON numbers.
* Both forms are equivalent: `mock-input.json` and `practice-data.csv` produce byte-identical validated CSV (test T07).

### Valid example
```json
{"sample_id":"SAMPLE-0003","timestamp":"2026-01-01T10:00:00Z","sensor":"temperature","value":71,"threshold":56,"status":"pending"}
```
becomes
```
SAMPLE-0003,2026-01-01T10:00:00Z,temperature,71,degC,56,pending,true
```

### Invalid examples
| Record | Result |
|---|---|
| `temperature` value `300` | `E_OUT_OF_RANGE` |
| `Voltage` (capital V) | `E_UNKNOWN_SENSOR` |
| `2026-02-30T10:00:00Z` | `E_BAD_TIMESTAMP` |
| blank `value` | `E_MISSING_FIELD` |

## 7. Embedded view

`spec/sensor_interface.h` expresses the same contract for C: enums for sensor kind/status/error, a descriptor table (name, unit, min, max), a fixed-size `sensor_reading_t` (no heap), and the functions `sensor_describe`, `sensor_validate` (never modifies the reading) and `sensor_read`. It is a contract only; no implementation is included (syntax-checked with `gcc -std=c99 -Wall -Wextra -pedantic`).

## 8. Observed in the supplied practice data (`practice-data.csv`)

* 24 records, 6 fields, unique IDs, hourly timestamps 2026-01-01T08:00Z → 2026-01-02T07:00Z in ascending order.
* Sensors: voltage 8, current 7, temperature 9. Status: pending 11, closed 7, open 6.
* Observed value ranges: voltage 19–87, current 9–72, temperature 6–92 – all inside §3 ranges.
* Thresholds range 40–60 across all sensors.
* `value > threshold` in 13 of 24 records (temperature 6, voltage 4, current 3).
* No blank cells; every record passes validation.
