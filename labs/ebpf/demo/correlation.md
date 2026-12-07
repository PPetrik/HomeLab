# Correlated runtime experiment

Use the dedicated synthetic reader and files described in [enforcement.md](enforcement.md). The Falco rule detects the exact test open; Alloy preserves the rule and returned status and the whitelisted Tetragon policy hook and configured action. No raw arguments or real secrets are retained in Loki. Falco 0.45.2 reported a deprecated `evt.dir` clause; removing it produced successful validation. Both validators returned zero before container recreation; after recreation the temporary validation files no longer existed, which is expected. On 2026-12-07 the operator confirmed the new Falco rule event is searchable in Grafana.

In Grafana Explore, use `{source=~"falco|tetragon"} |~ "HomeLab protected file open attempt|policy=homelab-test-file-open"`. For an optional Grafana-managed notification, use an instant Loki query `sum(count_over_time({source="falco"} |= "rule=HomeLab protected file open attempt" [5m])) or on() vector(0)`; threshold Above 0, pending 0s, evaluate every 30s, severity info. Wait until Normal before triggering, and record actual notification receipt and eventual recovery. Keep query errors separate from Normal.

Load the existing policy in monitor mode, confirm status, record UTC timestamps and read control/protected synthetic files. Verify both succeed and only the protected operation matches. Switch the same narrow policy to enforce mode, verify mode, repeat the two reads, and record exit statuses and policy counters. Delete the policy immediately after the test and verify no policy is loaded and the synthetic file is readable again. Never use real sensitive files or production processes. The Falco rule event status and Tetragon configured action are independent observations. The configured action alone does not prove actual enforcement: use NENFORCE and the observed return status. If a Falco failed-open event is absent, record that gap rather than infer the operation did not occur. Confirm Coroot demo service health independently if desired; this does not constitute application causation.

## Observed results (2026-12-07)

| Phase | UTC | Control exit | Protected exit | NPOST | NENFORCE | NMONITOR |
|---|---|---:|---:|---:|---:|---:|
| Monitor | 12:28:54 | 0 | 0 | 1 | 0 | 1 |
| Enforce | 12:30:58 | 0 | 1 (Permission denied) | 2 | 1 | 1 |
| Rollback | after enforce | not repeated | 0 | policy deleted | — | — |

The operator confirmed actual notification delivery: Firing at 12:29 UTC (displayed to minute precision, A=1), Resolved at 12:34 UTC (A=0). This proves receipt and resolution for the configured Falco-derived rule. Exact delay in seconds is not available. The screenshot below establishes the source-specific event sequence independently of the notification. The reported resolution at 12:34 UTC is earlier than the expected expiry of a five-minute window after the final event at 12:30:59 UTC; exact evaluation history and notification grouping have not been verified. No recipients, private links or internal identifiers published.

## Cross-source event timeline

The operator supplied a Grafana screenshot showing five matching events. Display timestamps were local UTC+02:00; normalized below to UTC.

| UTC timestamp | Source | Event / outcome |
|---|---|---|
| 12:28:54.032 | Tetragon | policy match; configured action Override |
| 12:28:54.032 | Falco | SUCCESS |
| 12:30:58.384 | Tetragon | policy match; configured action Override |
| 12:30:58.384 | Falco | EACCES |
| 12:30:59.181 | Falco | SUCCESS after policy deletion |

No matching control-file records are visible in this query. The screenshot has millisecond display precision; equal displayed timestamps do not establish exact ordering or latency. Tetragon's identical configured action field in monitor/enforce is distinguished by the independently observed counters and Falco status. The rollback has no matching Tetragon policy event. The screenshot is not published; this table preserves the synthetic evidence without unrelated metadata.

Status: cross-source correlation, detection notification, selective enforcement and rollback verified; exact notification evaluation timing remains unverified.
