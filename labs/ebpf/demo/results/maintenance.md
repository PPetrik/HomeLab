# Planned backend maintenance (2026-12-06)

| Phase | Requests | HTTP status counts | Median ms | p95 ms (nearest rank) |
|---|---:|---|---:|---:|
| normal | 15 | 200: 15 | 0.920 | 1.030 |
| maintenance | 15 | 504: 14; 502: 1 | 2002.523 | 2002.954 |
| recovered | 15 | 200: 15 | 0.907 | 2.817 |

UTC probe start timestamps: last normal 19:55:43, first failed 19:55:45, last failed 19:56:39, first recovered 19:56:44. Probe-start span from first failed to first recovered is 59s, not exact outage duration. The 15 serial requests took longer than 30s due to the 2s proxy connect timeout and sleep; no exact stop/start timestamps were collected. HTTP errors are measured by the local client and are consistent with the configured proxy timeout; one fast HTTP 502 is retained as observed.

Operator reported nginx process events in Grafana and two backend restarts reported by Coroot. Coroot showed Net inspection on frontend, not backend; the backend profiling view showed no profiles in ClickHouse. The Net inspection concerns dependencies initiated by the application, and this backend serves static inbound requests. Low CPU consumption is a plausible explanation for missing CPU samples but not verified. L7 tracing and pinger were disabled in this deployment, so HTTP status and ICMP latency are not attributed to Coroot. No evidence of an exact Coroot detection latency, event-level causal linkage, or failure to collect all backend metadata.

References: [Network inspection](https://docs.coroot.com/inspections/network/), [node agent metrics](https://docs.coroot.com/metrics/node-agent/), [profiling](https://docs.coroot.com/profiling/overview/).
