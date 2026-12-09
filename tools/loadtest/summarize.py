# summarizes one load-job results folder: p50 and p95 per route, the 500 rate and peak memory per run,
# written to summary.csv and printed as a Markdown table

from __future__ import annotations

import csv
import sys
from pathlib import Path

WARMUP = 90.0
PROBES = {"health": "GET /system/health", "get": "GET /system/analysis/{id}"}
UNITS = {"B": 1, "kB": 1e3, "KiB": 2**10, "MB": 1e6, "MiB": 2**20, "GB": 1e9, "GiB": 2**30}
COLUMNS = ["run", "route", "requests", "p50_s", "p95_s", "pct_500", "peak_mem_mb"]


def pct(values: list[float], q: float) -> float | None:
    # interpolates linearly between the two nearest ranks, as the 2026-11-24 baseline did
    if not values:
        return None
    values = sorted(values)
    k = (len(values) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(values) - 1)
    return round(values[lo] + (values[hi] - values[lo]) * (k - lo), 3)


def is_500(outcome: str) -> bool:
    # names a 500 answer, with or without ANALYSIS_FAILED in its body
    return outcome in ("500_ANALYSIS_FAILED", "http_500")


def row(run: str, route: str, latencies: list[float], failed: int) -> dict:
    # builds one summary row from the latencies in seconds and the count of 500s among them
    n = len(latencies)
    return {
        "run": run, "route": route, "requests": n,
        "p50_s": pct(latencies, 0.5), "p95_s": pct(latencies, 0.95),
        "pct_500": round(100 * failed / n, 2) if n else None,
    }


def grid_rows(raw: Path) -> list[dict]:
    # reads each grid level's requests, leaving out those sent in the warmup
    rows = []
    for path in sorted(raw.glob("req-*.csv")):
        fixture, rate = path.stem.removeprefix("req-").rsplit("-", 1)
        with open(path, newline="") as f:
            window = [r for r in csv.DictReader(f) if float(r["sched_s"]) >= WARMUP]
        failed = sum(1 for r in window if is_500(r["outcome"]))
        run = f"grid {fixture} {rate}/s"
        mine = [row(run, "POST /system/analyze", [float(r["latency_s"]) for r in window], failed)]
        mine += probe_rows(raw / f"probe-{fixture}-{rate}.csv", run)
        peak = peak_mb(raw / f"stats-{fixture}-{rate}.txt")
        rows += [{**r, "peak_mem_mb": peak} for r in mine]
    return rows


def peak_mb(path: Path) -> float | None:
    # reads docker stats' MemUsage samples, such as "1.234GiB / 15.6GiB", and returns the highest in MB
    if not path.exists():
        return None
    peak = 0.0
    for line in path.read_text().splitlines():
        used = line.split("/")[0].strip()
        if not used:
            continue
        number = used.rstrip("BKMGikb")
        unit = used[len(number):]
        peak = max(peak, float(number) * UNITS[unit])
    return round(peak / 1e6, 1)


def probe_rows(path: Path, run: str) -> list[dict]:
    # reads one level's once-a-second probes of health and a saved run, leaving out the warmup
    if not path.exists():
        return []
    with open(path, newline="") as f:
        window = [r for r in csv.DictReader(f) if float(r["sched_s"]) >= WARMUP]
    rows = []
    for kind, route in PROBES.items():
        mine = [r for r in window if r["kind"] == kind]
        failed = sum(1 for r in mine if is_500(r["outcome"]))
        rows.append(row(run, route, [float(r["latency_s"]) for r in mine], failed))
    return rows


def locust_rows(folder: Path) -> list[dict]:
    # reads each scenario's locust stats, in milliseconds, and counts only 500s from its failures
    rows = []
    for path in sorted(folder.glob("*_stats.csv")):
        scenario = path.stem.removesuffix("_stats")
        failures: dict[str, int] = {}
        failures_csv = folder / f"{scenario}_failures.csv"
        if failures_csv.exists():
            with open(failures_csv, newline="") as f:
                for r in csv.DictReader(f):
                    if "500" in r["Error"]:
                        route = f"{r['Method']} {r['Name']}"
                        failures[route] = failures.get(route, 0) + int(r["Occurrences"])
        peak = peak_mb(folder / f"stats-{scenario}.txt")
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                if r["Name"] == "Aggregated":
                    continue
                route = f"{r['Type']} {r['Name']}"
                n = int(r["Request Count"])
                rows.append({
                    "run": f"locust {scenario}", "route": route, "requests": n,
                    "p50_s": float(r["50%"]) / 1000, "p95_s": float(r["95%"]) / 1000,
                    "pct_500": round(100 * failures.get(route, 0) / n, 2) if n else None,
                    "peak_mem_mb": peak,
                })
    return rows


def main(argv: list[str]) -> int:
    results = Path(argv[0])
    rows = grid_rows(results / "raw") + locust_rows(results / "locust")
    with open(results / "summary.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print("| " + " | ".join(COLUMNS) + " |")
    print("|" + "---|" * len(COLUMNS))
    for r in rows:
        print("| " + " | ".join("" if r.get(c) is None else str(r[c]) for c in COLUMNS) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
