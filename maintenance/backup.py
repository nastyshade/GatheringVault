"""Validated PostgreSQL snapshots; old backups are retained on failure."""
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from job_state import now, daemon, run_command

DIRECTORY = Path("/backups")

def initial():
    try:
        stamp = float((DIRECTORY / "last-success").read_text().strip())
        files = list(DIRECTORY.glob("gatheringvault-auto-*.dump"))
        latest = max(files, key=lambda p: p.stat().st_mtime) if files else None
        return {"last_success": datetime.fromtimestamp(stamp, timezone.utc).isoformat(),
                "size_bytes": latest.stat().st_size if latest else None}
    except (OSError, ValueError):
        return {}

def next_run(state):
    if state.get("status") == "error" and state.get("finished_at"):
        return datetime.fromisoformat(state["finished_at"]) + timedelta(hours=1)
    if state.get("last_success"):
        return datetime.fromisoformat(state["last_success"]) + timedelta(days=1)
    return now()

def execute(state, publish):
    os.umask(0o077)
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    target = DIRECTORY / ("gatheringvault-auto-" + now().strftime("%Y%m%dT%H%M%SZ") + ".dump")
    temporary = target.with_suffix(".dump.partial")
    try:
        state["phase"] = "Sauvegarde de la base de données"
        run_command(["pg_dump", "-Fc", "--no-owner", "--no-acl", "-f", str(temporary)], state, publish)
        state["phase"] = "Vérification de la sauvegarde"
        with open(os.devnull, "w") as sink:
            run_command(["pg_restore", "--list", str(temporary)], state, publish, stdout=sink)
        temporary.replace(target)
        state["size_bytes"] = target.stat().st_size
        (DIRECTORY / "last-success").write_text(str(int(now().timestamp())))
        # Only our completed automatic snapshots, inside the backup directory.
        cutoff = (now() - timedelta(days=14)).timestamp()
        for old in DIRECTORY.glob("gatheringvault-auto-????????T??????Z.dump"):
            if old != target and old.is_file() and not old.is_symlink() and old.stat().st_mtime < cutoff:
                old.unlink()
    finally:
        temporary.unlink(missing_ok=True)

if __name__ == "__main__":
    if "--once" in sys.argv:
        # Same lock as the daemon, safe even if a manual invocation overlaps it.
        from job_state import request
        request("backup")
        print("Sauvegarde demandée au service backup.")
    else:
        daemon("backup", execute, next_run, initial())
