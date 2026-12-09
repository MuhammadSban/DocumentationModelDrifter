# checks the summary the load job prints: p50 and p95 per route, the 500 rate and peak memory per run

import csv
import shutil
from pathlib import Path

import summarize

DATA = Path(__file__).parent / "data" / "results"


def run(tmp_path):
    # summarizes a copy of the sample results and returns summary.csv's rows keyed by (run, route)
    results = tmp_path / "results"
    shutil.copytree(DATA, results)
    assert summarize.main([str(results)]) == 0
    with open(results / "summary.csv", newline="") as f:
        return {(row["run"], row["route"]): row for row in csv.DictReader(f)}


def test_a_grid_level_reports_p50_p95_and_the_500_rate_after_the_warmup(tmp_path):
    # the request at 10 s is in the 90 s warmup and left out; 1 of the 5 others is a 500
    row = run(tmp_path)[("grid plain 1/s", "POST /system/analyze")]
    assert (row["requests"], row["p50_s"], row["p95_s"], row["pct_500"]) == ("5", "3.0", "4.8", "20.0")


def test_a_grid_level_reports_its_health_and_saved_run_probes_as_routes(tmp_path):
    rows = run(tmp_path)
    health = rows[("grid plain 1/s", "GET /system/health")]
    saved = rows[("grid plain 1/s", "GET /system/analysis/{id}")]
    assert (health["requests"], health["p50_s"], health["pct_500"]) == ("2", "0.02", "0.0")
    assert (saved["requests"], saved["p95_s"]) == ("2", "0.039")


def test_a_run_reports_the_peak_of_its_docker_stats_samples_in_mb(tmp_path):
    # 1.234 GiB is 1.234 * 1024**3 bytes, 1325.0 MB; the MiB samples are lower
    rows = run(tmp_path)
    assert {r["peak_mem_mb"] for (name, _), r in rows.items() if name == "grid plain 1/s"} == {"1325.0"}


def test_a_locust_scenario_reports_each_route_in_seconds_and_only_500s_as_its_500_rate(tmp_path):
    # 8 of the 10 failures are 500s, out of 200 requests; the Aggregated line is not a route
    rows = run(tmp_path)
    analyze = rows[("locust S1", "POST /system/analyze")]
    assert (analyze["requests"], analyze["p50_s"], analyze["p95_s"], analyze["pct_500"]) == ("200", "17.0", "22.0", "4.0")
    assert analyze["peak_mem_mb"] == "471.9"
    assert rows[("locust S1", "GET /system/health")]["pct_500"] == "0.0"
    assert not any(route.endswith("Aggregated") for _, route in rows)


def test_the_summary_is_printed_as_a_markdown_table(tmp_path, capsys):
    run(tmp_path)
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "| run | route | requests | p50_s | p95_s | pct_500 | peak_mem_mb |"
    assert lines[1] == "|---|---|---|---|---|---|---|"
    assert "| grid plain 1/s | POST /system/analyze | 5 | 3.0 | 4.8 | 20.0 | 1325.0 |" in lines


def test_any_500_counts_toward_the_500_rate_and_a_timeout_does_not(tmp_path):
    row = run(tmp_path)[("grid plain 3/s", "POST /system/analyze")]
    assert (row["requests"], row["pct_500"]) == ("2", "50.0")
