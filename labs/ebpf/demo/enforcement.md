# Runtime enforcement experiment

Goal: distinguish observing a harmless operation from denying it using a Tetragon policy. No actual vulnerability or exploitation is used. Only synthetic files in `/tmp/homelab-ebpf-policy-demo/` are in scope; no production paths or credentials. The negative control is a second synthetic file. The policy will be loaded in monitor mode first and will not be switched to enforcement until the filter and rollback command are verified. This demonstrates a single explicitly scoped operation, not comprehensive filesystem protection.

## Preflight

```bash
grep -E '^CONFIG_(BPF_KPROBE_OVERRIDE|FUNCTION_ERROR_INJECTION|BPF_SYSCALL|DEBUG_INFO_BTF)=' /boot/config-$(uname -r)
sudo docker exec tetragon tetra tracingpolicy list
sudo docker exec tetragon tetra tracingpolicy add --help
sudo docker exec tetragon tetra tracingpolicy set-mode --help
```

Confirm the running version supports monitor/enforce modes and a kernel configuration appropriate for the planned return-value override. Do not modify kernel security settings or proceed if the prerequisites are absent. Establish normal reads of both synthetic files before loading the policy. Record exact exit codes and the Tetragon event/policy evidence after each phase, including after rollback. Keep existing service availability checks intact.

References: [enforcement modes](https://tetragon.io/docs/concepts/tracing-policy/mode/), [enforcement semantics](https://tetragon.io/docs/concepts/enforcement/), [selectors and Override](https://tetragon.io/docs/concepts/tracing-policy/selectors/).

## Monitor phase

Preflight confirmed all four kernel options enabled, no existing tracing policies, and the running CLI supports `add --mode monitor` and `set-mode <name> <mode>`. The policy `deny-test-open.yaml` matches exclusively a dedicated test executable (copy of cat) and the exact absolute path of a synthetic file. It defaults to monitor; it does not comprehensively enforce filesystem access. The return-value action is EACCES (-13) and is suppressed in monitor mode.

Create a fresh owner-only directory (stop if it already exists), copy `/usr/bin/cat` as `reader`, and create synthetic `protected.txt` and `control.txt`. Verify both reads return zero. Copy policy YAML into the Tetragon container with `docker cp`, then `docker exec tetragon tetra tracingpolicy add --mode monitor /tmp/deny-test-open.yaml`. Confirm policy enabled in monitoring mode; read control and protected files, both should succeed. Inspect dedicated policy events and ensure only the protected read matched. Do not enable enforcement until this succeeds. Rollback: `docker exec tetragon tetra tracingpolicy delete homelab-test-file-open`.

## Monitor result (2026-12-06)

Both baseline and monitor-mode reads returned exit code 0. Policy list initially showed mode `monitor`, NPOST=0, NENFORCE=0, NMONITOR=0. After the two synthetic reads, NPOST=1, NENFORCE=0, NMONITOR=1. One event at 21:13:13 UTC matched the dedicated reader and protected file, with function `__x64_sys_openat`, policy `homelab-test-file-open`, action `KPROBE_ACTION_OVERRIDE`; neither the control read nor the earlier unrelated reader produced a policy event. Action describes the policy, not proof of execution; NENFORCE=0 and successful read establish monitor semantics. Re-adding the existing policy returned a duplicate-key error, as expected. Operator deleted the policy successfully. No private identifiers or raw events published.

Status: monitor verified; enforcement and rollback result pending.
