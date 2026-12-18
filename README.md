# HomeLab

Applications and configurations for learning and testing in a home lab.

## [eBPF runtime observability lab](labs/ebpf/README.md)

Can one program still verify a file when another loses read access?
The [selective access experiment](labs/ebpf/runtime-demo/README.md) uses Tetragon,
Falco and Coroot to follow two clients through a policy change and recovery.
See the [measured results](labs/ebpf/runtime-demo/results/README.md) and the
[print layout for Grafana](labs/ebpf/runtime-demo/grafana-ebpf-print.json).
