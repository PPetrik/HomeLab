# Selective file access on a Linux Docker host

**[Measured results](results/README.md)** · [Aggregate data](results/summary.json) ·
[Full dashboard](grafana-dashboard.json) · [Print dashboard](grafana-ebpf-print.json)

The `preview-client` asks Nginx for two documents. The `verify-client` independently
requests a checksum of one of them. Both reach the same backend, which runs `reader`
(a copy of `cat`) and `sha256sum` as the same unprivileged user. The two controls
test whether a file remains available to a different program and whether the original
program can still open another file.

## Expected responses

- `/api/control` runs `reader` on `control.txt`. Expect HTTP 200 throughout.
- `/api/protected` runs `reader` on `protected.txt`. Expect HTTP 200 in monitor mode,
  403 during enforcement and 200 after removing the policy.
- `/api/verify` runs `/usr/bin/sha256sum` on `protected.txt`. Expect HTTP 200 and
  the original digest in every phase. Both the backend and client check the digest.

The backend maps a reader exit status of 1 with an English permission error to HTTP 403.
Other execution failures and digest mismatches produce HTTP 500. SHA-256 here checks
integrity only. This test does not implement document signing or exercise a vulnerability.
The [earlier two-operation study](isolated-public-lab.md) documents a separate deployment.

## Scope and prerequisites

Use a separate checkout on the local Linux Docker host. Keep the existing monitoring directories
in place. Run commands from `labs/ebpf/runtime-demo` as a user with access to the local Docker
socket. The runner uses Python 3.11+ standard library, Docker Compose v2+ and the local socket.
The included tests need GNU cat and sha256sum. Use a kernel supporting the already validated
Tetragon syscall return override, a standalone `tetragon` v1.8.0 agent and these existing services:

- `falco` with [the synthetic file rule](../falco/homelab.yaml).
- `ebpf-alloy` with [the event pipeline](../logs/config.events.alloy) and `ebpf-loki`.
- `grafana` and Loki on the existing Docker bridge `ebpf-logs`.
- Coroot with its node agent for the optional service map.

The [policy](../demo/deny-test-open.yaml) is **host-wide**. It matches the executable path
and the exact pathname string passed to `openat`, without a container selector. Reserve both
paths for the demo. Do not run other copies of the workload during a test. The runner checks the
pinned policy SHA-256, an empty policy list and absence of the legacy host demo directory. The
Compose clients never receive the Docker socket or permission to manage policies.

## 1. Check before deployment

```sh
python3 -B -m unittest discover -s tests
./run-experiment.sh check
```

The tests use temporary files, loopback and simulated policy responses. The check validates
Compose, running sensors, network membership and the policy baseline. It does not start
containers, create traffic or install a policy.

## 2. Deploy and test without enforcement

```sh
./run-experiment.sh up
./run-experiment.sh smoke
./run-experiment.sh status
```

The wrapper combines `compose.yaml` with `compose.article.yaml` under the dedicated project
`ebpf-article-demo`. It builds the local image, starts five containers and checks the new
Prometheus target. The smoke test sends one request per operation. Require three 200 responses
and an empty Tetragon policy list. Reading the test file can trigger configured Falco alerts.

Only Nginx is published, on `127.0.0.1:18082`. Use a private SSH tunnel if needed. The browser UI
is at `http://127.0.0.1:18082/` on the host. Never publish the demo or monitoring interfaces.
The original `compose.monitoring.yaml` overlay is for a separate installation. Do not combine it
with this workflow.

## 3. Set up Grafana and Coroot

1. In the existing Grafana, add a non-default Prometheus data source named `HomeLab article`.
   Use `http://article-prometheus:9090` and set the scrape interval to 5 seconds. Save and test.
   This address resolves inside Docker. No additional host port or edits to existing
   Prometheus configuration are needed.
2. In Grafana, import [grafana-dashboard.json](grafana-dashboard.json) for detailed inspection
   or [grafana-ebpf-print.json](grafana-ebpf-print.json) for a single figure. For each import,
   map `DS_PROMETHEUS` to `HomeLab article` and `DS_LOKI` to the existing Loki source with
   Tetragon and Falco events. Both dashboards use the same queries and have different UIDs,
   so they can coexist.
3. In Coroot, focus on `frontend` and the two client services during traffic. Look for
   `preview-client` and `verify-client` calling Nginx, then Nginx calling `backend`.
   The service map shows network dependencies. The two file readers are processes inside
   the backend. With L7 tracing disabled, HTTP outcomes come from application metrics.

The temporary Prometheus only scrapes `article-backend:8080` over a project-private network.
Its storage is scoped to the demo and retains at most six hours or 128 MB of TSDB blocks.
The primary and Coroot Prometheus instances keep their existing configurations.

## 4. Run once, attended

```sh
./run-experiment.sh run
```

Allow about nine minutes. Leave the terminal attached and do not use the manual buttons
while the run is in progress. One baseline cycle precedes three phases of 90 cycles each.
Every two seconds the host requests one cycle from each client. That yields 810 measured HTTP
requests and three additional baseline requests. The separate smoke test and health probes
are outside those counts.

1. Load in monitor mode. Verify every response, 90 suppressed overrides, zero actual overrides,
   a working scrape and recent evidence from both sensors before switching modes.
2. Require the selective HTTP 403 and two successful controls on each cycle. Verify 90 new
   overrides. On failure the runner attempts immediate cleanup.
3. Delete the policy and confirm absence before the recovery phase. Repeat all three operations,
   check the scrape and require recent Falco denial and recovery evidence.

## 5. Check the result and capture the figures

Run `./run-experiment.sh status` and confirm that the policy list is empty. The runner saves
a CSV and a JSON file with the same UTC stem under the ignored local `.run/` directory.
Check for `"complete": true` in the JSON and compare the CSV by phase with the
[recorded run](results/README.md). The CSV provides client outcomes for every cycle.
The JSON contains Tetragon counter snapshots and separate two-minute Loki checks.

Capture both views before teardown and while the temporary Prometheus still has the samples.

- **Grafana.** The print dashboard (`homelab-ebpf-print-v1`) opens on the last 11 minutes.
  For a repeatable capture, select a fixed range from about one minute before `started`
  to one minute after `finished` in the run JSON. Account for the browser time zone.
  Use the light theme for print and keep the panel titles, axes and legends. The three top
  panels show HTTP rates, and the lower two count policy matches and Falco outcomes.
  All five use rolling 30-second windows, so transitions may overlap.
- **Coroot.** Capture the dependency map for `frontend` with both clients and the backend
  visible. Exclude unrelated telemetry and private identifiers from any published figure.

Keep raw events and the contents of `.run/` private. The [aggregate data](results/summary.json)
illustrate what can be shared without exposing host details.

## Interrupt and recover

Press Ctrl+C or run the following in another terminal from the **same checkout**:

```sh
./run-experiment.sh rollback
./run-experiment.sh status
```

An active runner receives a stop request. Wait for removal confirmation and verify the policy
list again. On normal errors, SIGINT, SIGHUP or SIGTERM the runner attempts cleanup. SIGKILL,
a host outage or unavailable Docker can prevent cleanup. Keep `.run/owner.json` until the policy
is gone. A retry after the runner exits verifies the agent instance and policy ID before deleting
anything. A small copy of the reviewed YAML may remain under the agent's temporary directory.
It is not an active policy.

If the add command times out or ownership cannot be verified, inspect the live policy first:

```sh
docker exec tetragon tetra tracingpolicy list -o json
```

Only if independently confirmed to be this test's global gRPC policy, remove it manually and verify:

```sh
docker exec tetragon tetra tracingpolicy delete homelab-test-file-open
docker exec tetragon tetra tracingpolicy list
```

## Teardown

After saving the evidence, remove the demo dashboards you imported and the temporary
`HomeLab article` data source. Keep the shared Loki and existing Prometheus data sources.
Then run `./run-experiment.sh down` to remove the demo containers, their private networks
and the temporary measurement volume. The external `ebpf-logs` network and existing services
are retained. Local CSV and JSON results remain in the checkout.
