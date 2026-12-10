# Passive origin HTTP telemetry

Separate dashboard: [grafana-public-http.json](../isolated-monitoring/grafana-public-http.json).
The runtime application dashboard counts only synthetic backend API operations; page views and health checks do not increment it. On the isolated host, Coroot node-agent repeatedly collected and uploaded 13–16 profiles per minute during a quiet interval. The Nginx master/workers showed zero whole seconds of accumulated CPU time. After bounded local requests, the user confirmed Nginx profiling appeared. This is a functional observation, not a profiling accuracy benchmark.

## Collection design

The static origin records only timestamp, HTTP status, method, request duration and body bytes. Do not collect IP addresses, paths, query strings, headers or bodies. Keep the existing stdout logging with Docker size rotation. Add a dedicated file containing the same minimal access entries. Do not expose the Docker socket, create additional network connections or publish any monitoring endpoint.

1. Create the private directory on the isolated host:

```sh
sudo install -d -m 0750 -o 101 -g 101 /var/lib/ebpf-lab/events/public-http
```

2. In the page Compose service, add this volume alongside the existing config and HTML volumes:

```yaml
      - /var/lib/ebpf-lab/events/public-http:/http-events:rw
```

In the Nginx HTTP block, keep stdout and add:

```nginx
    access_log /http-events/access.jsonl minimal;
```

Validate before recreating the page service: `sudo docker compose run --rm --no-deps -T --entrypoint nginx page -t`. Keep a copy of both existing config files for rollback. Recreate with `sudo docker compose up -d --no-deps page`. Do not change the loopback port, network or container privileges.

3. In the existing Alloy Compose override add a read-only volume (do not replace its other mounts):

```yaml
      - /var/lib/ebpf-lab/events/public-http:/http-events:ro
```

Append these components to the active Alloy config, preserving the existing runtime collection:

```alloy
loki.source.file "public_http" {
  targets = [{"__path__" = "/http-events/access.jsonl", "source" = "public-http"}]
  forward_to = [loki.process.public_http.receiver]
  file_match {
    enabled = true
    sync_period = "5s"
  }
}

loki.process "public_http" {
  stage.json {
    expressions = {event_time = "time"}
    drop_malformed = true
  }
  stage.timestamp {
    source = "event_time"
    format = "RFC3339"
  }
  stage.drop {
    older_than = "30m"
    drop_counter_reason = "stale_event"
  }
  forward_to = [loki.write.local.receiver]
}
```

Validate with `sudo docker compose run --rm --no-deps -T --entrypoint /bin/alloy alloy validate /etc/alloy/config.alloy` in the logs directory. Recreate Alloy (not Loki) with `sudo docker compose up -d --no-deps --force-recreate alloy`. Its positions volume must remain intact.

4. Rotate the dedicated file with logrotate; use rename and USR1 to reopen, not copytruncate. Store this as /etc/logrotate.d/ebpf-public-http:

```
/var/lib/ebpf-lab/events/public-http/access.jsonl {
    size 5M
    rotate 3
    missingok
    notifempty
    su 101 101
    create 0640 101 101
    postrotate
        /usr/bin/docker kill --signal=USR1 ebpf-observation-page-page-1 >/dev/null
    endscript
}
```

Check with `sudo logrotate -d /etc/logrotate.d/ebpf-public-http`. Schedule regular checks every 15 minutes via a root cron entry: `*/15 * * * * root /usr/sbin/logrotate /etc/logrotate.d/ebpf-public-http`. Rotation is a periodic threshold, not a hard disk quota; confirm successful reopen on a controlled rotation before relying on unattended operation. Watch disk space. Remove the dedicated log and mount changes if rotation fails. Docker stdout remains independently rotated. Verify Alloy resumes reading the new file; interrupted collection/rotation may lose entries.

5. Generate ten benign GET requests to the local static origin (127.0.0.1:18083), then check Loki Explore `{source="public-http"}`. Import the dashboard with existing Loki datasource UID homelab-loki. Check the prior 15 minutes. Confirm that Tetragon/Falco streams and their health dashboards remain available. Do not mistake empty windows for a failed collector without checking the source.

## Interpretation

The dashboard presents origin request count, HTTP status, mean and p95 origin request time, and response body bytes in rolling five-minute windows. Cloudflare may serve cached responses or block requests before the origin, so this is not comprehensive Internet traffic. Local validation contributes to the counts. HTTP errors alone do not establish malicious behavior. No exploit traffic is required. Functional deployment verified on 2026-12-10: the operator confirmed the dashboard reflects requests to the static resource, including HTTP 404 responses. Exact request counts, latency values and controlled rotation verification have not been recorded; rotation/restart acceptance remains pending.

References: [NGINX log reopening](https://nginx.org/en/docs/control.html#logs), [Loki metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).
