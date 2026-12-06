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

Status: preflight pending.
