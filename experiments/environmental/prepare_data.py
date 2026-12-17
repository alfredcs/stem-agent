#!/usr/bin/env python3
"""Create a deterministic EPA PM2.5 subset and independently computed task labels."""
import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_EVEN
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
URL = "https://aqs.epa.gov/aqsweb/airdata/daily_88101_2024.zip"
EXPECTED_ARCHIVE_SHA256 = "409c2d884935bd0a4099d640b7c526ecb0af1d3aac049697e34c2f9f69dbe91d"


def write(name, value):
    (HERE / "data" / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.archive:
        raw = args.archive.read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=60) as response:
            raw = response.read()
    archive_hash = hashlib.sha256(raw).hexdigest()
    if archive_hash != EXPECTED_ARCHIVE_SHA256:
        raise SystemExit("EPA archive changed: use the recorded snapshot; do not silently regenerate different labels.")
    grouped = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows = csv.DictReader(io.TextIOWrapper(archive.open(archive.namelist()[0])))
        for r in rows:
            if (r["State Code"] != "06" or r["Sample Duration"] != "1 HOUR"
                    or r["Pollutant Standard"] != "" or r["Event Type"] != "None"
                    or r["Units of Measure"] != "Micrograms/cubic meter (LC)"):
                continue
            station = "-".join(r[k] for k in ("State Code", "County Code", "Site Num", "POC"))
            grouped.setdefault(station, []).append({
                "station": station, "date": r["Date Local"], "value": float(r["Arithmetic Mean"]),
                "value_decimal": r["Arithmetic Mean"], "unit": "ug/m3",
                "coverage": float(r["Observation Percent"]), "latitude": float(r["Latitude"]),
                "longitude": float(r["Longitude"]),
                "row_id": f"{station}:{r['Date Local']}",
            })
    # Select 24 monitors with >=300 distinct observations. Select one POC per site.
    stations, seen = [], set()
    for station, rows in sorted(grouped.items()):
        site = station.rsplit("-", 1)[0]
        if site in seen or len({r["date"] for r in rows}) < 300:
            continue
        if any(sum(r["date"].startswith(f"2024-{month:02}") and r["coverage"] >= 75
                   and r["value"] >= 0 for r in rows) < 15 for month in (1, 4, 7, 10)):
            continue
        seen.add(site)
        stations.append(station)
        if len(stations) == 24:
            break
    if len(stations) != 24:
        raise SystemExit(f"Expected 24 eligible stations, found {len(stations)}")
    observations = []
    for station in stations:
        unique = {r["date"]: r for r in grouped[station]}
        observations.extend(unique[day] for day in sorted(unique))
    tasks, labels = [], {}
    for i, station in enumerate(stations):
        split = "induction" if i < 6 else "validation" if i < 12 else "evaluation"
        months = (1,) if split != "evaluation" else (1, 4, 7, 10)
        for month in months:
            for kind in ("mean", "peak", "exceedance"):
                task_id = f"{split}:{station}:{month:02}:{kind}"
                task = {"id": task_id, "kind": kind, "split": split, "inputs": {
                    "station": station, "month": f"2024-{month:02}", "threshold": 10,
                }}
                selected = [r for r in observations if r["station"] == station
                            and r["date"].startswith(task["inputs"]["month"])
                            and r["coverage"] >= 75 and r["value"] >= 0]
                values = [Decimal(r["value_decimal"]) for r in selected]
                def answer(delta):
                    numbers = [v + Decimal(delta) for v in values]
                    number = (sum(numbers) / len(numbers) if kind == "mean" else max(numbers)
                              if kind == "peak" else sum(v > Decimal(10) for v in numbers))
                    return {
                        "kind": kind, "station": station, "month": task["inputs"]["month"],
                        "value": float(Decimal(number).quantize(Decimal("0.000001"), rounding=ROUND_HALF_EVEN)),
                        "unit": "days" if kind == "exceedance" else "ug/m3",
                        "count": len(selected), "row_ids": sorted(r["row_id"] for r in selected),
                    }
                tasks.append(task)
                labels[task_id] = {"original": answer(0), "revised": answer(2)}
    (HERE / "data").mkdir(parents=True, exist_ok=True)
    write("observations.json", observations)
    write("tasks.json", tasks)
    # The agent never imports this file. It is read only by the replay and held-out evaluators.
    write("oracle.json", labels)
    write("provenance.json", {
        "source_url": URL, "source_archive_sha256": archive_hash,
        "retrieved_at_utc": "2026-09-10T00:00:00Z",
        "retrieval_date_precision": "day",
        "parameter": "88101: PM2.5 local conditions", "year": 2024, "state": "California",
        "station_selection": "First 24 lexicographic sites meeting the documented coverage criteria, one POC per site.",
        "rows": len(observations), "stations": stations,
        "splits": {s: sum(t["split"] == s for t in tasks) for s in ("induction", "validation", "evaluation")},
        "quality_rule": "Daily observation coverage >=75%, nonnegative mean, Event Type=None, blank pollutant standard; daily summaries of 1 HOUR samples.",
        "threshold": "10 ug/m3 is a user-specified comparison parameter, not a regulatory or clinical classification.",
        "controlled_revision": "The revised oracle adds 2 ug/m3 to qualifying observations; this is injected, not an EPA revision.",
        "attribution": "US Environmental Protection Agency, Air Quality System (AQS), AirData.",
        "data_policy_url": "https://www.epa.gov/web-policies-and-procedures/epa-disclaimers",
        "redistribution_note": "Federal public data reproduced with attribution; no EPA endorsement. Excludes images/logos and third-party content.",
        "files": {name: hashlib.sha256((HERE / "data" / name).read_bytes()).hexdigest()
                  for name in ("observations.json", "tasks.json", "oracle.json")},
    })
    print(json.dumps({"rows": len(observations), "tasks": len(tasks), "stations": len(stations)}))


if __name__ == "__main__":
    main()
