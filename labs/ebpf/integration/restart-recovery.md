# Restart and recovery

The initial experimental Compose definitions deliberately used `restart: "no"`. After the host was shut down, the operator reported Tetragon, Falco, Loki and Alloy unavailable in Grafana. The persistent lab definitions now use `restart: unless-stopped` for Tetragon, Falco, Loki, Alloy and the five Coroot services. The synthetic workloads remain manually managed. Docker must be enabled at boot. Apply only to existing lab Compose projects; do not delete volumes or recreate existing household Prometheus/Grafana.

After validation, use `docker compose up -d` in each lab directory. Confirm all containers running, restart policies, Prometheus seven targets up, Loki event ingestion, Coroot UI and no temporary enforcement policy loaded. Compose startup dependencies are not a guarantee of readiness after daemon restart; verify the complete pipeline after a controlled later reboot. Manually stopped containers with `unless-stopped` will remain stopped, so backups and planned maintenance must explicitly resume them.

Status: configuration updated in Git; local recovery and reboot acceptance pending.
