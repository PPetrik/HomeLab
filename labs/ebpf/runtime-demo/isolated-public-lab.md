# Separate observation host — proposed architecture

The existing HomeLab stays private. A separate Ubuntu 24.04 host in a dedicated routed segment runs the synthetic application and its own telemetry stack. The public service only serves synthetic, non-sensitive content and records ordinary HTTP requests; no deliberate vulnerability, interactive shell, or real data access is provided. The enforcement demonstration and administration stay private. Do not publish Grafana, Coroot, agent APIs, database ports or the Docker daemon.

## Network design

- Dedicated physical port or VLAN/bridge with its own L3 subnet, separate from trusted LAN and excluded from LAN-management interface groups. No bridging to household networks.
- Stateful router input/forward rules default deny for this segment. Permit inbound SSH from explicitly trusted management subnets to the lab host, with matching interface restrictions; replies only. Deny lab-initiated access to home LAN, VPN, storage, router management and other internal networks. Apply equivalent IPv6 restrictions or keep IPv6 unconfigured in the lab segment. Ensure rules precede generic LAN accepts and FastTrack handling; review existing state and NAT before activation. Do not change global policy blindly.
- Permit lab outbound DNS to chosen resolver, NTP to chosen time source, and necessary Cloudflare Tunnel connectivity on TCP/UDP 7844 per official destinations. Allow software updates/downloads only during designated maintenance or via an explicitly controlled egress policy. Deny all other outbound connections. No port forwarding, UPnP, or inbound WAN rule for the lab.
- Run a dedicated Cloudflare Tunnel connector on the lab host. Publish only the passive public HTTP frontend on a separate hostname; use a loopback-bound origin or private Docker network rather than a WAN listener. No private-network routes or tunnels to HomeLab; protect the tunnel credential locally and do not commit it.
- Keep the application's policy controls, synthetic enforcement UI and metrics private, with authenticated management. Store observations locally and export reviewed aggregate results manually; do not grant the lab access to home backup or telemetry endpoints.

## Acceptance before publication

1. Verify addressing/bridge separation; from the lab, trusted-network and router-management access are denied, including IPv6. Verify expected administrative access and permitted DNS/NTP/update traffic.
2. Deploy the safe synthetic frontend and telemetry locally. Verify all service bindings and ensure no administrative endpoints are available through the public hostname.
3. Enable tunnel only after isolation tests pass; verify public frontend HTTPS and absence of direct WAN origin exposure. Treat Cloudflare as an additional boundary, not a replacement for host and router isolation.
4. Monitor CPU, RAM, storage and request rates; keep finite retention, sanitized logs, and a documented emergency stop (disable public route/tunnel and disconnect lab segment). Never infer malicious intent just from bot traffic.
5. Record reproducible configuration and aggregate findings; no actual addresses, tokens, raw client identifiers or household data in public Git.

References: [Cloudflare Tunnel firewall requirements](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/), [RouterOS firewall filter](https://help.mikrotik.com/docs/spaces/ROS/pages/48660608/Filter), [Docker firewall considerations](https://docs.docker.com/engine/network/packet-filtering-firewalls/).

## Initial validation (2026-12-10)

- Dedicated routed physical segment configured; RouterOS separate ingress/egress chains default deny, IPv6 forwarding and router access blocked for the lab. SSH exceptions limited to trusted LAN and VPN interfaces/subnets.
- Cloudflare Tunnel connector restarted after egress allowlisting TCP/UDP 7844 to documented Cloudflare destinations: readiness HTTP 200, four ready connections. Temporary web egress disabled after installation; DNS and NTP exceptions retained.
- Ubuntu UFW enabled with default incoming deny and SSH exceptions for trusted management subnets. A single outbound HTTP readiness probe to the existing private Prometheus timed out at approximately 3 seconds; this establishes that particular negative connectivity test, not exhaustive isolation.
- Separate host: Ubuntu 24.04, x86-64, Intel Core i3-8100 (4 cores), 7.6 GiB RAM (7.0 GiB available), 101 GiB root filesystem free, kernel 6.8.0-155-generic, BTF available, cgroup v2, bpffs and tracefs mounted. BPF, BPF_SYSCALL, BPF_JIT, CGROUP_BPF, PERF_EVENTS, KPROBES, DEBUG_INFO_BTF enabled. Docker installed; no running containers at baseline. Docker version and passive sensor validation pending.
- No application publication verified. Keep all management and telemetry private. Additional isolation and local telemetry acceptance checks remain pending.


## Passive sensor bring-up

The operator deployed the existing Tetragon 1.8.0 and Falco 0.45.2 Compose templates. Tetragon displayed both execution and successful exit of the harmless marker `HomeLab-eBPF-observation`. The operator reported success; the event trace also showed the Falco log-filter command exiting successfully, although the actual Falco alert line and resource statistics were not included. Direct validation of the Falco alert, image digests and resource usage remain to be recorded. No enforcement policy was applied or public application deployed.

## Local log pipeline validation

Docker Engine 29.1.3 and Compose 2.40.3 (Ubuntu package) confirmed. Loki and Alloy deployed on the internal `ebpf-logs` network without published ports. Loki readiness returned `ready`; a LogQL query matched two synthetic validation lines at 01:24:37 and 01:25:23 UTC on 2026-12-10. Single Docker stats sample: Tetragon 123 MiB/0.00% CPU, Falco 47.21 MiB/0.52%, Loki 48.73 MiB/1.12%, Alloy 37.33 MiB/0.52%. Total 256.27 MiB container memory in this sample (not a controlled benchmark). All four containers were running; no published ports. Sensor file export, rotation, and sanitized event ingestion still require validation.

## Agent event delivery

The operator enabled the event Compose overrides, validated Alloy configuration, configured 15-minute logrotate checks for Falco, and confirmed three sanitized records from one benign marker: Tetragon process_exec and process_exit plus Falco NOTICE. All four containers were running without published ports. The logrotate dry run found the file below the threshold; actual rotation remains unverified. Temporary web egress is deliberately enabled during provisioning, to be disabled before any external application exposure. The separate private monitoring Compose is available in [isolated-monitoring](../isolated-monitoring); deployment/acceptance pending.

## Private monitoring acceptance

Prometheus 3.13.7 configuration validated with promtool; all five jobs (prometheus, tetragon, falco, loki, alloy) returned `up=1`. Grafana 13.4.0 started, and the operator confirmed SSH-forwarded access and both provisioned data sources in Explore. Both services remain on internal Docker networks. The initial attempted loopback port mapping did not produce a host listener; it was removed in favor of SSH forwarding to the current private Grafana container IP. No public admin endpoint. Two adapted dashboards use the provisioned datasource UIDs; import and panel validation pending. The initial interactive Compose validation command inside a heredoc ended before the startup command; running `docker compose up -d` separately resolved startup. No data volume was deleted.

The operator imported both private dashboards and confirmed the synthetic sensor events appeared in Grafana. Next, deploy the existing [private runtime demonstration](README.md) locally and verify the two benign operations independently. Do not publish this interactive demonstration through the Cloudflare Tunnel; any external observation page should be a separate static synthetic service with no access to telemetry, test operations or management endpoints.

## Private synthetic application baseline

The operator deployed the private browser demo and confirmed both buttons produced events in Grafana. The private app metrics network was added; six Prometheus jobs including `runtime-demo` returned `up=1`. Both operations returned `allowed`; single measured durations were 2.245 ms (control) and 2.380 ms (protected), not a comparative benchmark. Grafana Explore displayed the application metrics. The application outcome dashboard was added; its import and controlled policy correlation on the separate host remain pending. No application was published through the tunnel.

## Private browser policy experiment (2026-12-10)

Kernel BPF_KPROBE_OVERRIDE and FUNCTION_ERROR_INJECTION enabled. At 02:29:45 UTC, the operator loaded the existing synthetic policy in monitor mode: both control and protected HTTP requests returned 200, observed durations 2.210 and 2.184 ms, respectively. Tetragon reported NPOST=1, NENFORCE=0, NMONITOR=1. The operator subsequently confirmed the application outcome dashboard displayed HTTP 403 and Loki contained a Falco event with result=EACCES during enforcement. This validates the observable denied operation in the dedicated synthetic workload, not general filesystem protection or exploitation of a vulnerability. Exact enforcement counter, control response during enforcement and rollback response were not supplied; rollback acceptance still requires confirmation. The interactive demonstration stays private.

Rollback verified at 02:36:15 UTC: policy list empty and protected operation HTTP 200 (`allowed`, 2.147 ms). No enforcement remains configured. Coroot deployment is next, using a separate private UI and storage.

## Coroot verification

Operator confirmed Coroot displayed the frontend/backend dependencies and generated traffic. All five Coroot services running; ClickHouse and Prometheus healthy. One resource snapshot: host 2.0 GiB used, 5.6 GiB available of 7.6 GiB RAM, 95 GiB root filesystem available; Coroot node agent 384.2 MiB, cluster agent 28.58 MiB, UI 61.68 MiB, ClickHouse 154.2 MiB, separate Prometheus 30.43 MiB. This is a point sample, not overhead benchmark. Coroot UI is loopback-only. The independent [static observation page](../observation-page) was prepared for local validation; no public route or exposure confirmed.

## Static page local acceptance

At 03:09:09 UTC on 2026-12-10, the static page returned HTTP 200 at `/` and HTTP 404 at `/nonexistent`. Response security headers were present. Docker listed only loopback publication `127.0.0.1:18083->8080/tcp`; image digest `sha256:f0727776f9401cbf050049551a438f4a5343b007220b14c9432af54a0bb9a849` is pinned in the repository. Access log verification and actual runtime restrictions, negative connectivity, final egress policy, and Cloudflare route review remain pending. The submitted Compose logs came from the Coroot directory rather than the page project; no page log result was inferred. No public route verified.

## Final local pre-publication checks

The page access log confirmed two synthetic GET requests, status 200 (514 bytes) and 404 (146 bytes), with no client identifiers or URL strings in the access log. Container inspect confirmed UID/GID 101:101, privileged=false, readonly root filesystem, CapDrop ALL, and only the dedicated page network. Host sockets and Docker port listings showed the page, Coroot and private interactive demo bound only to loopback; Grafana, Prometheus, database and agent endpoints were not published. The operator disabled temporary web egress, restarted the tunnel and obtained readiness HTTP 200 with four connections. The private Prometheus probe again timed out at 3.002 seconds. These observations validate the specified checks, not exhaustive security assurance. Cloudflare route inventory and public static-page-only acceptance are pending; keep managed protections enabled and never expose the interactive demo or telemetry.

## Public static-page acceptance

The operator reported publication via Cloudflare Tunnel and supplied two origin log entries: GET 200 (514 bytes) at 03:16:50 UTC and GET 304 (0 bytes) at 03:17:03 UTC on 2026-12-10. An independent cloud browser loaded the expected static page successfully over HTTPS. No further endpoints were tested. The public hostname is intentionally omitted from this documentation; the experiment measures benign origin requests, not attacks or all edge traffic. The interactive demo and telemetry remain private by design. Cloudflare route inventory was not independently verified.

## Static CMS-style presentation

The public page was restyled as Field Notes, a clearly labeled static CMS-inspired mock with no dynamic CMS/PHP backend or version claims. The operator verified local HEAD HTTP 200 at 03:40:42 UTC, including `X-Demo-Stack: WordPress/PHP (simulated; static only)` and the existing content security headers. Independent cloud browser verified the updated HTML over HTTPS at approximately 03:48 UTC. The response header was verified at the origin only, not independently at the edge. No new public application functionality or changes to the isolation were introduced by the presentation update.
