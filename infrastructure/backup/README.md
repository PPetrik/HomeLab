# Stage 0 — Backup and recovery foundation

## Objective
Prepare a recoverable baseline before installing experimental observability and runtime security agents. Distinguish observed results from planned procedures.

## Environment
- Intel N100, Ubuntu Server 24.04 LTS, approximately 12 GB RAM.
- 477 GiB local SSD, ext4 on LVM, no free LVM extents.
- Separate iSCSI volume for NVR recordings.
- MikroTik hAP be³ Media, ARM64, RouterOS 7.24.7 LTS.
- Independent USB ext4 storage for backup and router applications, approximately 116 GiB total / 106 GiB free at inventory.

## Design and deployment
Use Restic for encrypted, deduplicated incremental backups and rest-server on the router. Use RouterOS Apps with internal networking and confirm the application disk and persistent volume are on the intended USB device. Apply [rest-server.yaml](rest-server.yaml). Do not reformat existing storage. Provision a backend certificate and key in the persistent data directory and create a dedicated user interactively with the image's create_user helper. Use separate HTTP and repository encryption credentials. Keep an independent recovery kit.

Use private DNS (e.g. backup.example.test) and Nginx Proxy Manager with a trusted front-end certificate. Upstream scheme HTTPS, port 8000. Disable caching and configure:
```nginx
client_max_body_size 0;
proxy_request_buffering off;
proxy_buffering off;
proxy_read_timeout 300s;
proxy_send_timeout 300s;
```
Before using credentials through the proxy, configure upstream TLS verification with a trusted backend certificate and matching DNS SAN (proxy_ssl_verify, proxy_ssl_trusted_certificate, proxy_ssl_server_name and proxy_ssl_name). Keep direct access with the backend certificate as a recovery route independent of NPM. Do not expose the backup API publicly.

## Client environment

Use [.env.example](.env.example) as the template for /etc/restic/.env on the source host. Set owner root:root and permissions 0600. Install the public backend certificate separately at /etc/restic/server.crt. Use Bash-compatible shell quoting for passwords; load the trusted local file with `set -a; . /etc/restic/.env; set +a` in a root-owned backup script. Never commit the populated .env. Keep the passwords and certificate in an independent recovery kit; exclude the populated .env from the backup itself.

## Backup scope
Exclude /srv/media, /mnt (NVR archive), pseudo-filesystems, swap, disposable caches and reproducible image layers. Include application configurations, persistent volumes, deployment definitions and system recovery metadata. Use application-consistent database backups or briefly stop affected services before copying their data. Raw live database copies are not sufficient. A full disk image is a separate recovery option requiring adequately sized media.

## Baseline execution

The operator verified /etc/restic/.env is root-owned with mode 0600 and the existing snapshot is accessible without a password prompt. Inventory excluding media, NVR and Docker runtime was approximately 6.7 GiB, plus 819 MiB of Docker volumes and 208 MiB of boot files.

Run [backup-baseline.sh](backup-baseline.sh) as root during a planned short service interruption. Review the script first. The script is tailored to the documented host layout; adapt the system disk, boot mounts, exclusions and service control for other hosts. It stages a file-level root filesystem copy, boot/EFI, local volume contents and private recovery metadata into /var/lib/homelab-backup/staging. It stops stateful Docker applications for consistency, leaves the stateless MKTXP and node-exporter processes running, temporarily stops the Viseron recovery timer and restarts services before uploading. For this host's systemd-managed Viseron (auto-remove container), configure a service override with ExecStop reset then ExecStop=/usr/bin/docker stop -t 180 viseron and TimeoutStopSec=210. Collect the container exit code using docker wait before auto-removal; require a clean exit before staging. It refuses to overwrite existing staging. The encrypted snapshot is tagged pre-ebpf and system-baseline; an integrity check reads all repository data.

Restore to a separate empty directory and compare the restored staging tree with the original. Do not restore directly over the running OS. A complete recovery additionally needs bootloader/system installation, package and container recreation, volume restoration and application verification. This procedure does not capture a raw disk image or guarantee a consistent snapshot of every live OS process. Keep private metadata and staging directories off Git; the Docker inventories may contain secrets.

## Recurring backups

After validating the baseline and moving its retained staging/restore-test directories out of the fixed staging path, install backup-baseline.sh as /usr/local/sbin/homelab-backup (root:root, 0700) and [homelab-backup.cron](homelab-backup.cron) as /etc/cron.d/homelab-backup (root:root, 0644). Schedule Monday, Wednesday and Saturday at 03:30 local server time. Each invocation creates a logically complete snapshot with deduplicated incremental storage; Monday/Wednesday run repository metadata checks, Saturday verifies all data. Application downtime applies to each run. A successful scheduled run removes only its own staging tree; a failed run retains staging and blocks subsequent runs pending investigation. Logs are appended to /var/log/homelab-backup.log.

Target: retain at least two independently restorable logical snapshots, including the pre-ebpf baseline. Append-only server configuration deliberately prevents routine deletion/pruning; no automatic retention deletion is configured. Monitor capacity and use a separate authorized maintenance procedure for retention when required. Multiple snapshots in one repository do not protect against disk loss; an independent copy or second backup destination is needed for that.

## Evidence log (2026-12-05 UTC)
| Check | Result |
|---|---|
| Storage inventory | Observed |
| Router backup container | Running, reported |
| Direct HTTPS with explicit certificate trust | HTTP 401 observed |
| HTTPS through reverse proxy | HTTP 401 observed |
| Upstream certificate verification | Pending |
| Grafana persistence migration | Startup confirmed after ownership correction |
| Repository authentication and initialization | Successful, repository format 2 |
| Bootstrap backup, integrity check and isolated test restore | Passed, 2026-12-06 00:02 UTC |
| Protected client environment and capacity preflight | Passed |
| Full host backup and application recovery | Baseline snapshot saved; integrity and isolated file-level restore passed |
| Full recovery | Not yet verified |

### First baseline attempt (2026-12-06 UTC)

Docker events showed Viseron and MKTXP exited with status 137. The original script stopped on the MKTXP forced exit, automatically resumed previously stopped applications and did not upload a baseline snapshot. Staging contained only recovery metadata. The revised script leaves stateless exporters running and verifies the Viseron exit status, with a longer shutdown timeout. The revised procedure has not yet been validated.

### Second baseline attempt (2026-12-06 UTC)

After increasing the Viseron shutdown timeout and excluding stateless exporters from the shutdown sequence, Viseron exited with status 0 and all 12 Docker services returned to running status. The operator's SSH session was interrupted after the snapshot was saved. Subsequent verification showed one pre-ebpf baseline snapshot created at 00:49 UTC, staged root filesystem approximately 6.4 GiB, boot files 208 MiB, volume contents 821 MiB, and recovery metadata 244 KiB. A stale lock remaining after the SSH interruption was removed with ordinary restic unlock. The subsequent restic check --read-data verified 2 snapshots, 4 index files and all 184 packs in 29m04s, with no errors. Isolated restore succeeded: 167,988 files/directories (6.020 GiB) in 29m33s. The Grafana SQLite database SHA-256 matched between the staged and restored files. A checksum/metadata rsync dry-run reported only four missing special files under the fwupd GPG-agent runtime directory (S.gpg-agent, S.gpg-agent.browser, S.gpg-agent.extra, S.gpg-agent.ssh); these are transient IPC sockets, not persistent application data. No ordinary file differences were reported. Bare-metal boot and application runtime recovery remain untested. Do not repeat the shutdown/upload unnecessarily; verify the existing snapshot first.

### Bootstrap validation

A 26-byte synthetic test file was backed up in a snapshot tagged bootstrap-test. `restic check --read-data` read both packs and returned "no errors were found". Restoration to a separate temporary directory succeeded. Both original and restored files had SHA-256 `1d44f3dd86990c01e64d7fe43671c6649d9182b47cb4ee7c2be77913885ba4d2`; binary comparison reported RESTORE VERIFIED. This validates the basic round trip for the test file, not a complete system recovery.

HTTP 401 confirms reachability and expected unauthenticated behavior, not successful backup or recovery. Record versions, timestamps, sanitized outputs, exit codes and test-restore checksums as checks complete. Never publish credentials, private keys, raw inventories or household data.

## References
- [RouterOS Apps](https://help.mikrotik.com/docs/spaces/ROS/pages/343244823/Apps)
- [rest-server](https://github.com/restic/rest-server)
- [Restic repository setup](https://restic.readthedocs.io/en/v0.18.0/030_preparing_a_new_repo.html)
- [Grafana backup](https://grafana.com/docs/grafana/latest/administration/back-up-grafana/)
- [Grafana Docker installation](https://grafana.com/docs/grafana/latest/setup-grafana/installation/docker/)
