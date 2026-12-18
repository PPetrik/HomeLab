# Integration roadmap

The existing lab demonstrated passive execution observation (Tetragon), rule-based detection (Falco), and application/dependency visibility (Coroot). It is not yet a complete operational monitoring system.

## Selective access validation

The [three-operation run](runtime-demo/results/README.md) covered the detection and
enforcement checks in priority 1 below. It paired Tetragon action counters with Falco
`openat` results and client responses, including two controls and recovery after policy
removal. Both event sources reached Loki. Notification delivery and resolution, event
loss during rotation, performance comparisons and recovery after a reboot remain open.

## Target architecture

- Tetragon and Falco: local event sources; bounded retention, private access and safe event selection.
- Grafana Alloy and Loki: collect selected security events into a local searchable event store, without ingesting household application logs by default. Prefer dedicated event files or restricted forwarding over unrestricted Docker socket access.
- Existing Prometheus: scrape private agent metrics, measure agent availability, counters and collection health; keep the existing TSDB unchanged except for additive scrape targets.
- Existing Grafana: unified operational dashboards, alert history, and links to Coroot. Coroot retains its own isolated Prometheus and ClickHouse.
- Existing reverse proxy: authenticated private interfaces with TLS where appropriate. Do not publish raw event storage, metrics endpoints, agent APIs or database ports to the Internet.
- Existing uptime monitoring: monitor component health and ingestion failures; notifications are human-reviewed. No automatic enforcement or response to detected activity.

## Implementation stages

1. Instrument Tetragon/Falco health and event counters through private Prometheus scrape targets; verify targets and baseline.
2. Add local persistent Loki and Alloy with explicit log selection, retention and access restrictions; enable JSON event exports and validate ingestion with harmless synthetic marker events.
3. Build a Grafana dashboard with service/agent health, event/alert counts, collection error/drop indicators and time-correlated event views; link Coroot for application dependencies.
4. Configure notifications for a small set of reviewed defensive rules and agent failures; verify end-to-end delivery using benign markers. Keep security response manual.
5. Demonstrate correlation on a dedicated synthetic application using normal requests and a controlled availability/latency change. Record timestamps, observed events, alert delivery and service recovery. No real exploitation is necessary.
6. Persist configuration and volumes; test restart, rollback, backup coverage, access control and retention. Record acceptance evidence separately from the configuration.

## Acceptance criteria

All three agents run together, private metrics are reachable and collection errors visible, selected events can be queried across time, a known benign marker produces a rule notification, the application remains functional, and configurations plus recovery steps are reproducible. Distinguish a telemetry pipeline validation from claims of comprehensive security coverage, prevention or incident attribution.

## References

- [Tetragon metrics](https://tetragon.io/docs/installation/metrics/)
- [Falco metrics](https://falco.org/docs/concepts/metrics/)
- [Falco output channels](https://falco.org/docs/concepts/outputs/channels/)
- [Loki and Alloy ingestion](https://grafana.com/docs/loki/latest/send-data/alloy/)
- [Coroot architecture](https://docs.coroot.com/installation/architecture/)

## Metrics integration — 2026-12-06

The Tetragon and Falco [metrics overrides](tetragon/compose.metrics.yaml) and [Falco override](falco/compose.metrics.yaml) attach both agents to the internal ebpf-metrics Docker network, without published metrics ports. The existing Prometheus container was attached to the same network; the existing TSDB and configuration jobs were retained. See [scrape job fragment](integration/prometheus-scrape-jobs.yml).

An initial configuration edit produced an empty candidate file. The original configuration was restored from its preserved backup. A corrected candidate was validated with promtool before applying, but the running container still saw the old individually bind-mounted file (different SHA-256 hashes). SIGHUP reloaded that old file, so a container restart was necessary to remount the current source. After restart, all five jobs reported up=1, including both added agent jobs and all three existing jobs. No existing TSDB replacement was performed.

Metrics: the operator confirmed dashboard panels and additional Falco syscall, rule-match and CPU metrics. Falco container memory initially returned zero on cgroup v2; `/sys/fs/cgroup/memory.current` was readable. Setting FALCO_CGROUP_MEM_PATH to that path yielded 50,802,688 bytes (approximately 48.4 MiB).

## Log pipeline — 2026-12-06

Loki 3.7.11 and Alloy v1.22.0 were deployed on a separate internal network with persistent volumes and 72h Loki retention. Grafana successfully queried a synthetic file marker. Tetragon then exported JSON with native rotation; Falco emitted JSON to a dedicated root-access-only directory and logrotate was configured. Alloy rewrites entries into minimized summaries; raw arguments are not forwarded.

The operator observed two Tetragon validation events. Falco emitted its test alert to a file, but Alloy started before the file existed and skipped its static target. Restarting Alloy after the file appeared resolved the issue, and Falco became searchable in Grafana. Alloy logs also reported late historical entries rejected by Loki. The revised configuration adds periodic file discovery and an explicit 30-minute stale-event drop counter; it preserves original timestamps. These revisions, rotation behavior, negative control and alert delivery remain to be verified.

Dashboard configurations: [agent health](integration/grafana-ebpf-health.json), [runtime events](integration/grafana-ebpf-events.json).

Status: metric scrape and both event sources verified. Revised discovery/rotation and notification verification pending.

## Remaining acceptance and article experiments (2026-12-06)

Confirmed: seven Prometheus jobs up; dashboards and availability/loss rules configured; Coroot synthetic dependency workload, maintenance HTTP measurements and CPU-profile visibility; narrowly scoped Tetragon monitor/enforce/rollback demonstrated. Coroot LAN reverse proxy setup has been reported completed. See [demo results](demo/results), [profiling](demo/profiling.md), and [enforcement](demo/enforcement.md).

Priority 1: extend the sanitized event schema for the known synthetic Tetragon policy (policy name, hook, event/action and mode evidence; never retain raw arguments). Add a Falco detection rule for the same benign test action. Compare detection versus selective enforcement with UTC timestamps, a negative control and actual notification receipt/resolution. Do not claim that the configured action field alone demonstrates enforcement; use policy counters and the application exit status.

Priority 2: repeat the bounded test with and without agents using a stable workload and documented time windows; compare request success/latency, host CPU and memory, collection loss counters. Distinguish resource snapshots from causal performance estimates.

Priority 3: verify restart, persistence and recovery; document startup policy, health checks, retention/disk size, isolated access, backups and rollback. Retain raw telemetry privately. Publish only synthetic data, aggregate values, redacted screenshots, exact image digests and versioned configuration.

Optional: bounded synthetic Coroot disk-I/O profiling demonstration. No need to add another vendor or reproduce real vulnerabilities to establish these results.
