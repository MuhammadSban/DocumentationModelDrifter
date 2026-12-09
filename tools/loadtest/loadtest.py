# open-loop load test of POST /system/analyze at one fixed arrival rate, against the container's address on
# the internal Docker network only: 90 s client timeout, /health and /analysis/{id} probed once per second.
# Adapted from the script behind the 2026-11-24 laptop baseline; the load job starts a fresh container per level.

from __future__ import annotations

import argparse
import asyncio
import csv
import errno
import json
import sys
import time
from pathlib import Path

from target import TargetRefused, check

TIMEOUT = 90.0

# Linux socket errors that mean the CLIENT ran out of local resources, not that the server refused
CLIENT_SIDE = {errno.EADDRNOTAVAIL, errno.EMFILE, errno.ENFILE, errno.ENOBUFS}


async def http(host: str, port: int, method: str, path: str, body: bytes | None,
               timeout: float) -> tuple[str, float, float]:
    # one request on its own connection; returns (outcome, seconds, time it ended)
    t0 = time.perf_counter()
    writer = None
    try:
        async with asyncio.timeout(timeout):
            reader, writer = await asyncio.open_connection(host, port)
            head = f"{method} {path} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n"
            if body is not None:
                head += f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n"
            writer.write(head.encode() + b"\r\n" + (body or b""))
            line = await reader.readline()
            rest = await reader.read()
        if not line:
            outcome = "reset"
        else:
            status = int(line.split()[1])
            if status == 200:
                outcome = "200"
            elif status == 500 and b"ANALYSIS_FAILED" in rest:
                outcome = "500_ANALYSIS_FAILED"
            else:
                outcome = f"http_{status}"
    except TimeoutError:
        outcome = "timeout"
        if writer is not None:
            writer.transport.abort()  # RST, so the client port does not sit in TIME_WAIT
            writer = None
    except ConnectionRefusedError:
        outcome = "refused"
    except (ConnectionResetError, ConnectionAbortedError, asyncio.IncompleteReadError):
        outcome = "reset"
    except OSError as exc:
        outcome = "client_socket" if exc.errno in CLIENT_SIDE else f"oserror_{exc.errno}"
    finally:
        if writer is not None:
            writer.close()
    t1 = time.perf_counter()
    return outcome, t1 - t0, t1


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    k = (len(values) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


async def level(a: argparse.Namespace, rawdir: Path) -> dict:
    # sends POST /system/analyze at a.rate per second for a.duration seconds, and summarizes the window after a.warmup
    host, port, rate, duration, warmup = a.host, a.port, a.rate, a.duration, a.warmup
    body = json.dumps({"repository": a.repository, "commit_id": a.commit}).encode()
    results: list[tuple] = []
    probes: dict[str, list[tuple]] = {"health": [], "get": []}
    state = {"open": 0, "lags": []}
    tasks: set[asyncio.Task] = set()

    start = time.perf_counter() + 0.5

    async def one(sched: float):
        sent = time.perf_counter()
        state["open"] += 1
        outcome, _, end = await http(host, port, "POST", "/system/analyze", body, TIMEOUT)
        state["open"] -= 1
        results.append((sched - start, sent - sched, outcome, end - sched, end - start))

    async def probe(kind: str, path: str, sched: float):
        outcome, _, end = await http(host, port, "GET", path, None, TIMEOUT)
        probes[kind].append((sched - start, outcome, end - sched))

    def spawn(coro):
        t = asyncio.create_task(coro)
        tasks.add(t)
        t.add_done_callback(tasks.discard)

    async def generator():
        n = int(rate * duration)
        i = 0
        while i < n:
            now = time.perf_counter()
            while i < n and start + i / rate <= now:
                spawn(one(start + i / rate))
                i += 1
            nxt = start + i / rate
            await asyncio.sleep(max(0.0, min(nxt - time.perf_counter(), 0.05)))

    async def prober():
        for k in range(int(duration)):
            sched = start + k
            await asyncio.sleep(max(0.0, sched - time.perf_counter()))
            spawn(probe("health", "/system/health", sched))
            spawn(probe("get", f"/system/analysis/{a.saved_run}", sched))

    stop = asyncio.Event()

    async def looplag():
        # how late the generator's event loop wakes, each second's worst; a busy loop sends and times out late
        worst, mark = 0.0, time.perf_counter()
        while not stop.is_set():
            t = time.perf_counter()
            await asyncio.sleep(0.1)
            worst = max(worst, time.perf_counter() - t - 0.1)
            if time.perf_counter() - mark >= 1.0:
                if time.perf_counter() - start >= warmup:
                    state["lags"].append(worst)
                worst, mark = 0.0, time.perf_counter()

    mon = asyncio.create_task(looplag())
    await asyncio.gather(generator(), prober())
    send_end = time.perf_counter() - start
    while tasks:
        await asyncio.sleep(0.5)
    stop.set()
    await mon

    # raw rows, so every number below can be recomputed; summarize.py reads them
    tag = f"{a.fixture}-{rate:g}"
    with open(rawdir / f"req-{tag}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sched_s", "send_lag_s", "outcome", "latency_s", "end_s"])
        w.writerows(results)
    with open(rawdir / f"probe-{tag}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["kind", "sched_s", "outcome", "latency_s"])
        for k, rows in probes.items():
            w.writerows((k, *r) for r in rows)

    win = [r for r in results if r[0] >= warmup]
    span = duration - warmup
    outs = [r[2] for r in win]
    n = len(win) or 1
    ok_lat = [r[3] for r in win if r[2] == "200"]
    all_lat = [r[3] for r in win]
    done_in_window = [r for r in results if warmup <= r[4] < duration and r[2] == "200"]
    any_in_window = [r for r in results if warmup <= r[4] < duration and r[2] in ("200", "500_ANALYSIS_FAILED")]
    hp = [p for p in probes["health"] if p[0] >= warmup]
    gp = [p for p in probes["get"] if p[0] >= warmup]

    def share(*names):
        return round(100 * sum(1 for o in outs if o in names) / n, 2)

    other = [o for o in outs if o not in ("200", "500_ANALYSIS_FAILED", "timeout", "refused", "reset", "client_socket")]
    sends = [r for r in results if warmup <= r[0] < duration]
    lags = [r[1] for r in sends]
    row = {
        "fixture": a.fixture,
        "offered_per_s": rate,
        "achieved_send_per_s": round(len(sends) / span, 2),
        "send_lag_p99_s": round(pct(lags, 0.99) or 0, 3),
        "requests_in_window": len(win),
        "throughput_200_per_s": round(len(done_in_window) / span, 3),
        "answered_200_or_500_per_s": round(len(any_in_window) / span, 3),
        "pct_200": share("200"),
        "pct_500_analysis_failed": share("500_ANALYSIS_FAILED"),
        "pct_client_timeout": share("timeout"),
        "pct_refused_or_reset": share("refused", "reset"),
        "pct_client_socket_exhausted": share("client_socket"),
        "pct_other": round(100 * len(other) / n, 2),
        "other_kinds": ";".join(sorted(set(other))),
        "ok_p50_s": pct(ok_lat, 0.5), "ok_p95_s": pct(ok_lat, 0.95), "ok_p99_s": pct(ok_lat, 0.99),
        "all_p50_s": pct(all_lat, 0.5), "all_p95_s": pct(all_lat, 0.95),
        "health_p50_s": pct([p[2] for p in hp], 0.5), "health_p95_s": pct([p[2] for p in hp], 0.95),
        "health_pct_ok": round(100 * sum(1 for p in hp if p[1] == "200") / (len(hp) or 1), 1),
        "get_p50_s": pct([p[2] for p in gp], 0.5), "get_p95_s": pct([p[2] for p in gp], 0.95),
        "get_pct_ok": round(100 * sum(1 for p in gp if p[1] == "200") / (len(gp) or 1), 1),
        "sent_total": len(results),
        "send_end_s": round(send_end, 1),
        "loop_lag_p99_s": round(pct(state["lags"], 0.99) or 0, 3),
        "loop_lag_max_s": round(max(state["lags"], default=0), 3),
    }
    for k, v in row.items():
        if isinstance(v, float):
            row[k] = round(v, 3)
    return row


def finish(row: dict) -> int:
    # exits 3 where the generator itself fails (it cannot send at the rate, runs out of sockets or its loop
    # lags), so the job ends this fixture's ramp there; else 0
    rate = row["offered_per_s"]
    if (row["achieved_send_per_s"] < 0.95 * rate or row["pct_client_socket_exhausted"] > 1
            or row["loop_lag_p99_s"] > 1.0):
        print(f"GENERATOR LIMIT at {rate:g}/s", flush=True)
        return 3
    print(f"LEVEL {row['fixture']} {rate:g}/s done", flush=True)
    return 0


def parse(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True, help="the container's address on the internal network")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--allowed-net", required=True, help="the internal network's CIDR, from docker network inspect")
    ap.add_argument("--repository", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--fixture", required=True, help="a short label for file names, e.g. plain or models")
    ap.add_argument("--rate", type=float, required=True)
    ap.add_argument("--saved-run", required=True, help="an analysis id the GET probe asks for")
    ap.add_argument("--duration", type=float, default=180)
    ap.add_argument("--warmup", type=float, default=90)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def main(argv: list[str]) -> int:
    a = parse(argv)
    try:
        a.host = check(a.host, a.allowed_net)
    except (TargetRefused, ValueError) as exc:
        print(f"target refused: {exc}", file=sys.stderr)
        return 2
    out = Path(a.out)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    t = time.time()
    row = asyncio.run(level(a, out / "raw"))
    row["started_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    summary = out / "levels.csv"
    new = not summary.exists()
    with open(summary, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)
    print(json.dumps(row), flush=True)
    return finish(row)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
