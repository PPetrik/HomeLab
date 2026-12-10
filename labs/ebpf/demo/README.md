# Controlled application observability experiment

Purpose: demonstrate a normal two-service TCP dependency in Coroot and correlate a benign process marker with Tetragon and Falco event visibility. No vulnerability or attack traffic is used. The synthetic frontend is bound to host loopback only; the backend is not published. Both are independent of existing home services.

## Deploy

Download compose.yaml and frontend.conf from the same Git revision to a dedicated directory. Run `docker compose config --quiet`, `docker compose pull`, and `docker compose up -d`. Record the resolved nginx image digest (`docker image inspect nginx:stable-alpine --format '{{json .RepoDigests}}'`); the tag is mutable and the recorded digest is required for exact replay.

## Baseline

Run from the Docker host:

```bash
date -u -Iseconds
curl -fsS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:18081/
for i in $(seq 1 60); do
  printf '%s,' "$(date -u -Iseconds)"
  curl -sS --max-time 5 -o /dev/null -w '%{http_code},%{time_total}\n' http://127.0.0.1:18081/
  sleep 2
done | tee baseline.csv
```

This is a bounded, low-rate normal workload, not a load benchmark. Each line is UTC timestamp, HTTP status and elapsed seconds. Record the count, HTTP success count, median and p95 after the run. In Coroot select the time window and inspect the frontend-to-backend dependency. L7 tracing was disabled in the lab, so HTTP status and latency ground truth are curl measurements, not Coroot HTTP metrics.

Generate the existing approved benign observation marker once, recording its UTC timestamp. Check Tetragon and Falco summaries in Grafana. Record actual alert delivery and recovery if configured. Temporal concurrence is not evidence of application causation.

Later compare with a planned graceful stop/start of the dedicated backend, not any existing service. Results must distinguish expected planned downtime from a security incident. Publish only synthetic logs/measurements, image digests and redacted screenshots. Stop the demo with `docker compose down` when finished.

Status: proposed; deployment and results not yet verified.
