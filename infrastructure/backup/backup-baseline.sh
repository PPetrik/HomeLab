#!/usr/bin/env bash
# Stage an application-consistent file-level baseline, then upload it to Restic.
# Run only during an approved maintenance window on the documented Docker host.
set -Eeuo pipefail
umask 077
MODE=${1:-baseline}
case "$MODE" in
  baseline) TAG=pre-ebpf; FULL_CHECK=1 ;;
  scheduled) TAG=scheduled; FULL_CHECK=0 ;;
  scheduled-full-check) TAG=scheduled; FULL_CHECK=1 ;;
  *) echo 'Usage: backup-baseline.sh [baseline|scheduled|scheduled-full-check]'; exit 2 ;;
esac
[[ $EUID -eq 0 ]] || { echo "Run as root"; exit 1; }
for cmd in rsync restic docker systemctl sfdisk vgcfgbackup; do command -v "$cmd" >/dev/null; done
ENV=/etc/restic/.env
[[ $(stat -c '%u:%a' "$ENV") == 0:600 ]] || { echo "Unsafe environment permissions"; exit 1; }
set -a
source "$ENV"
set +a
: "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD:?}" "${RESTIC_CACERT:?}"
restic snapshots >/dev/null
[[ $(docker info --format '{{.DockerRootDir}}') == /var/lib/docker ]] || { echo "Unexpected Docker root"; exit 1; }
[[ -b /dev/sda ]] || { echo "Expected system disk not found"; exit 1; }
mountpoint -q /boot && mountpoint -q /boot/efi || { echo 'Boot filesystem not mounted'; exit 1; }
BASE=/var/lib/homelab-backup
install -d -m 0700 "$BASE"
exec 9>"$BASE/lock"
flock -n 9 || { echo "Backup already running"; exit 1; }
STAGE="$BASE/staging"
[[ ! -e "$STAGE" ]] || { echo "Existing staging preserved; inspect it before retrying"; exit 1; }
install -d -m 0700 "$STAGE/rootfs" "$STAGE/metadata"
ROOTFS="$STAGE/rootfs"
META="$STAGE/metadata"
mapfile -t RUNNING < <(docker ps --format '{{.Names}}')
printf '%s\n' "${RUNNING[@]}" > "$META/running-containers.txt"
docker ps -a --no-trunc > "$META/docker-ps.txt"
mapfile -t IDS < <(docker ps -aq)
if (( ${#IDS[@]} )); then docker inspect "${IDS[@]}" > "$META/docker-containers.json"; fi
docker image ls --digests --no-trunc > "$META/docker-images.txt"
docker volume ls > "$META/docker-volumes.txt"
docker network ls > "$META/docker-networks.txt"
mapfile -t NETWORKS < <(docker network ls -q)
if (( ${#NETWORKS[@]} )); then docker network inspect "${NETWORKS[@]}" > "$META/docker-network-inspect.json"; fi
mapfile -t VOLUMES < <(docker volume ls -q)
if (( ${#VOLUMES[@]} )); then docker volume inspect "${VOLUMES[@]}" > "$META/docker-volume-inspect.json"; fi
dpkg-query -W -f='${Package}\t${Version}\n' > "$META/packages.tsv"
apt-mark showmanual > "$META/apt-manual.txt"
uname -a > "$META/kernel.txt"
lsblk -f > "$META/lsblk.txt"
blkid > "$META/blkid.txt"
findmnt --real > "$META/mounts.txt"
sfdisk --dump /dev/sda > "$META/system-disk.sfdisk"
vgcfgbackup -f "$META/vg-%s.conf"
if command -v efibootmgr >/dev/null; then efibootmgr -v > "$META/efi-boot.txt"; fi
timer_active=0
viseron_active=0
if systemctl is-active --quiet viseron-recover.timer; then timer_active=1; fi
if systemctl is-active --quiet viseron.service; then viseron_active=1; fi
STOPPED=()
resume() {
  local fail=0 c i
  for (( i=${#STOPPED[@]}-1; i>=0; i-- )); do
    c=${STOPPED[i]}
    if ! docker start "$c"; then fail=1; fi
  done
  if (( viseron_active )); then systemctl start viseron.service || fail=1; fi
  if (( timer_active )); then systemctl start viseron-recover.timer || fail=1; fi
  return "$fail"
}
cleanup() {
  local rc=$?
  trap - EXIT
  if ! resume; then echo "WARNING: service restart failed; inspect manually" >&2; rc=1; fi
  exit "$rc"
}
trap cleanup EXIT
trap 'echo "Backup failed at line $LINENO (status $?)" >&2' ERR
trap 'exit 130' INT
trap 'exit 143' TERM
if (( timer_active )); then systemctl stop viseron-recover.timer; fi
if (( viseron_active )); then
  # The systemd-owned container uses --rm, so collect exit status before removal.
  timeout 240 docker wait viseron > "$META/viseron-exit-code.txt" &
  waiter=$!
  systemctl stop viseron.service
  wait "$waiter"
  [[ $(cat "$META/viseron-exit-code.txt") == 0 ]] || { echo "Viseron did not exit cleanly; aborting"; exit 1; }
fi
for c in "${RUNNING[@]}"; do
  if [[ "$c" == viseron && $viseron_active == 1 ]]; then continue; fi
  # Stateless metric exporters do not own databases or application volumes.
  if [[ "$c" == mktxp || "$c" == node-exporter ]]; then continue; fi
  echo "Stopping $c"
  STOPPED+=("$c")
  docker stop -t 120 "$c"
  [[ $(docker inspect -f '{{.State.ExitCode}}' "$c") != 137 ]] || { echo "Forced stop detected: $c"; exit 1; }
done
# Copy the root filesystem without crossing mountpoints. Exclusions are rooted
# in the source tree, not shell-expanded. /boot and EFI are copied separately.
rsync -aHAXx --numeric-ids \
  --exclude='/proc/***' --exclude='/sys/***' --exclude='/dev/***' \
  --exclude='/run/***' --exclude='/tmp/***' --exclude='/var/tmp/***' \
  --exclude='/mnt/***' --exclude='/media/***' --exclude='/srv/media/***' \
  --exclude='/var/lib/docker/***' --exclude='/var/lib/containerd/***' \
  --exclude='/var/lib/homelab-backup/***' --exclude='/var/cache/***' \
  --exclude='/var/log/***' --exclude='/swap.img' --exclude='/etc/restic/.env' \
  --exclude='/home/*/restic-setup/server.key' --exclude='/home/*/.cache/***' \
  --exclude='/root/.cache/***' \
  / "$ROOTFS/"
install -d "$ROOTFS/boot/efi" "$ROOTFS/var/lib/docker/volumes"
rsync -aHAXx --numeric-ids /boot/ "$ROOTFS/boot/"
rsync -aHAXx --numeric-ids /boot/efi/ "$ROOTFS/boot/efi/"
# Preserve named/anonymous local volume contents, not Docker engine metadata.
for volume in "${VOLUMES[@]}"; do
  driver=$(docker volume inspect -f '{{.Driver}}' "$volume")
  opts=$(docker volume inspect -f '{{json .Options}}' "$volume")
  [[ "$opts" == null || "$opts" == "{}" ]] || { echo "Volume has special options: $volume"; exit 1; }
  src=$(docker volume inspect -f '{{.Mountpoint}}' "$volume")
  [[ "$driver" == local && "$src" == "/var/lib/docker/volumes/$volume/_data" ]] || { echo "Nonstandard volume: $volume; aborting"; exit 1; }
  dst="$ROOTFS/var/lib/docker/volumes/$volume/_data"
  install -d "$dst"
  rsync -aHAXx --numeric-ids "$src/" "$dst/"
done
# Restart the services before the potentially long network transfer.
if ! resume; then echo "Service restart failed; staging retained" >&2; exit 1; fi
STOPPED=()
timer_active=0
viseron_active=0
trap - EXIT INT TERM
docker ps --format '{{.Names}}'
du -sh "$STAGE"
restic backup "$STAGE" --tag "$TAG" --tag system-baseline
restic snapshots --tag "$TAG"
if (( FULL_CHECK )); then restic check --read-data; else restic check; fi
if [[ "$MODE" == baseline ]]; then
  echo "Backup and integrity check complete. Staging retained for restore validation."
else
  # Only remove the staging tree created by this successful invocation.
  # Failed runs preserve staging and block subsequent runs for investigation.
  rm -rf --one-file-system -- "$STAGE"
  echo "Scheduled backup and integrity check complete."
fi
