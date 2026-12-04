"""Scheduled and on-demand streaming catalogue refresh."""
import os
import re
import sys
from pathlib import Path
from datetime import datetime, timedelta
from .job_state import now, read, write, daemon, run_command

STATE = Path("/data/scryfall/maintenance.json")

def due(state, now, hour):
    return now.hour >= hour and state.get("last_success", "")[:10] != now.date().isoformat()

def next_run(state):
    current = now()
    if state.get("status") == "error" and state.get("finished_at"):
        return datetime.fromisoformat(state["finished_at"]) + timedelta(hours=1)
    hour = int(os.getenv("CATALOG_UPDATE_HOUR_UTC", "3"))
    scheduled = current.replace(hour=hour, minute=0, second=0, microsecond=0)
    if state.get("last_success", "")[:10] == current.date().isoformat():
        scheduled += timedelta(days=1)
    return scheduled

def execute(state, publish):
    def progress(line, state):
        if "Téléchargement" in line:
            state["phase"] = "Téléchargement du catalogue"
        elif "Import progressif" in line:
            state["phase"] = "Import et actualisation des prix"
        elif "informations Scryfall" in line:
            state["phase"] = "Récupération des informations Scryfall"
        match = re.search(r"([\d, ]+) impressions importées", line)
        if match:
            state["processed"] = int(re.sub(r"\D", "", match.group(1)))
    run_command([sys.executable, "-u", "scripts/import_scryfall.py"], state, publish, progress=progress)
    write(STATE, {"last_success": now().isoformat()})

if __name__ == "__main__":
    daemon("scryfall", execute, next_run, read(STATE))
