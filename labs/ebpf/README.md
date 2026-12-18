# eBPF runtime observability lab

## Objective

Evaluate three complementary tools on an existing Ubuntu Docker host. Tetragon observes processes and can enforce a policy, Falco detects selected events, and Coroot maps application dependencies. Start in passive observation mode. The [selective access experiment](runtime-demo/README.md) temporarily applies a host-wide policy matching one executable path and one file path. Reserve both paths for this test.

## Selective access experiment

During enforcement, all 90 attempts by `reader` to open `protected.txt` failed as intended.
In the same 90 cycles, `sha256sum` verified that file every time and `reader` successfully
read `control.txt` every time. All 90 protected reads succeeded after policy removal.

- [Run the three-operation demo](runtime-demo/README.md)
- [Read the results and limits of the experiment](runtime-demo/results/README.md)
- Import the [full Grafana dashboard](runtime-demo/grafana-dashboard.json) or the
  [compact print layout](runtime-demo/grafana-ebpf-print.json).

## Method
1. Record kernel version, architecture, kernel BTF availability, cgroup mode, Docker/Compose versions and memory/disk headroom.
2. Collect a baseline using the existing Prometheus and node-exporter. Compare equal-duration observation windows under comparable workload conditions: baseline, Tetragon only, Falco only, Coroot only, then combined. Record image digests, timestamps in UTC, CPU, memory, event counts, collection errors and application health. Repeat measurements and report variability, not only averages.
3. Keep outputs and raw events private. Publish sanitized aggregate results, configuration templates and clearly distinguished observations. Do not publish home topology, command arguments, personal information or credentials.
4. Rollback: stop/remove only the lab containers; existing application configuration remains unchanged. The pre-eBPF file-level backup has passed repository integrity and isolated restoration checks. Bare-metal boot recovery and first scheduled backup are not yet verified.

## Preflight
Run on the Linux Docker host:
```sh
uname -r
uname -m
cat /etc/os-release
docker version --format '{{.Server.Version}}'
docker compose version
test -r /sys/kernel/btf/vmlinux && echo BTF_OK
grep -E '^CONFIG_(BPF|BPF_SYSCALL|BPF_JIT|DEBUG_INFO_BTF|CGROUP_BPF|FTRACE|KPROBES|PERF_EVENTS)=' /boot/config-$(uname -r)
findmnt -t bpf,tracefs,cgroup2
free -h
df -h /
vmstat 1 11
```

## References
- [Tetragon Docker installation](https://tetragon.io/docs/getting-started/install-docker/)
- [Falco container deployment](https://falco.org/docs/setup/container/)
- [Coroot requirements](https://docs.coroot.com/installation/requirements/)
- [Coroot Docker installation](https://docs.coroot.com/installation/docker/)

## Preflight results — 2026-12-06

| Item | Observed |
|---|---|
| OS | Ubuntu 24.04.4 LTS |
| Kernel and architecture | 6.8.0-151-generic, x86_64 |
| Docker / Compose | 29.4.3 / v5.1.3 |
| Kernel BTF | Available |
| BPF, BPF_SYSCALL, BPF_JIT, CGROUP_BPF, PERF_EVENTS, KPROBES, DEBUG_INFO_BTF, FTRACE | All enabled |
| Mounted interfaces | cgroup2, bpffs, tracefs |
| Memory | 11 GiB total, 8.4 GiB available |
| Root filesystem | 466 GiB total, 316 GiB available |
| CPU | 95–98% idle during short vmstat observation |
| Existing containers | 12 running |

Preflight passed. The short vmstat sample is a readiness observation, not a full experimental baseline.

## Tetragon observation — 2026-12-06

Tetragon was started and the operator observed process execution and exit events. A benign test command `/usr/bin/echo HomeLab-eBPF-observation` produced both process and exit events, exit status 0. Routine system activity and application health-check processes were also visible. Raw household telemetry is intentionally omitted. At 16:44:18 UTC, the single Docker stats sample reported 2.66% CPU and 84.29 MiB memory. Image digest: sha256:5ed9088a1582131d71b06c98e0d549a37a71ae63ab13aabefc7a47553c822a9d. The agent was stopped before Falco. Collection-loss metrics and controlled interval statistics remain pending.

## Falco detection

The [Compose configuration](falco/compose.yaml) uses the modern eBPF driver with explicitly selected capabilities, no published ports and no enforcement actions. The [local rules](falco/homelab.yaml) report the process name for a benign echo marker and the result of `openat` for the synthetic reader opening the protected file. For the standalone Falco observation, stop Tetragon after its observation window, start Falco, execute the same marker and verify a NOTICE event. Keep both agents running for the selective access experiment. Record the image digest, resource consumption and startup status. Falco 0.45.2 started at 16:45:10 UTC with modern eBPF; the benign rule emitted a NOTICE at 16:45:27 UTC. A single Docker stats sample reported 0.82% CPU and 49.85 MiB memory. Image digest: sha256:1562a643953f938e02f47319b5214d93a235f11f646d60e9b8a516fd5a64698e. These are point samples, not comparative benchmark results.

## Coroot

Deploy a dedicated Community Edition stack with its own Prometheus and ClickHouse, so existing monitoring remains unchanged. The initial configuration disables container log parsing and application-layer tracing to limit sensitive telemetry, with no published database or metrics ports. The initial default UI is loopback-only; the operator subsequently configured a LAN bind and private HTTPS reverse proxy as described in [reverse-proxy.md](coroot/reverse-proxy.md). Record image digests and verify application inventory, network dependencies and resource metrics. The operator confirmed the UI displayed dependency graphs and other telemetry. All five containers were running; Prometheus and ClickHouse reported healthy. Versions: Coroot 1.29.4, node agent 1.38.3, cluster agent 1.12.0, Prometheus v2.53.5, ClickHouse 24.3 (linux/amd64). The UI was initially bound to loopback port 18080; later LAN binding was confirmed. Database ports remain unpublished. L7 request/SLO and ICMP RTT metrics are unavailable by design in this initial configuration; TCP connection visibility does not establish HTTP success. See [preliminary resources](results/preliminary-resources.md) for image digests and short preliminary combined measurements (not a causal benchmark).

## Integrated operation and experiments

See the [integration roadmap](integration-roadmap.md), [log pipeline monitoring](integration/log-pipeline-monitoring.md), [synthetic application results](demo/results), [CPU profiling](demo/profiling.md), and [scoped runtime enforcement](demo/enforcement.md). The three-operation run confirmed that both Tetragon and Falco events reached Loki during the test. Full notification-delivery timing, repeated controlled measurements, and restart/recovery acceptance remain outstanding.

## Separate-host validation — 2026-12-10

The integrated stack was deployed on a separate fresh Ubuntu 24.04 host. See [isolated deployment and evidence for the earlier two-operation demo](runtime-demo/isolated-public-lab.md) and [passive public HTTP observation](observation-page/http-monitoring.md). The operator confirmed the private runtime outcome charts, sanitized sensor events, Coroot dependencies and Nginx profiling under local activity, and the separate HTTP dashboard (including 404 responses). This is a functional milestone, not a completed quantitative benchmark or exhaustive security assessment. Controlled log rotation and full reboot recovery validation remain open.
