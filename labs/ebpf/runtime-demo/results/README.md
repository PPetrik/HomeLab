# Selective file access during a live policy change

**All 90 attempts by `reader` to open `protected.txt` were denied during enforcement.**
In those same 90 cycles, `sha256sum` verified the file 90 times and `reader` read a
different file 90 times. Removing the policy restored access on the first recovery
cycle. The experiment required no application restart.

[Run instructions](../README.md) · [Tested revision 1a16da8](https://github.com/PPetrik/HomeLab/tree/1a16da8b9fb0b7adf5297bcf7c175dbfbabe8b89/labs/ebpf/runtime-demo) · [Aggregate data](summary.json) · [Grafana print layout](../grafana-ebpf-print.json)

## What changed

Two clients sent requests through Nginx to the same Python backend. Inside that
container, both executables ran as UID 10001. The preview client requested a read
of each file using `reader`, a copy of `cat`. The verification client asked the
backend to run `sha256sum` on `protected.txt`. The backend and the verification
client each compared the digest with the expected SHA-256 value.

The [Tetragon policy](../../demo/deny-test-open.yaml) matched the executable path
of `reader` and the exact pathname of `protected.txt` passed to `openat`.
The [runner](../experiment.py) loaded the policy in monitor mode, switched it
to enforce mode and then removed it. Each measured phase ran for 90 cycles
at a target interval of two seconds, with three HTTP requests per cycle.

## Client observations

1. **Monitor.** All 270 responses were HTTP 200. Tetragon counted 90 matches
   for which it suppressed the override action and zero actual overrides.
2. **Enforce.** The 90 requests to `/api/protected` returned HTTP 403.
   All 90 requests to `/api/control` and all 90 to `/api/verify` returned HTTP 200.
   Tetragon recorded 90 new overrides.
3. **Recovery after removal.** All 270 responses were HTTP 200. The runner
   reported `"complete": true`. A subsequent check found an empty tracing policy
   list and no local `.run/owner.json` marker.

The three phases produced **810 requests, with 720 HTTP 200, 90 HTTP 403 and
zero HTTP 500 responses**. The local CSV contains 271 cycles because a preliminary
cycle checked all three operations before policy installation. Its three HTTP 200
responses are excluded from the measured totals, as are smoke tests, warm-up
traffic and health probes. The recorded run took 547.149 seconds including the
preliminary cycle and checks.

## How to read the evidence

- **Client CSV.** Each entry in `http_status_groups` in [summary.json](summary.json)
  gives the number of cycles with that combination of HTTP status codes. The
  [clients](../traffic.py) also checked the response bodies and digest during the run.
- **Tetragon.** The Grafana match count remained similar across monitor and
  enforce. The action counters distinguish them. The cumulative `monitor_override`
  stayed at 90 while `override` rose from 0 to 90.
- **Falco.** The [file rule](../../falco/homelab.yaml) observed the protected
  reader's `openat` result change from `SUCCESS` to `EACCES` and back to `SUCCESS`.
  The [backend](../app.py) translated the reader's permission error into HTTP 403.
  The rule excludes both control operations, whose outcomes come from the clients.
- **Loki and Grafana.** The runner queried the preceding two minutes at each
  check. It found 59 Tetragon matches and 59 Falco successes at the monitor check,
  59 Falco denials at the enforcement check and 59 Falco successes at recovery.
  These counts confirm recent event delivery. They cover only part of each phase
  and cannot establish lossless delivery. The dashboards use shorter, rolling
  30-second windows, so adjacent outcomes can overlap near a mode change.
- **Coroot.** The frontend map showed both clients calling Nginx and Nginx
  calling the backend. The file operations took place inside the backend and
  therefore share the same network path.

## Scope

This was one functional run on an x86-64 Linux host with kernel
`6.8.0-155-generic`, Docker 29.4.3, Compose 5.1.3, Tetragon 1.8.0, Falco 0.45.2
and Coroot 1.29.4. The [earlier two-operation deployment](../isolated-public-lab.md)
ran on a separate host. Its measurements are excluded here.

The rule applies host-wide wherever both paths match. This test covers the
specified `openat` call and synthetic files. It does not establish protection
against other access paths or a real vulnerability, measure performance overhead
or establish uninterrupted availability between probes.
