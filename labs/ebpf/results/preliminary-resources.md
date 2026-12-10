# Preliminary resource observations — 2026-12-06 UTC

The operator intentionally ended the measurement windows early and accepted the results for the functional demonstration. The Coroot-only capture contains 11 timestamps spanning 5 minutes between first and last sample; the combined capture contains 9 timestamps spanning 4 minutes, at 30 s intervals. All expected container rows are present at each recorded timestamp. These are preliminary short observation windows under ordinary home-lab workload, not a controlled benchmark. No baseline-only or isolated repeated Tetragon/Falco series is available yet.

| Phase | Samples | Host CPU busy mean (%) | Host memory used mean (MiB) | Sum of observed lab-container CPU (%) | Sum of observed lab-container memory (MiB) |
|---|---:|---:|---:|---:|---:|
| Coroot only | 11 | 6.47 | 3949.48 | 5.41 | 768.11 |
| Combined | 9 | 7.19 | 4182.71 | 6.73 | 969.76 |

| Phase | Host CPU range (%) | Host memory range (MiB) | Lab-container memory range (MiB) |
|---|---:|---:|---:|
| Coroot only | 5.05–8.24 | 3720.40–4348.98 | 745.46–776.34 |
| Combined | 5.03–11.53 | 3938.07–4879.23 | 957.66–992.23 |

## Per-container means

| Container | Coroot-only CPU (%) | Coroot-only memory (MiB) | Combined CPU (%) | Combined memory (MiB) |
|---|---:|---:|---:|---:|
| tetragon | N/A | N/A | 0.17 | 96.82 |
| falco | N/A | N/A | 0.91 | 97.38 |
| coroot-lab-coroot-1 | 0.07 | 70.88 | 0.22 | 70.78 |
| coroot-lab-node-agent-1 | 1.37 | 454.46 | 1.42 | 457.60 |
| coroot-lab-cluster-agent-1 | 0.18 | 31.32 | 0.27 | 31.55 |
| coroot-lab-prometheus-1 | 1.18 | 35.44 | 1.31 | 36.23 |
| coroot-lab-clickhouse-1 | 2.61 | 176.01 | 2.43 | 179.40 |

Host CPU uses /proc/stat deltas (idle and iowait excluded from busy). Docker CPU percentages use per-core normalization and therefore are not directly comparable to host-wide CPU percentages. Container memory is Docker stats reported usage, not the complete host resource overhead. The Coroot stack includes storage and UI components, so report node-agent and stack measurements separately. The combined stack used approximately 970 MiB of reported container memory in the observed window; the Coroot node agent alone used approximately 455–458 MiB.

The captures confirm simultaneous running containers, not detection accuracy, absence of event loss, application-level latency, or causality for differences in host utilization. The operator accepted these observations as sufficient for the article's qualitative demonstration. Equal-duration repeated windows and a baseline would be required only for a quantitative overhead or comparative benchmark claim; no such claim is made. Raw household data is not published.

## Observed image digests

- Tetragon: `quay.io/cilium/tetragon@sha256:5ed9088a1582131d71b06c98e0d549a37a71ae63ab13aabefc7a47553c822a9d`
- Falco: `falcosecurity/falco@sha256:1562a643953f938e02f47319b5214d93a235f11f646d60e9b8a516fd5a64698e`
- Coroot: `ghcr.io/coroot/coroot@sha256:5b600ebc669f3ad1782cfc2c353789d34f1727e2c4e026531b489697cb7c256b`
- Node agent: `ghcr.io/coroot/coroot-node-agent@sha256:931678d28d13dcb002a27e2bde4609441f276c8e95422333831d5e9a3475f554`
- Cluster agent: `ghcr.io/coroot/coroot-cluster-agent@sha256:d49a3da9eb7ff0a0cfcb5c938253e1cff52c3c4420630e2c8819d339c485a296`
- Prometheus: `prom/prometheus@sha256:7a34573f0b9c952286b33d537f233cd5b708e12263733aa646e50c33f598f16c`
- ClickHouse: `clickhouse/clickhouse-server@sha256:85b97f63dcfff47790d26bb5d5801637aaddb2b93e5e9aee27a686c2fb2b9916`
