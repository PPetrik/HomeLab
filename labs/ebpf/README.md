# eBPF runtime observability lab

## Objective
Evaluate three complementary tools on an existing Ubuntu Docker host: Tetragon (process-level runtime observability), Falco (runtime detection), Coroot (application performance and service dependency observability). Start in passive observation mode; do not change enforcement, kernel security settings, or existing workloads. Use benign synthetic activity and local service health checks.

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

Tetragon was started and the operator observed process execution and exit events. A benign test command `/usr/bin/echo HomeLab-eBPF-observation` produced both process and exit events, exit status 0. Routine system activity and application health-check processes were also visible. Raw household telemetry is intentionally omitted. Image digest, collection-loss metrics and controlled 15-minute CPU/memory measurement remain pending.

## Falco detection

The [Compose configuration](falco/compose.yaml) uses the modern eBPF driver with explicitly selected capabilities, no published ports and no enforcement actions. A [local validation rule](falco/homelab.yaml) matches only the benign echo marker and outputs the process name, not raw arguments. Stop Tetragon after recording its observation window, start Falco, execute the same marker, and verify a NOTICE event. Record the image digest, resource consumption and startup status. Deployment pending.
