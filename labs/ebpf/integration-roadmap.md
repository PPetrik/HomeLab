# Integration roadmap

The existing lab demonstrated passive execution observation (Tetragon), rule-based detection (Falco), and application/dependency visibility (Coroot). It is not yet a complete operational monitoring system.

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

Status: proposed, not deployed.
