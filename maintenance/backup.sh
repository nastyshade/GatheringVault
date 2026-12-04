#!/bin/sh
set -eu
umask 077
mkdir -p /backups
# Only this service's completed snapshots are rotated, after a successful new dump.
backup() {
    stamp=$(date -u +%Y%m%dT%H%M%SZ)
    target="/backups/gatheringvault-auto-$stamp.dump"
    temporary="$target.partial"
    if pg_dump -Fc --no-owner --no-acl -f "$temporary" && pg_restore --list "$temporary" >/dev/null; then
        mv "$temporary" "$target"
        date -u +%s > /backups/last-success
        echo "Sauvegarde terminée : $target"
        find /backups -maxdepth 1 -type f -name 'gatheringvault-auto-????????T??????Z.dump' -mtime +14 -delete
        return 0
    fi
    rm -f "$temporary"
    echo "ÉCHEC sauvegarde : les sauvegardes précédentes sont conservées" >&2
    return 1
}
if [ "${1:-}" = "--once" ]; then backup; exit; fi
while true; do
    last=$(cat /backups/last-success 2>/dev/null || echo 0)
    case "$last" in *[!0-9]*|'') last=0;; esac
    now=$(date -u +%s)
    if [ "$((now - last))" -ge 86400 ]; then backup || true; fi
    sleep 3600
done
