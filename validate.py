"""Validate EX/OIL raw daily input against the provisional observed roster."""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
from station_registry import load_registry, new_registry, merge_new

FUELS = ("gas", "diesel", "lpg")
BASELINE = Path(__file__).with_name("roster_baseline.json")

def positive(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 < v < 10000

def validate(data, roster, day, prepare=False, emit=print, registry=None):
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
        new_rows, unmatched = merge_new([by_id[i] for i in added], data.get("supplements", []), registry, day) if registry else ([],[by_id[i] for i in added])
        candidates = [{k: r.get(k, "") for k in ("id","name","route","direction","brand")} for r in unmatched]
        coverage = {"source_count": len(rows), "baseline_count": len(ids),
                    "baseline_source": roster["source"], "baseline_status": "provisional_unapproved",
                    "pending_candidates": candidates, "missing_ids": missing}
        if registry:
            coverage["new_ex_count"] = sum(x.get("source")=="EX" for x in new_rows)
            coverage["new_opinet_count"] = sum(x.get("source")=="OPINET" for x in new_rows)
    else:
        coverage = data.get("coverage", {})
        candidate_ids = []
        if added:
            raise ValueError("Unreviewed IDs in published stations")
        if coverage:
            pending = coverage.get("pending_candidates", [])
            candidate_ids = [x["id"] for x in pending]
            if (set(candidate_ids) & expected or len(set(candidate_ids)) != len(candidate_ids)
                or coverage.get("source_count") != len(expected)+len(candidate_ids)+coverage.get("new_ex_count",0)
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
    if not prepare and registry and "new_stations" in data:
        allowed={m["id"] for m in new_registry(registry,day)}
        additions=data["new_stations"]
        new_ids=[r.get("id") for r in additions]
        ex_ids=[r.get("ex_id") for r in additions if r.get("source")=="EX"]
        if not set(new_ids)<=allowed or any(r.get("source") not in ("EX","OPINET") for r in additions) or len(set(new_ids))!=len(new_ids) or any(not i or i in expected or i in candidate_ids for i in ex_ids) or len(set(ex_ids))!=len(ex_ids):
            errors.append("Invalid new facility mapping")
        if coverage.get("new_ex_count",0)!=len(ex_ids) or coverage.get("new_opinet_count",0)!=sum(r.get("source")=="OPINET" for r in additions):
            errors.append("Invalid new facility coverage")
        for r in additions:
            m=next((m for m in new_registry(registry,day) if m["id"]==r.get("id")),None)
            if m and r.get("source")=="OPINET" and (not m.get("opinet_id") or r.get("opinet_id")!=m["opinet_id"]):
                errors.append("Invalid Opinet ID mapping")
    if errors:
        raise ValueError("; ".join(errors))
    if prepare:
        data = dict(data, stations=known, target=len(ids), coverage=coverage)
        data.pop("supplements",None)
        if registry:
            data["new_stations"]=new_rows
            data["target"]=len(ids)+len(new_registry(registry,day))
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
        result = validate(data, roster, args.day, args.prepare, registry=load_registry())
        if args.prepare:
            tmp = args.file.with_suffix(".tmp")
            tmp.write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
            tmp.replace(args.file)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, "Validation failed: " + str(exc) + "\n")

if __name__ == "__main__":
    main()
