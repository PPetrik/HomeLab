#!/usr/bin/env python3
"""Collect host CPU/memory and lab-container resources only; no raw events."""
import argparse
import csv
import datetime
import json
import subprocess
import time

PHASES = {
    "baseline": [],
    "tetragon": ["tetragon"],
    "falco": ["falco"],
    "coroot": ["coroot-lab-coroot-1", "coroot-lab-node-agent-1",
               "coroot-lab-cluster-agent-1", "coroot-lab-prometheus-1",
               "coroot-lab-clickhouse-1"],
}
PHASES["combined"] = PHASES["tetragon"] + PHASES["falco"] + PHASES["coroot"]

def cpu():
    with open("/proc/stat") as f:
        values = [int(x) for x in f.readline().split()[1:]]
    # Guest time is included in user/nice, so do not count it twice.
    return sum(values[:8]), values[3] + values[4]

def mem_used_mib():
    with open("/proc/meminfo") as f:
        values = {line.split()[0].rstrip(":"): int(line.split()[1]) for line in f}
    return round((values["MemTotal"] - values["MemAvailable"]) / 1024, 2)

def container_stats(names):
    running = set(subprocess.check_output(["docker", "ps", "--format", "{{.Names}}"], text=True).splitlines())
    if running.intersection(PHASES["combined"]) != set(names):
        raise RuntimeError("Running lab containers do not match the selected phase")
    if not names:
        return []
    p = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{json .}}", *names],
                       check=True, capture_output=True, text=True, timeout=20)
    return [json.loads(line) for line in p.stdout.splitlines() if line.strip()]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=PHASES)
    ap.add_argument("--duration", type=int, default=900)
    ap.add_argument("--interval", type=int, default=30)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    if a.duration < a.interval or a.interval < 25:
        ap.error("duration must be >= interval, and interval >= 25s")
    names = PHASES[a.phase]
    with open(a.output, "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["utc", "phase", "host_cpu_busy_pct", "host_memory_used_mib",
                    "container", "container_cpu_pct", "container_memory_usage"])
        previous = cpu()
        start = time.monotonic()
        for i in range(1, a.duration // a.interval + 1):
            time.sleep(max(0, start + i * a.interval - time.monotonic()))
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            current = cpu()
            total = current[0] - previous[0]
            busy = round(100 * (1 - (current[1] - previous[1]) / total), 3) if total else ""
            previous = current
            mem = mem_used_mib()
            stats = container_stats(names)
            if {row["Name"] for row in stats} != set(names):
                raise RuntimeError("A requested lab container is missing")
            if not stats:
                w.writerow([now, a.phase, busy, mem, "", "", ""])
            for idx, row in enumerate(stats):
                # Host stats appear once per timestamp, not once per container.
                w.writerow([now, a.phase, busy if idx == 0 else "",
                            mem if idx == 0 else "", row["Name"], row["CPUPerc"],
                            row["MemUsage"].split(" / ")[0]])
            f.flush()

if __name__ == "__main__":
    main()
