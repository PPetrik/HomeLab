# Profiling validation

Operator logs (2026-12-06 UTC) show two successive successful collection/upload cycles: 21 and 23 profiles respectively. Repeated Go heap profile warnings report an I/O error reading process memory. These warnings concern Go heap collection and do not demonstrate failure of the eBPF CPU profiler. Nginx is native code, not Go. Upload success alone does not verify ClickHouse query visibility for any particular application.

Use a separate, bounded synthetic CPU calculation to verify CPU profile collection. No ports, no host mounts, no network, no changes to existing services. The container is capped at 0.25 CPU and 128 MiB RAM. It exits automatically after 240 seconds. Keep Coroot's existing configuration unchanged.

```bash
sudo docker run -d --name ebpf-demo-profiler --network none --cpus=0.25 --memory=128m --pids-limit=64 python:3.12-slim python -u -c '
import time
t = time.monotonic() + 240
def calculate():
    return sum(i*i for i in range(100000))
while time.monotonic() < t:
    calculate()
print("profiling workload complete")
'
sudo docker image inspect python:3.12-slim --format '{{json .RepoDigests}}'
```

Observe the application in Coroot over the corresponding time range and look for CPU profiling data (native frames are acceptable; Python function-level symbolization is not assumed). Record profile presence, upload logs, image digest, and synthetic workload time range. Check the container exited normally using `docker logs ebpf-demo-profiler` and `docker inspect ebpf-demo-profiler --format '{{.State.ExitCode}}'`. Remove only this test container when finished (`docker rm ebpf-demo-profiler`). No raw profiles of household applications should be published.

## Observed result (2026-12-06)

Following a rerun, Coroot generated an Instance availability alert (`no instances available`) for the synthetic profiler application. The operator reached its historical application page via the alert and confirmed CPU activity in Profiling. The application was not displayed in the main application list at the time of inspection. This confirms profile visibility for the synthetic workload, but does not establish how inactive applications are filtered in every view. The timed workload is expected to exit; the alert is not a security incident. Exact run interval, normal exit code and image digest were not supplied. No raw profile or internal project URL is published.
