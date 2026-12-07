# Separate observation host — proposed architecture

The existing HomeLab stays private. A separate Ubuntu 24.04 host in a dedicated routed segment runs the synthetic application and its own telemetry stack. The public service only serves synthetic, non-sensitive content and records ordinary HTTP requests; no deliberate vulnerability, interactive shell, or real data access is provided. The enforcement demonstration and administration stay private. Do not publish Grafana, Coroot, agent APIs, database ports or the Docker daemon.

## Network design

- Dedicated physical port or VLAN/bridge with its own L3 subnet, separate from trusted LAN and excluded from LAN-management interface groups. No bridging to household networks.
- Stateful router input/forward rules default deny for this segment. Permit one trusted administrator's inbound SSH to the lab host (or use a dedicated management path); replies only. Deny lab-initiated access to home LAN, VPN, storage, router management and other internal networks. Apply equivalent IPv6 restrictions or keep IPv6 unconfigured in the lab segment. Ensure rules precede generic LAN accepts and FastTrack handling; review existing state and NAT before activation. Do not change global policy blindly.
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

Status: design only. Exact RouterOS rules require current sanitized interface/bridge, route, IPv4/IPv6 firewall and NAT inventory. No public exposure is assumed or authorized by this document.
