#!/usr/bin/env python3
"""Runs every validation case, compares expected vs observed automatically, and writes
validation/validation-results.csv (validation-template.csv columns) + validation/evidence/*.log.
Run from the package root:  python3 src/run_validation.py
"""
import csv, json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAL = ROOT / "validation"
ORIG, SYN = "input/original", "input/synthetic"


def load_csv(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run(case_id, inp):
    outdir = VAL / "runs" / case_id
    if outdir.exists():
        shutil.rmtree(outdir)
    cmd = [sys.executable, "src/validate_interface.py", inp, "--outdir", f"validation/runs/{case_id}"]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    summary = json.loads((outdir / "run_summary.json").read_text())
    return p, summary, outdir


# ---- extra checks (return (ok, observed_text)) ----
def x_no_data_files(outdir, summary):
    present = sorted(f.name for f in outdir.iterdir() if f.name != "run_summary.json")
    return (not present), f"files besides run_summary.json: {present or 'none'}"


def x_not_clamped(outdir, summary):
    rows = load_csv(outdir / "validated_readings.csv")
    ids = [r["sample_id"] for r in rows]
    rej = (outdir / "rejects.csv").read_text()
    ok = ids == ["SAMPLE-9003", "SAMPLE-9004"] and "SAMPLE-9001" in rej and "SAMPLE-9002" in rej
    return ok, f"accepted ids={ids}; 300 degC and -5 V rows listed in rejects.csv, no clamped rows in output"


def x_not_imputed(outdir, summary):
    rows = load_csv(outdir / "validated_readings.csv")
    ids = [r["sample_id"] for r in rows]
    return ids == ["SAMPLE-9102", "SAMPLE-9104"], f"accepted ids={ids}; rows with blank value/threshold absent (no 0/NaN substituted)"


def x_boundaries(outdir, summary):
    rows = {r["sample_id"]: r for r in load_csv(outdir / "validated_readings.csv")}
    want = {"SAMPLE-9401": "false", "SAMPLE-9402": "true", "SAMPLE-9403": "false",
            "SAMPLE-9404": "true", "SAMPLE-9405": "true"}
    got = {k: rows[k]["threshold_exceeded"] for k in rows}
    return got == want and "SAMPLE-9406" not in rows, f"threshold_exceeded={got}; SAMPLE-9406 (100.5 mA) rejected"


def x_json_csv_parity(outdir, summary):
    a = (VAL / "runs" / "T01" / "validated_readings.csv").read_bytes()
    b = (outdir / "validated_readings.csv").read_bytes()
    return a == b, f"validated_readings.csv from mock-input.json is {'byte-identical' if a == b else 'DIFFERENT'} to the one from practice-data.csv"


def x_independent_count(outdir, summary):
    raw = load_csv(ROOT / ORIG / "practice-data.csv")          # independent re-computation from raw file
    expect = sum(int(r["value"]) > int(r["threshold"]) for r in raw)
    got = summary["threshold_exceeded_count"]
    rows = load_csv(outdir / "validated_readings.csv")
    unit_ok = {(r["sensor"], r["unit"]) for r in rows} == {("voltage", "V"), ("current", "mA"), ("temperature", "degC")}
    return got == expect and unit_ok, f"raw-file recount={expect}, validator count={got}; units attached correctly={unit_ok}"


CASES = [
    dict(id="T01", name="Normal input", inp=f"{ORIG}/practice-data.csv", code=0, acc=24, rej=0, codes={},
         exp="Exit 0; all 24 practice records accepted, 0 rejected, units V/mA/degC attached"),
    dict(id="T02", name="Missing or empty input", inp=f"{SYN}/t02_empty_header_only.csv", code=2, acc=0, rej=0,
         codes={}, fatal="E_EMPTY_INPUT", extra=x_no_data_files,
         exp="Exit 2 with E_EMPTY_INPUT; no output data file produced (nothing fabricated)"),
    dict(id="T03", name="Constraint violation (value outside documented range)", inp=f"{SYN}/t03_constraint_violation.csv",
         code=1, acc=2, rej=2, codes={"E_OUT_OF_RANGE": 2}, extra=x_not_clamped,
         exp="Exit 1; 300 degC and -5 V rejected with E_OUT_OF_RANGE; 2 valid rows accepted; no clamping"),
    dict(id="T04", name="Missing value in a record (blank cells)", inp=f"{SYN}/t04_missing_value.csv",
         code=1, acc=2, rej=2, codes={"E_MISSING_FIELD": 2}, extra=x_not_imputed,
         exp="Exit 1; blank value and blank threshold rejected with E_MISSING_FIELD; not imputed"),
    dict(id="T05", name="Bad labels / formats (sensor, status, timestamp, number)", inp=f"{SYN}/t05_bad_labels.csv",
         code=1, acc=1, rej=6,
         codes={"E_UNKNOWN_SENSOR": 2, "E_BAD_STATUS": 1, "E_BAD_TIMESTAMP": 2, "E_BAD_NUMBER": 1},
         exp="Exit 1; 6 of 7 rejected with the specific code each; only the clean row accepted"),
    dict(id="T06", name="Duplicate sample_id", inp=f"{SYN}/t06_duplicate_id.csv", code=1, acc=2, rej=1,
         codes={"E_DUPLICATE_ID": 1}, exp="Exit 1; 2nd SAMPLE-9301 rejected with E_DUPLICATE_ID; first occurrence kept"),
    dict(id="T07", name="Same data as JSON (mock-input.json) gives same result as CSV", inp=f"{ORIG}/mock-input.json",
         code=0, acc=24, rej=0, codes={}, extra=x_json_csv_parity,
         exp="Exit 0; 24 accepted; output byte-identical to T01 output"),
    dict(id="T08", name="Range limits and value==threshold boundary", inp=f"{SYN}/t08_boundaries.csv", code=1, acc=5, rej=1,
         codes={"E_OUT_OF_RANGE": 1}, extra=x_boundaries,
         exp="Limits are inclusive (-40, 125, 100 accepted); 100.5 mA rejected; value==threshold -> exceeded=false"),
    dict(id="T09", name="Derived flag and units cross-check against raw file", inp=f"{ORIG}/practice-data.csv", code=0,
         acc=24, rej=0, codes={}, extra=x_independent_count,
         exp="threshold_exceeded count equals independent recount of value>threshold from the raw CSV"),
    dict(id="T10", name="Zero-byte input file", inp=f"{SYN}/t02b_zero_byte.csv", code=2, acc=0, rej=0, codes={},
         fatal="E_EMPTY_INPUT", extra=x_no_data_files, exp="Exit 2 with E_EMPTY_INPUT; no output data file produced"),
]


def main():
    (VAL / "evidence").mkdir(parents=True, exist_ok=True)
    out_rows, all_ok = [], True
    for c in CASES:
        p, s, outdir = run(c["id"], c["inp"])
        checks = [p.returncode == c["code"], s.get("accepted") == c["acc"], s.get("rejected_records") == c["rej"],
                  s.get("error_codes") == c["codes"]]
        if "fatal" in c:
            checks.append(s.get("error_code") == c["fatal"])
        obs = [f"exit={p.returncode}", f"accepted={s.get('accepted')}", f"rejected={s.get('rejected_records')}"]
        if s.get("error_codes"):
            obs.append("codes=" + json.dumps(s["error_codes"], sort_keys=True))
        if s.get("error_code"):
            obs.append(f"fatal={s['error_code']}")
        if "extra" in c:
            ok, txt = c["extra"](outdir, s)
            checks.append(ok)
            obs.append(txt)
        passed = all(checks)
        all_ok &= passed
        log = VAL / "evidence" / f"{c['id']}.log"
        log.write_text(
            f"TEST {c['id']}: {c['name']}\nCOMMAND: python3 src/validate_interface.py {c['inp']} --outdir validation/runs/{c['id']}\n"
            f"EXPECTED: {c['exp']}\n--- validator stdout ---\n{p.stdout}--- exit code: {p.returncode} ---\n"
            f"OBSERVED: {'; '.join(obs)}\nRESULT: {'PASS' if passed else 'FAIL'}\n", encoding="utf-8")
        out_rows.append([c["id"], f"{c['name']} [{c['inp']}]", c["exp"], "; ".join(obs),
                         "PASS" if passed else "FAIL", f"validation/evidence/{c['id']}.log; validation/runs/{c['id']}/"])
        print(f"{c['id']} {'PASS' if passed else 'FAIL'}  {c['name']}")
    with (VAL / "validation-results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        w.writerows(out_rows)
    # official working output = result of the supplied practice file
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    for f in out.iterdir():
        f.unlink()
    for f in (VAL / "runs" / "T01").iterdir():
        shutil.copy(f, out / f.name)
    print("ALL PASS" if all_ok else "SOME FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
