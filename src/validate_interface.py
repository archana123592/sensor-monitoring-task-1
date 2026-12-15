#!/usr/bin/env python3
"""Virtual sensor interface validator (interface v1.0.0). Standard library only.

Usage:
    python3 src/validate_interface.py INPUT.(csv|json) --outdir OUTDIR [--spec spec/sensors.json]

Exit codes:  0 = all records valid | 1 = some records rejected | 2 = fatal (empty/unreadable input)

Policy: records are never repaired. Missing values are not imputed, out-of-range values
are not clamped, names are not case-folded. A bad record is rejected with a reason code.
"""
import argparse, csv, json, math, re, sys
from collections import Counter
from datetime import datetime
from pathlib import Path

FIELDS = ["sample_id", "timestamp", "sensor", "value", "threshold", "status"]
OUT_FIELDS = ["sample_id", "timestamp", "sensor", "value", "unit", "threshold", "status", "threshold_exceeded"]
SAMPLE_ID_RE = re.compile(r"^SAMPLE-\d{4}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
NUM_RE = re.compile(r"^[+-]?\d+(\.\d+)?$")


class Fatal(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def read_input(path):
    """Return list of (location, raw_record). Raises Fatal for empty/unreadable input."""
    p = Path(path)
    if not p.is_file():
        raise Fatal("E_INPUT_NOT_FOUND", f"input file not found: {p}")
    suffix = p.suffix.lower()
    records = []
    if suffix == ".csv":
        with p.open(newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header is None:
                raise Fatal("E_EMPTY_INPUT", "file is empty (no header row)")
            header = [h.strip() for h in header]
            if header != FIELDS:
                raise Fatal("E_HEADER_MISMATCH", f"header {header} != expected {FIELDS}")
            for lineno, raw in enumerate(reader, start=2):
                if not any(c.strip() for c in raw):
                    continue  # blank line
                rec = {k: (raw[i] if i < len(raw) else None) for i, k in enumerate(FIELDS)}
                if len(raw) > len(FIELDS):
                    rec["__extra__"] = raw[len(FIELDS):]
                records.append((f"line {lineno}", rec))
    elif suffix == ".json":
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise Fatal("E_BAD_STRUCTURE", f"invalid JSON: {e}")
        if not isinstance(data, list):
            raise Fatal("E_BAD_STRUCTURE", "JSON root must be an array of reading objects")
        records = [(f"record {i}", item) for i, item in enumerate(data, start=1)]
    else:
        raise Fatal("E_BAD_STRUCTURE", f"unsupported file type '{suffix}' (use .csv or .json)")
    if not records:
        raise Fatal("E_EMPTY_INPUT", "input contains no data records")
    return records


def parse_number(v):
    if isinstance(v, bool):
        raise ValueError
    if isinstance(v, (int, float)):
        x = float(v)
    elif isinstance(v, str) and NUM_RE.match(v.strip()):
        x = float(v.strip())
    else:
        raise ValueError
    if not math.isfinite(x):
        raise ValueError
    return int(x) if x.is_integer() else x


def validate_record(rec, spec, seen_ids):
    """Return (errors, normalized_record_or_None). errors = [(code, field, message)]."""
    if not isinstance(rec, dict):
        return [("E_MALFORMED_ROW", "*", "record is not an object/row")], None
    errs = []
    for k in rec:
        if k not in FIELDS:
            errs.append(("E_UNKNOWN_FIELD", str(k), f"field '{k}' is not part of the interface"))
    vals = {}
    for f in FIELDS:
        v = rec.get(f)
        if v is None or (isinstance(v, str) and v.strip() == ""):
            errs.append(("E_MISSING_FIELD", f, f"'{f}' is missing or empty (not imputed)"))
        else:
            vals[f] = v.strip() if isinstance(v, str) else v

    sid = vals.get("sample_id")
    if sid is not None:
        if not (isinstance(sid, str) and SAMPLE_ID_RE.match(sid)):
            errs.append(("E_BAD_SAMPLE_ID", "sample_id", f"'{sid}' does not match SAMPLE-NNNN"))
        else:
            if sid in seen_ids:
                errs.append(("E_DUPLICATE_ID", "sample_id", f"'{sid}' already appeared earlier in this input"))
            seen_ids.add(sid)

    ts = vals.get("timestamp")
    if ts is not None:
        ok = isinstance(ts, str) and TS_RE.match(ts)
        if ok:
            try:
                datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                ok = False
        if not ok:
            errs.append(("E_BAD_TIMESTAMP", "timestamp", f"'{ts}' is not a valid YYYY-MM-DDTHH:MM:SSZ UTC time"))

    sensor = vals.get("sensor")
    sdef = None
    if sensor is not None:
        sdef = spec["sensors"].get(sensor) if isinstance(sensor, str) else None
        if sdef is None:
            errs.append(("E_UNKNOWN_SENSOR", "sensor", f"'{sensor}' not in {sorted(spec['sensors'])} (case-sensitive)"))

    status = vals.get("status")
    if status is not None and status not in spec["statuses"]:
        errs.append(("E_BAD_STATUS", "status", f"'{status}' not in {spec['statuses']}"))

    nums = {}
    for f in ("value", "threshold"):
        if f in vals:
            try:
                nums[f] = parse_number(vals[f])
            except ValueError:
                errs.append(("E_BAD_NUMBER", f, f"'{vals[f]}' is not a finite number"))
            else:
                if sdef is not None and not (sdef["min"] <= nums[f] <= sdef["max"]):
                    errs.append(("E_OUT_OF_RANGE", f,
                                 f"{f} {nums[f]} outside [{sdef['min']}, {sdef['max']}] {sdef['unit']} for {sensor} (not clamped)"))
    if errs:
        return errs, None
    return [], {
        "sample_id": sid, "timestamp": ts, "sensor": sensor, "value": nums["value"],
        "unit": sdef["unit"], "threshold": nums["threshold"], "status": status,
        "threshold_exceeded": nums["value"] > nums["threshold"],
    }


def write_outputs(outdir, accepted, rejects, summary):
    outdir.mkdir(parents=True, exist_ok=True)
    for name in ("validated_readings.csv", "validated_readings.json", "rejects.csv", "run_summary.json"):
        (outdir / name).unlink(missing_ok=True)  # never leave stale results behind
    if accepted:
        with (outdir / "validated_readings.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(OUT_FIELDS)
            for r in accepted:
                w.writerow([str(r[k]).lower() if k == "threshold_exceeded" else r[k] for k in OUT_FIELDS])
        (outdir / "validated_readings.json").write_text(json.dumps(accepted, indent=2) + "\n", encoding="utf-8")
    if rejects:
        with (outdir / "rejects.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["location", "sample_id", "field", "code", "message", "raw_record"])
            w.writerows(rejects)
    (outdir / "run_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("--spec", default=str(Path(__file__).resolve().parent.parent / "spec" / "sensors.json"))
    ap.add_argument("--outdir", required=True)
    a = ap.parse_args(argv)
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    outdir = Path(a.outdir)
    summary = {"interface_version": spec["interface_version"], "input": a.input}

    try:
        records = read_input(a.input)
    except Fatal as e:
        summary.update(result="FATAL", error_code=e.code, message=e.message, records_read=0,
                       accepted=0, rejected_records=0, error_codes={})
        write_outputs(outdir, [], [], summary)
        print(f"RESULT: FATAL  {e.code}: {e.message}")
        print("No output data written (nothing is fabricated for empty/invalid input).")
        return 2

    accepted, rejects, seen, bad_locs = [], [], set(), set()
    for loc, rec in records:
        errs, norm = validate_record(rec, spec, seen)
        if norm:
            accepted.append(norm)
        else:
            bad_locs.add(loc)
            sid = rec.get("sample_id", "") if isinstance(rec, dict) else ""
            for code, field, msg in errs:
                rejects.append([loc, sid, field, code, msg, json.dumps(rec, sort_keys=True, default=str)])
    codes = Counter(r[3] for r in rejects)
    summary.update(
        result="OK" if not bad_locs else "PARTIAL",
        records_read=len(records), accepted=len(accepted), rejected_records=len(bad_locs),
        error_codes=dict(sorted(codes.items())),
        accepted_by_sensor=dict(sorted(Counter(r["sensor"] for r in accepted).items())),
        accepted_by_status=dict(sorted(Counter(r["status"] for r in accepted).items())),
        threshold_exceeded_count=sum(r["threshold_exceeded"] for r in accepted),
    )
    write_outputs(outdir, accepted, rejects, summary)

    print(f"RESULT: {summary['result']}  read={len(records)} accepted={len(accepted)} rejected={len(bad_locs)}")
    for code, n in sorted(codes.items()):
        print(f"  {code}: {n}")
    for r in rejects:
        print(f"  REJECT {r[0]} [{r[1] or '?'}] {r[3]} ({r[2]}): {r[4]}")
    return 0 if not bad_locs else 1


if __name__ == "__main__":
    sys.exit(main())
