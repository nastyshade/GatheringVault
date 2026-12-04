"""Shared, atomic maintenance status and request queue (no Docker socket)."""
import json
import os
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(os.getenv("MAINTENANCE_CONTROL", "/maintenance-control"))
HEARTBEAT_INTERVAL = 20
UNAVAILABLE_AFTER = 60

def now():
    return datetime.now(timezone.utc)

def read(path):
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}

def write(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(state))
    temporary.replace(path)

def status_path(job):
    return ROOT / (job + ".json")

def request_path(job):
    return ROOT / (job + ".request")

def status(job):
    state = read(status_path(job))
    try:
        stale = (now() - datetime.fromisoformat(state["heartbeat"])).total_seconds() > UNAVAILABLE_AFTER
    except (KeyError, ValueError, TypeError):
        stale = True
    return {**state, "queued": request_path(job).exists(), "unavailable": stale}

def request(job):
    ROOT.mkdir(parents=True, exist_ok=True)
    current = status(job)
    if current.get("status") == "running" and not current["unavailable"]:
        return False
    try:
        with request_path(job).open("x") as stream:
            stream.write(now().isoformat())
        return True
    except FileExistsError:
        return False

def run_command(command, state, publish, timeout=21600, progress=None, stdout=None):
    """Keep a heartbeat even while a child produces no output; bounded timeout."""
    with subprocess.Popen(command, stdout=stdout or subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, bufsize=1) as child:
        def output():
            for line in child.stdout:
                print(line.rstrip(), flush=True)
                if progress:
                    progress(line.strip(), state)
        reader = None
        if stdout is None:
            reader = threading.Thread(target=output, daemon=True)
            reader.start()
        started = time.monotonic()
        while child.poll() is None:
            if time.monotonic() - started > timeout:
                child.kill()
                child.wait()
                raise RuntimeError("Délai maximal dépassé ; consultez les journaux du service.")
            publish()
            time.sleep(2)
        if reader:
            reader.join(timeout=5)
        if child.returncode:
            raise RuntimeError("Le service a échoué (code %s). Consultez ses journaux Docker." % child.returncode)

def publisher(job, state, heartbeat_interval=HEARTBEAT_INTERVAL, clock=time.monotonic):
    """Publish useful changes immediately and otherwise refresh only the heartbeat."""
    previous = None
    last_write = None

    def publish():
        nonlocal previous, last_write
        current = json.dumps(
            {key: value for key, value in state.items() if key != "heartbeat"},
            sort_keys=True,
            separators=(",", ":"),
        )
        instant = clock()
        if (
            current == previous
            and last_write is not None
            and instant - last_write < heartbeat_interval
        ):
            return False
        state["heartbeat"] = now().isoformat()
        write(status_path(job), state)
        previous = current
        last_write = instant
        return True

    return publish

def daemon(job, execute, next_run, initial=None):
    # A single owner prevents overlapping automatic/manual runs, even with replicas.
    import fcntl
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / (job + ".lock")).open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = {**(initial or {}), **read(status_path(job))}
        if state.get("status") == "running":
            state.update(status="error", last_error="Exécution interrompue par un redémarrage.")
        publish = publisher(job, state)
        while True:
            scheduled = next_run(state)
            state["next_run"] = scheduled.isoformat()
            publish()
            if request_path(job).exists() or now() >= scheduled:
                # Keep marker throughout execution to coalesce repeat clicks.
                state.update(status="running", started_at=now().isoformat(),
                             phase="Démarrage", processed=0, last_error=None)
                publish()
                try:
                    execute(state, publish)
                    state.update(status="success", last_success=now().isoformat(), phase="Terminé")
                except Exception as error:
                    print("Maintenance:", repr(error), flush=True)
                    state.update(status="error", last_error=str(error), phase="Échec")
                state["finished_at"] = now().isoformat()
                request_path(job).unlink(missing_ok=True)
                publish()
            time.sleep(5)
