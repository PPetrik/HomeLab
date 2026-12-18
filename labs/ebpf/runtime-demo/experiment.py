"""Local Docker only. Only the explicit 'run' command can switch to enforcement."""
import argparse
import contextlib
import csv
import datetime as dt
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
POLICY = HERE.parent / "demo/deny-test-open.yaml"
PIN = "ca48c058425b1a8dfcb5bb83b88be357137f84205cef602f2ea8ca489805d2e9"
NAME = "homelab-test-file-open"
STAGED = "/tmp/homelab-" + PIN[:12] + ".yaml"
STATE = HERE / ".run"
OWNER = STATE / "owner.json"
STOP = STATE / "stop"
DOCKER = ["docker", "--host", "unix:///var/run/docker.sock"]
COMPOSE = ["compose", "-p", "ebpf-article-demo", "-f", "compose.yaml", "-f", "compose.article.yaml"]
INTERVAL = 2
CYCLES = 90
interrupted = False


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def docker(*args, timeout=15, stream=False):
    result = subprocess.run([*DOCKER, *args], cwd=HERE, text=True, check=True,
                            stdout=None if stream else subprocess.PIPE,
                            timeout=timeout, start_new_session=True)
    return (result.stdout or "").strip()


def tetra(*args):
    return docker("exec", "tetragon", "tetra", "tracingpolicy", *args)


def inventory():
    data = json.loads(tetra("list", "-o", "json"))
    require(isinstance(data, dict) and (not data or isinstance(data.get("policies"), list)),
            "Unknown Tetragon list format")
    return data.get("policies", [])


def identity(policy):
    require(policy.get("name") == NAME and not policy.get("namespace")
            and policy.get("domain") == "grpc" and int(policy.get("id", 0)) > 0,
            "Unexpected policy identity; inspect tetra tracingpolicy list")
    instance = docker("inspect", "-f", "{{.Id}} {{.State.StartedAt}}", "tetragon")
    require(bool(instance), "Cannot identify the running Tetragon agent")
    return {"instance": instance, "policy": NAME, "id": str(policy["id"])}


def owned(mode=None):
    matches = [p for p in inventory() if p.get("name") == NAME]
    if not matches and mode is None:
        return None
    require(len(matches) == 1 and identity(matches[0]) == json.loads(OWNER.read_text()),
            "Policy identity changed. Refusing to modify it")
    policy = matches[0]
    if mode:
        require(policy.get("state") == "TP_STATE_ENABLED"
                and policy.get("mode") == "TP_MODE_" + mode.upper(),
                "Policy is not enabled in " + mode)
    return policy


def policy_counts(mode):
    counters = owned(mode).get("stats", {}).get("action_counters")
    require(isinstance(counters, dict), "Missing Tetragon counters")
    return {key: int(counters.get(key, 0)) for key in ("monitor_override", "override")}


def pristine():
    require(not OWNER.exists(), "Unfinished run. Inspect status and use rollback first")
    require(not inventory(), "Expected an empty policy list. No existing policy will be changed")
    require(not os.path.lexists("/tmp/homelab-ebpf-policy-demo"),
            "A host file demo already exists. Inspect it before proceeding")
    require(not POLICY.is_symlink() and hashlib.sha256(POLICY.read_bytes()).hexdigest() == PIN,
            "The reviewed synthetic policy does not match this runner")


def install():
    pristine()
    docker("cp", str(POLICY), "tetragon:" + STAGED)
    try:
        tetra("add", "--mode", "monitor", STAGED)
    except Exception:
        print("Add not confirmed. Inspect ./run-experiment.sh status before retrying.", file=sys.stderr)
        raise
    # A successful add is the only point that grants this run ownership.
    try:
        matches = [p for p in inventory() if p.get("name") == NAME]
        require(len(matches) == 1, "Cannot identify newly added monitor policy")
        marker = OWNER.with_suffix(".tmp")
        marker.write_text(json.dumps(identity(matches[0])))
        marker.replace(OWNER)
    except Exception:
        print("Monitor add succeeded but ownership could not be recorded. Inspect tetra tracingpolicy list.",
              file=sys.stderr)
        raise
    owned("monitor")


def rollback():
    if not OWNER.exists():
        require(not any(p.get("name") == NAME for p in inventory()),
                "No ownership record. Refusing to remove an unverified policy")
        print("Demo policy absent.")
        return
    if owned() is not None:
        tetra("delete", NAME)
        require(owned() is None, "Removal not confirmed. Run rollback again")
    OWNER.unlink()
    print("Demo policy removed; absence verified.", flush=True)


def cancel(*_):
    global interrupted
    interrupted = True


def check_stop():
    require(not interrupted and not STOP.exists(), "Stop requested")


def wait_until(deadline):
    while True:
        check_stop()
        left = deadline - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(left, 0.25))


def service_id(service):
    cid = docker(*COMPOSE, "ps", "-q", service)
    require(len(cid.splitlines()) == 1, service + " is not running")
    return cid


def address(container):
    ip = docker("inspect", "-f", '{{(index .NetworkSettings.Networks "ebpf-logs").IPAddress}}', container)
    require(bool(ip), "Missing ebpf-logs address")
    return ip


def query(ip, port, api, expr):
    conn = http.client.HTTPConnection(ip, port, timeout=4)
    try:
        conn.request("GET", api + "?" + urlencode({"query": expr}))
        response = conn.getresponse()
        require(response.status == 200, f"Metric query HTTP {response.status}")
        data = json.loads(response.read(65536))
        require(data["status"] == "success", "Metric query failed")
        vector = data["data"]["result"]
        return float(vector[0]["value"][1]) if len(vector) == 1 else 0
    finally:
        conn.close()


def check_scrape():
    ip = address(service_id("article-prometheus"))
    for attempt in range(9):
        check_stop()
        try:
            if query(ip, 9090, "/api/v1/query", 'up{job="runtime-demo"}') == 1:
                return
        except (OSError, RuntimeError, http.client.HTTPException):
            pass
        if attempt < 8:
            wait_until(time.monotonic() + 2)
    raise RuntimeError("No successful runtime-demo scrape in the temporary Prometheus")


def events(source, *filters):
    pipeline = "".join(" |= " + json.dumps(text) for text in filters)
    expr = 'sum(count_over_time({source="' + source + '"}' + pipeline + ' [2m]))'
    return int(query(address("ebpf-loki"), 3100, "/loki/api/v1/query", expr))


@contextlib.contextmanager
def client(role):
    args = [*DOCKER, "exec", "-i", service_id(role + "-client"),
            "python", "-u", "/app/traffic.py", role]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          start_new_session=True) as proc:
        try:
            yield proc
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


def tick(clients):
    for proc in clients:
        proc.stdin.write(b"tick\n")
        proc.stdin.flush()
    result = {}
    for proc in clients:
        require(select.select([proc.stdout], [], [], 10)[0], "Client timed out")
        line = proc.stdout.readline()
        require(line, "Client stopped unexpectedly")
        result.update(json.loads(line))
    return result


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


def phase(name, clients, report, count=CYCLES):
    expected = {"control": 200, "protected": 403 if name == "enforce" else 200, "verify": 200}
    print(f"{utc()}  {name}  expected {expected}", flush=True)
    start = time.monotonic()
    for i in range(count):
        wait_until(start + i * INTERVAL)
        row = tick(clients)
        report.writerow([utc(), name, i+1, row.get("control"), row.get("protected"), row.get("verify")])
        require(row == expected, f"{name} cycle {i+1} failed: {row}")
        if (i+1) % 15 == 0:
            print(f"  {i+1}/{count} cycles OK", flush=True)
    wait_until(start + count * INTERVAL)


def run(clients, report, summary):
    # No policy change unless all three baseline requests and scraping succeed.
    phase("baseline", clients, report, 1)
    check_stop()
    try:
        install()
        phase("monitor", clients, report)
        before = policy_counts("monitor")
        summary["monitor"] = before
        require(before == {"monitor_override": CYCLES, "override": 0},
                f"Unexpected monitor counters {before}. No enforcement")
        check_scrape()
        summary["monitor_logs_2m"] = {
            "tetragon": events("tetragon", "policy=" + NAME),
            "falco_success": events("falco", "rule=HomeLab protected file open attempt", "result=SUCCESS"),
        }
        require(min(summary["monitor_logs_2m"].values()) > 0,
                "Monitor evidence missing in Loki. No enforcement")
        owned("monitor")
        check_stop()
        tetra("set-mode", NAME, "enforce")
        initial = policy_counts("enforce")
        phase("enforce", clients, report)
        after = policy_counts("enforce")
        summary["enforce"] = after
        require(after["override"] - initial["override"] == CYCLES,
                f"Unexpected enforcement counters {after}")
    finally:
        if OWNER.exists():
            rollback()
    # Query denial evidence only after removing the policy. Always exercise recovery.
    log_error = None
    try:
        summary["falco_denied_2m"] = events("falco", "rule=HomeLab protected file open attempt",
                                               "result=EACCES")
    except (OSError, ValueError, KeyError, RuntimeError, http.client.HTTPException) as exc:
        log_error = exc
    phase("rollback", clients, report)
    pristine()
    check_scrape()
    if log_error:
        raise log_error
    require(summary["falco_denied_2m"] > 0, "No recent Falco EACCES evidence in Loki")
    summary["falco_recovery_2m"] = events("falco", "rule=HomeLab protected file open attempt",
                                           "result=SUCCESS")
    require(summary["falco_recovery_2m"] > 0, "No recent Falco recovery evidence in Loki")


def experiment(smoke):
    pristine()
    check_scrape()
    with client("preview") as preview, client("verify") as verify:
        clients = (preview, verify)
        if smoke:
            result = tick(clients)
            print("Smoke test:", result)
            require(result == dict(control=200, protected=200, verify=200), "Smoke test failed")
            return
        prefix = STATE / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        summary = {"started": utc(), "complete": False}
        print("Results:", prefix.name, "in .run/", flush=True)
        try:
            with prefix.with_suffix(".csv").open("x", buffering=1) as file:
                writer = csv.writer(file)
                writer.writerow(["utc", "phase", "cycle", "control", "protected", "verify"])
                run(clients, writer, summary)
            summary["complete"] = True
        finally:
            summary["finished"] = utc()
            prefix.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check", "up", "smoke", "run", "status", "rollback", "down"])
    cmd = parser.parse_args().command
    os.umask(0o077)
    if cmd == "status":
        print(tetra("list"))
        docker(*COMPOSE, "ps", stream=True)
        return
    STATE.mkdir(exist_ok=True)
    with (STATE / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if cmd == "rollback":
                STOP.touch()
                print("Cancellation requested. Wait for removal confirmation, then check status.")
                return
            raise RuntimeError("Another operation is running") from None
        STOP.unlink(missing_ok=True)
        if cmd == "rollback":
            rollback()
        elif cmd == "down":
            rollback()
            docker(*COMPOSE, "down", "--volumes", timeout=120, stream=True)
        elif cmd in ("check", "up"):
            pristine()
            docker(*COMPOSE, "config", "--quiet")
            if not docker(*COMPOSE, "ps", "-q", "frontend"):
                with socket.socket() as probe:
                    probe.bind(("127.0.0.1", 18082))
            for sensor in ("tetragon", "falco", "ebpf-alloy", "ebpf-loki", "grafana"):
                require(docker("inspect", "-f", "{{.State.Running}}", sensor) == "true",
                        sensor + " is not running")
            address("grafana")
            address("ebpf-loki")
            print("Compose, policy baseline and Grafana/Loki network OK.", flush=True)
            if cmd == "up":
                docker(*COMPOSE, "build", "backend", timeout=600, stream=True)
                docker(*COMPOSE, "up", "-d", "--no-build", "--wait", "--wait-timeout", "90",
                       timeout=600, stream=True)
                check_scrape()
                print("Demo started. Temporary Prometheus is scraping the backend.")
        else:
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(sig, cancel)
            experiment(cmd == "smoke")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("STOP:", exc, file=sys.stderr)
        if OWNER.exists():
            print("Cleanup unconfirmed. Run ./run-experiment.sh rollback and status.", file=sys.stderr)
        sys.exit(1)
