# Grafana alerting validation

Use Grafana-managed alert rules and the existing authenticated Grafana UI. Configure an operator-approved contact point privately; do not commit recipients, tokens, credentials, or raw notification payloads.

## Rule definitions

| Rule | Data source | Instant query | Condition | Pending |
|---|---|---|---|---|
| HomeLab benign validation | Loki-eBPF | `sum(count_over_time({source="falco"} |= "rule=HomeLab benign observation" [5m])) or on() vector(0)` | above 0 | 0s |
| Tetragon scrape unavailable | Prometheus | `up{job="tetragon"} or on() vector(0)` | below 1 | 1m |
| Falco scrape unavailable | Prometheus | `up{job="falco"} or on() vector(0)` | below 1 | 1m |

Use a 30-second or 1-minute evaluation interval. Set a threshold expression on the numeric instant query and select the intended contact point. If using a range query, reduce to Last before threshold. Configure datasource query errors separately; do not treat query errors as a quiet normal state. The zero fallback on the benign marker query is intentional for empty event windows, not proof of collector health. Scrape health rules detect missing or unreachable agent series; separate Loki/Alloy monitoring will follow.

Suggested labels: lab=ebpf, severity=info for validation, severity=warning for unavailable targets. Use concise non-sensitive summaries; the marker is a functional test, not a security incident.

## End-to-end acceptance

1. Verify the contact point using Grafana's test feature. This is not sufficient to prove rule delivery.
2. Create the rules and verify they evaluate normally before the test.
3. Generate the known benign echo marker once; record UTC marker time.
4. Record when the rule fires, the actual notification arrives, and the rule resolves after the five-minute window expires. Allow for evaluation and notification grouping delays.
5. Generate an unrelated harmless echo and confirm it does not trigger the marker rule.
6. Record result and timing without exposing private recipient or raw telemetry. Do not auto-remediate or enable enforcement.

References: [Grafana-managed alert rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/create-grafana-managed-rule/), [Loki alerting](https://grafana.com/docs/grafana/latest/datasources/loki/alerting/).

Status (2026-12-06): operator confirmed both agent availability rules are configured and Normal. Actual end-to-end notification receipt and resolution timing not yet documented.
