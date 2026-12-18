# Selective file access on a Linux Docker host

This experiment uses three fixed operations on two synthetic files in one backend container.
Two clients make independent requests through Nginx. One client invokes the reader twice.
The other checks the digest of the same protected file with a separate executable.

- `/api/control` runs `reader` on `control.txt`. Expect HTTP 200 throughout.
- `/api/protected` runs `reader` on `protected.txt`. Expect HTTP 200 in monitor mode,
  403 during enforcement and 200 after removing the policy.
- `/api/verify` runs `/usr/bin/sha256sum` on `protected.txt`. Expect HTTP 200 and
  the original digest in every phase. Both the backend and client check the digest.

The backend maps a reader exit status of 1 with an English permission error to HTTP 403.
Other execution failures and digest mismatches produce HTTP 500. SHA-256 here checks
integrity only. This test does not implement document signing or exercise a vulnerability.
The [earlier two-operation study](isolated-public-lab.md) documents a separate deployment.
The outcomes above are acceptance criteria for this version.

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

The [policy](../demo/deny-test-open.yaml) is **host-wide**. It matches the absolute executable
and file paths on the `openat` hook, without a container selector. Reserve these two paths for the
demo. Do not run other copies of the workload during a test. The runner checks the pinned SHA-256,
an empty policy list and absence of the legacy host demo directory. The Compose clients never receive
the Docker socket or permission to manage policies.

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
2. Import [grafana-dashboard.json](grafana-dashboard.json) using the Grafana dashboard import
   screen. Select the new Prometheus and the existing Loki data source for the two inputs.
   The three HTTP charts use 30-second rates. The two Loki charts show policy matches
   and Falco outcomes. The rate window smooths transitions. Use the recorded UTC times
   and CSV for exact boundaries and counts.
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

The runner records a timestamped CSV and JSON in the ignored local `.run/` directory. A successful
run has `complete: true`. Loki counts are rolling two-minute checks, not per-request attribution.
The existing Falco rule observes the protected reader only. The verify response and digest
establish the second executable's success. Capture the dashboard and service map before teardown.
Review screenshots for private hostnames and unrelated activity before publishing.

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

After saving the evidence, remove only the temporary data source and demo dashboard from
Grafana. Then run `./run-experiment.sh down` to remove the demo containers, its networks
and temporary measurement volume. The external `ebpf-logs` network and existing services
are retained. Local CSV and JSON results remain in the checkout.
