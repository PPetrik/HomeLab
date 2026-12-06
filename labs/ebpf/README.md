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

Status: preflight pending. No agent has been deployed or tested.
