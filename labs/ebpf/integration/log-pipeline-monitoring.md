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
