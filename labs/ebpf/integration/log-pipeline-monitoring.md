# Log pipeline meta-monitoring

Alloy exposes its metrics on port 12345 inside the private `ebpf-logs` Docker network. Loki exposes metrics on port 3100 in the same network. Neither port is published to the host. Existing Prometheus must be attached to `ebpf-logs` (`docker network connect ebpf-logs prometheus` if not already attached).

Append these jobs to the existing `scrape_configs` list in a candidate configuration, preserving all existing jobs:

```yaml
  - job_name: loki
    scrape_interval: 30s
    static_configs:
      - targets: ['ebpf-loki:3100']
  - job_name: alloy
    scrape_interval: 30s
    static_configs:
      - targets: ['ebpf-alloy:12345']
```

Back up the existing host configuration, validate the candidate using `promtool check config` inside the Prometheus container, then install the validated candidate. Restart the existing Prometheus container (do not recreate or remove its storage). On the lab host the previous configuration remained active until container restart; the exact cause was not independently established. Verify the active config and `up` after at least one scrape interval.

## Observed result (2026-12-06)

| Job | up |
|---|---:|
| mktxp | 1 |
| NUK | 1 |
| prometheus | 1 |
| falco | 1 |
| tetragon | 1 |
| loki | 1 |
| alloy | 1 |

Operator confirmed all seven targets reachable after container restart. This verifies metric scraping, not lossless log delivery. Discover component metrics and validate delivery separately.

References: [Alloy HTTP endpoints](https://grafana.com/docs/alloy/latest/reference/http/), [Loki meta-monitoring](https://grafana.com/docs/loki/latest/operations/meta-monitoring/).

## Delivery monitoring

Operator confirmed creation of Loki and Alloy scrape-availability rules. Exposed metric names confirmed: `loki_write_sent_entries_total`, `loki_write_dropped_entries_total`, `loki_distributor_lines_received_total`, `loki_discarded_samples_total`. Dashboard `grafana-ebpf-health.json` adds send/receive rates and drop increments, with Loki discards broken down by reason. Optional `loki_process_dropped_lines_total` may appear only after a processing drop; `stale_event` reflects the intentional 30-minute age cutoff. Missing data must not be interpreted as evidence of complete delivery. Alloy exhausted retries and Loki discards may overlap and cannot simply be summed. No end-to-end lossless delivery claim.

Suggested warning rules in Grafana using Prometheus instant queries, Above 0, 30s or 1m evaluation, 0s pending:

- `sum(increase(loki_write_dropped_entries_total{job="alloy"}[5m])) or on() vector(0)`
- `sum(increase(loki_discarded_samples_total{job="loki"}[5m])) or on() vector(0)`

The fallback is for unused counter series, paired with independent scrape-health alerts; do not mask query errors. Rule and dashboard delivery verification remain pending.

See [Alloy loki.write](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.write/) and [Loki rate limits and validation](https://grafana.com/docs/loki/latest/operations/request-validation-rate-limits/).
