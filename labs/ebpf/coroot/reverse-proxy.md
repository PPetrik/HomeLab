# Coroot reverse proxy

The default binding remains loopback for reproducibility and privacy. Set `COROOT_BIND_IP` in a local Compose `.env` file to a trusted LAN address for a reverse proxy. Do not publish the local `.env`, actual addresses, or credentials. Ensure Coroot's admin password has been set and anonymous access is disabled before changing the bind address.

Recreate only the `coroot` service using `docker compose up -d --no-deps coroot` after validating the candidate with `docker compose config --quiet`. Existing named volumes preserve Coroot state; Prometheus, ClickHouse and agents are not recreated. Configure Nginx Proxy Manager to forward the private DNS hostname over HTTP to the selected LAN IP, port 18080; select trusted TLS certificate, Force SSL, and WebSocket support. Do not forward the service from the Internet; restrict access to the trusted LAN/VPN and apply appropriate firewall policy (Docker port publishing must be considered). Other service ports remain unexposed. Verify login over HTTPS from an authorized client. Configure the notification base URL to the HTTPS name if used. See [Coroot authentication](https://docs.coroot.com/configuration/authentication/).

Rollback: remove the `COROOT_BIND_IP` assignment from the local `.env` and recreate only Coroot; the default returns to loopback.

Status: proposed, user-side deployment pending.

Operator confirmed the Coroot container was rebuilt and reverse-proxy configuration completed (2026-12-06). Authentication and access restrictions have not been independently checked.
