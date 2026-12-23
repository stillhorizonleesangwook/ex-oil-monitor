"""Validate EX/OIL raw daily input against the provisional observed roster."""
import argparse
import datetime as dt
import json
import math
from pathlib import Path

FUELS = ("gas", "diesel", "lpg")
BASELINE = Path(__file__).with_name("roster_baseline.json")

def positive(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 < v < 10000

def validate(data, roster, day, prepare=False, emit=print):
    ids = roster["ids"]
    expected = set(ids)
    if not ids or len(expected) != len(ids):
        raise ValueError("Invalid baseline roster")
    rows = data["stations"]
    by_id = {s["id"]: s for s in rows}
    if any(not isinstance(i,str) or not i.strip() for i in by_id) or len(by_id) != len(rows):
        raise ValueError("Missing or duplicate station IDs")
    actual = set(by_id)
    added = sorted(actual - expected)
    missing = sorted(expected - actual)
    if prepare:
        candidates = [{k: by_id[i].get(k, "") for k in ("id","name","route","direction","brand")} for i in added]
        coverage = {"source_count": len(rows), "baseline_count": len(ids),
                    "baseline_source": roster["source"], "baseline_status": "provisional_unapproved",
                    "pending_candidates": candidates, "missing_ids": missing}
    else:
        coverage = data.get("coverage", {})
        if added:
            raise ValueError("Unreviewed IDs in published stations")
        if coverage:
            pending = coverage.get("pending_candidates", [])
            candidate_ids = [x["id"] for x in pending]
            if (set(candidate_ids) & expected or len(set(candidate_ids)) != len(candidate_ids)
                or coverage.get("source_count") != len(expected)+len(candidate_ids)
                or coverage.get("baseline_count") != len(expected) or coverage.get("missing_ids")
                or coverage.get("baseline_source") != roster["source"]):
                raise ValueError("Invalid coverage metadata")
    emit("Roster validation: " + json.dumps(coverage or {"source_count":len(rows),"missing_ids":missing}, ensure_ascii=False))
    national = data["national"]
    dates = {k: str(national.get(k,{}).get("date","")).replace("-","") for k in FUELS}
    emit("National price dates: " + json.dumps(dates))
    errors = []
    if missing:
        errors.append("Missing baseline IDs: " + ", ".join(missing))
    if data.get("date") != day:
        errors.append("Wrong snapshot day")
    for k in FUELS:
        if not positive(national.get(k,{}).get("price")) or dates[k] != day.replace("-",""):
            errors.append("Invalid national price/date: " + k)
    known = [s for s in rows if s["id"] in expected]
    if not any(positive(s.get("gas")) or positive(s.get("diesel")) for s in known):
        errors.append("No valid known-station prices")
    if errors:
        raise ValueError("; ".join(errors))
    if prepare:
        data = dict(data, stations=known, target=len(ids), coverage=coverage)
    return data

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--day", required=True)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    dt.date.fromisoformat(args.day)
    try:
        data = json.loads(args.file.read_text(encoding="utf-8"))
        roster = json.loads(BASELINE.read_text(encoding="utf-8"))
        result = validate(data, roster, args.day, args.prepare)
        if args.prepare:
            tmp = args.file.with_suffix(".tmp")
            tmp.write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
            tmp.replace(args.file)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, "Validation failed: " + str(exc) + "\n")

if __name__ == "__main__":
    main()
