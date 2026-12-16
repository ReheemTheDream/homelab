#!/usr/bin/env python3
"""server1 habitat: turns the services on your home server into virtual pets.

This small web server does two things:
  1. Every few seconds it checks your services (Docker containers and
     systemd units) and the machine itself (CPU, memory, disk, temperature).
  2. It serves the habitat page (index.html) and a JSON status API at
     /api/status that the page reads.

It uses only the Python standard library, so there is nothing to install.
It only ever *reads* from Docker (GET requests on the Docker socket); it
never starts, stops or changes anything.

Run it:            python3 server.py
Quick check only:  python3 server.py --check
"""
import http.client
import json
import random
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "config.json").read_text())
HOST = os.environ.get("HABITAT_HOST", CFG.get("host", "127.0.0.1"))
PORT = int(os.environ.get("HABITAT_PORT", CFG.get("port", 8099)))
SOCK = os.environ.get("DOCKER_SOCK", CFG.get("docker_socket", "/var/run/docker.sock"))
STATE_PATH = Path(os.environ.get("HABITAT_STATE", HERE / "state.json"))
POLL = max(2, int(CFG.get("poll_seconds", 5)))
EVOLVE = CFG.get("evolve_days", [1, 7, 30])  # hatch, scout, guardian
STAGES = ["Egg", "Hatchling", "Scout", "Guardian"]
MAX_EVENTS = 40
SPEED = float(os.environ.get("HABITAT_SPEED", "1"))  # >1 only for testing growth

# Friendships: how many days two monsters need to run side by side to become best friends.
BEST_FRIEND_DAYS = float(CFG.get("best_friend_days", 10))
BOND_LEVELS = [(0, "Stranger"), (15, "Buddy"), (40, "Friend"), (75, "Best friend")]
# New services: give any new container (or Compose project) an egg once it has run this long.
AUTO_ADOPT = bool(CFG.get("auto_adopt", True))
ADOPT_AFTER = float(CFG.get("adopt_after_minutes", 10)) * 60
IGNORE = [x.lower() for x in CFG.get("ignore", [])]

# The five body shapes, their default colours and the word parts used to name new monsters.
SPECIES = {
    "fox":    {"type": "Fire",     "a": "#ff7b2e", "b": "#ffe3b0", "c": "#ffd23f", "words": ["kit", "fang", "blaze"]},
    "bird":   {"type": "Flying",   "a": "#2fa8e6", "b": "#eaf7ff", "c": "#ffb703", "words": ["ling", "wing", "hawk"]},
    "mole":   {"type": "Ground",   "a": "#9c6b46", "b": "#f3dcc2", "c": "#e63946", "words": ["pup", "dig", "vault"]},
    "wisp":   {"type": "Electric", "a": "#45dcc0", "b": "#fff6a8", "c": "#7af7ff", "words": ["spark", "wisp", "wraith"]},
    "turtle": {"type": "Water",    "a": "#6fbf6a", "b": "#ffd98a", "c": "#3be1ff", "words": ["bit", "shell", "fort"]},
}
EXTRA_PALETTES = {"hedgehog": {"a": "#4f6280", "b": "#f0d8b4", "c": "#4be38a"},
                  "squirrel": {"a": "#9a8fd6", "b": "#f5f1ff", "c": "#ffc94a"},
                  "mystery": {"a": "#8c86a3", "b": "#ece8f4", "c": "#c9b6ff"}}
# Each kind of service gets its own species, designed around what that service does.
# A new service that matches none of these gets a mystery egg that waits for a design.
CATALOG_VERSION = 1
CATALOG = [
    {"species": "hedgehog", "keywords": ["adguard", "pihole", "pi-hole", "blocky"],
     "name": "Quillguard", "forms": ["Quilbit", "Quillguard", "Bastionhog"], "type": "Steel",
     "a": "#4f6280", "b": "#f0d8b4", "c": "#4be38a"},
    {"species": "squirrel", "keywords": ["restic", "backblaze", "backup", "kopia", "borg", "duplicati"],
     "name": "Stashtail", "forms": ["Stashling", "Stashtail", "Nimbuhoard"], "type": "Cloud",
     "a": "#9a8fd6", "b": "#f5f1ff", "c": "#ffc94a"},
]
DRAWN = set(SPECIES) | {c["species"] for c in CATALOG}  # body shapes the page knows how to draw


def species_for(*texts):
    blob = " ".join(str(t).lower() for t in texts if t)
    for entry in CATALOG:
        if any(k in blob for k in entry["keywords"]):
            return entry
    return None


# What two parents' types combine into.
TYPE_MIX = {
    frozenset({"Fire", "Water"}): "Steam", frozenset({"Fire", "Ground"}): "Magma",
    frozenset({"Fire", "Electric"}): "Plasma", frozenset({"Fire", "Flying"}): "Solar",
    frozenset({"Water", "Ground"}): "Swamp", frozenset({"Water", "Electric"}): "Storm",
    frozenset({"Water", "Flying"}): "Mist", frozenset({"Ground", "Electric"}): "Magnet",
    frozenset({"Ground", "Flying"}): "Dust", frozenset({"Electric", "Flying"}): "Thunder",
}


# ---------------------------------------------------------------- Docker ---
class DockerConn(http.client.HTTPConnection):
    """An HTTP connection that talks to Docker over its Unix socket."""

    def __init__(self, sock_path):
        super().__init__("localhost", timeout=5)
        self.sock_path = sock_path

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(5)
        s.connect(self.sock_path)
        self.sock = s


def docker_get(path):
    conn = DockerConn(SOCK)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read()
        if resp.status != 200:
            raise OSError(f"Docker answered {resp.status} for {path}")
        return json.loads(body)
    finally:
        conn.close()


def parse_docker_time(value):
    if not value or value.startswith("0001-"):
        return None
    value = re.sub(r"\.\d+", "", value).replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(value).timestamp()
    except ValueError:
        return None


def read_docker():
    """Return every container (running or not) with its state."""
    out = []
    for c in docker_get("/containers/json?all=1"):
        name = (c.get("Names") or ["/unknown"])[0].lstrip("/")
        status = c.get("Status", "")
        item = {
            "name": name,
            "state": c.get("State", "unknown"),
            "status": status,
            "healthy": "(unhealthy)" not in status,
            "started": None,
            "project": (c.get("Labels") or {}).get("com.docker.compose.project", ""),
        }
        if item["state"] == "running" and re.fullmatch(r"[0-9a-f]+", c.get("Id", "")):
            try:
                st = docker_get(f"/containers/{c['Id']}/json").get("State", {})
                item["started"] = parse_docker_time(st.get("StartedAt"))
            except Exception:
                pass
        out.append(item)
    return out


def friendly_docker_error(err):
    if isinstance(err, PermissionError):
        return ("Permission denied on the Docker socket. The habitat service "
                "needs to be in the docker group (the installer sets this up).")
    if isinstance(err, FileNotFoundError):
        return f"No Docker socket at {SOCK}. Is Docker running?"
    if isinstance(err, ConnectionRefusedError):
        return "Docker refused the connection. Is the Docker service running?"
    return f"Couldn't read Docker: {err}"


# --------------------------------------------------------------- systemd ---
def uptime_seconds():
    with open("/proc/uptime") as f:
        return float(f.read().split()[0])


def read_unit(unit):
    """Check a systemd unit such as tailscaled.service or ssh.socket."""
    kv = {}
    try:
        r = subprocess.run(
            ["systemctl", "show", unit, "-p", "LoadState", "-p", "ActiveState",
             "-p", "ActiveEnterTimestampMonotonic"],
            capture_output=True, text=True, timeout=5)
        kv = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    except Exception:
        pass
    active = kv.get("ActiveState", "unknown")
    started = None
    mono = kv.get("ActiveEnterTimestampMonotonic", "0") or "0"
    if active == "active" and mono.isdigit() and int(mono) > 0:
        started = time.time() - uptime_seconds() + int(mono) / 1e6
    return {
        "name": unit,
        "state": "running" if active == "active" else active,
        "status": active,
        "healthy": True,
        "started": started,
        "found": kv.get("LoadState", "unknown") != "not-found",
    }


def read_props(unit, props):
    try:
        r = subprocess.run(["systemctl", "show", unit] + [x for p in props for x in ("-p", p)],
                           capture_output=True, text=True, timeout=5)
        return dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    except Exception:
        return {}


BACKUP_WORDS = ["restic", "backblaze", "backup", "kopia", "borg", "duplicati"]
# Timers that come with Ubuntu itself and only back up system bookkeeping, not your data.
SYSTEM_TIMERS = ["dpkg-db-backup", "apt-", "logrotate", "man-db", "fstrim", "e2scrub", "motd-news"]


def find_backup_timers():
    """Backup jobs scheduled by systemd timers (restic and friends), with the service each one runs."""
    try:
        r = subprocess.run(["systemctl", "list-units", "--all", "--type=timer", "--plain",
                            "--no-legend", "--no-pager"], capture_output=True, text=True, timeout=5)
    except Exception:
        return []
    found = []
    for line in r.stdout.splitlines():
        parts = line.split()
        unit = parts[0] if parts else ""
        if any(unit.lower().startswith(x) for x in SYSTEM_TIMERS):
            continue
        if unit.endswith(".timer") and any(w in unit.lower() for w in BACKUP_WORDS):
            props = read_props(unit, ["Unit"])
            service = props.get("Unit") or unit[:-6] + ".service"
            found.append((unit, service))
    return found


def backup_label(timer, service):
    props = read_props(service, ["ExecStart", "Description", "EnvironmentFiles", "Environment"])
    timer_desc = read_props(timer, ["Description"]).get("Description", "")
    text = " ".join([timer, service, timer_desc, *props.values()]).lower()
    if "backblaze" in text or re.search(r"\bb2\b", text):
        return "Backblaze backup"
    if "restic" in text:
        return "Restic backup"
    return "Backup"


def ago(seconds):
    seconds = max(0, seconds)
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} min ago"
    if seconds < 86400 * 2:
        return f"{round(seconds / 3600)} h ago"
    return f"{round(seconds / 86400)} days ago"


def backup_check(mon, state, status, note, now):
    """For a backup monster: is a backup running, did the last one work, is it overdue?

    Reads the backup's systemd service (the one the timer starts). Results are kept in
    state.json, so the last good backup is remembered across reboots.
    """
    svc = mon["backup_service"]
    kv = read_props(svc, ["LoadState", "ActiveState", "Result", "ExecMainStatus",
                          "ExecMainExitTimestampMonotonic"])
    rec = state.d["backups"].setdefault(mon["id"], {"last_ok": None, "last_fail": None, "seen": None, "since": now})
    info = {"busy": False, "last_ok": rec["last_ok"], "last_fail": rec["last_fail"]}
    if not kv or kv.get("LoadState") == "not-found":
        return status, f"Can't find {svc}" if kv else note, info
    boot = now - uptime_seconds()
    exit_mono = int(kv.get("ExecMainExitTimestampMonotonic") or 0)
    ended = boot + exit_mono / 1e6 if exit_mono > 0 else None
    running = kv.get("ActiveState") in ("active", "activating", "reloading")
    stage = state.d["monsters"].get(mon["id"], {}).get("stage") or 0
    name = form_name(mon, stage)

    if ended and not running and (rec["seen"] is None or ended > rec["seen"] + 1):
        ok = kv.get("Result") == "success" and (kv.get("ExecMainStatus") or "0") == "0"
        if ok:
            rec["last_ok"] = ended
        else:
            rec["last_fail"] = ended
        if ended > rec.get("since", 0):  # don't announce runs from before the habitat was watching
            state.event(now, mon["id"], f"{name} finished a backup" if ok else f"{name}'s backup failed!")
        rec["seen"] = ended
        state.dirty = state.urgent = True
    info.update(last_ok=rec["last_ok"], last_fail=rec["last_fail"])

    if status not in ("up", "sick"):
        return status, note, info
    if running:
        info["busy"] = True
        return "up", "Backing up now", info
    max_age = float(mon.get("max_backup_age_hours", 36)) * 3600
    if rec["last_fail"] and (not rec["last_ok"] or rec["last_fail"] > rec["last_ok"]):
        return "sick", f"Last backup failed {ago(now - rec['last_fail'])}", info
    if rec["last_ok"] and now - rec["last_ok"] > max_age:
        return "sick", f"No successful backup since {ago(now - rec['last_ok'])}", info
    if not rec["last_ok"]:
        return status, "Waiting for its first backup", info
    return status, f"Last backup {ago(now - rec['last_ok'])}", info


# ---------------------------------------------------------------- system ---
class Cpu:
    """CPU busy % measured between two readings of /proc/stat."""

    def __init__(self):
        self.prev = self.read()
        self.pct = 0.0

    @staticmethod
    def read():
        with open("/proc/stat") as f:
            v = [int(x) for x in f.readline().split()[1:]]
        idle = v[3] + (v[4] if len(v) > 4 else 0)
        return idle, sum(v)

    def sample(self):
        cur = self.read()
        d_idle, d_total = cur[0] - self.prev[0], cur[1] - self.prev[1]
        self.prev = cur
        if d_total > 0:
            self.pct = round(100 * (1 - d_idle / d_total), 1)
        return self.pct


def mem_percent():
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            key, val = line.split(":", 1)
            info[key] = int(val.split()[0])
    total, avail = info.get("MemTotal", 0), info.get("MemAvailable", 0)
    return round(100 * (1 - avail / total), 1) if total else None


def temp_celsius():
    best = None
    for p in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
        try:
            t = int(p.read_text().strip()) / 1000
        except Exception:
            continue
        if 0 < t < 130:
            best = t if best is None else max(best, t)
    return round(best, 1) if best is not None else None


# -------------------------------------------------------------- monsters ---
def evaluate(mon, containers, docker_ok):
    """Work out one monster's status: up, sick, down, missing or unknown."""
    if "systemd" in mon:
        units = [read_unit(u) for u in mon["systemd"]]
        found = [u for u in units if u.pop("found")]
        if not found:
            return "missing", [], None, "Not found on this server"
        if all(u["state"] == "unknown" for u in found):
            return "unknown", found, None, "Can't check: systemctl didn't answer"
        running = [u for u in found if u["state"] == "running"]
        if running:
            started = min((u["started"] for u in running if u["started"]), default=None)
            return "up", found, started, ""
        return "down", found, None, f"{mon['service']} is stopped"

    if not docker_ok:
        return "unknown", [], None, "Can't check: the habitat can't read Docker"
    if mon.get("match"):
        key = mon["match"]
        items = [c for c in containers if c.get("project") == key or c["name"] == key]
    else:
        pats = [p.lower() for p in mon.get("docker", [])]
        items = [c for c in containers if any(p in c["name"].lower() for p in pats)]
    if not items:
        return "missing", [], None, "No matching container found"
    main_pats = [p.lower() for p in mon.get("main", [])]
    mains = [c for c in items if any(p in c["name"].lower() for p in main_pats)] or items
    mains_up = [c for c in mains if c["state"] == "running"]
    if not mains_up:
        return "down", items, None, f"{mains[0]['name']} is {mains[0]['state']}"
    started = min((c["started"] for c in mains_up if c["started"]), default=None)
    trouble = [c["name"] for c in items if c["state"] != "running" or not c["healthy"]]
    if trouble:
        return "sick", items, started, "Trouble with " + ", ".join(trouble)
    return "up", items, started, ""


def form_name(mon, stage):
    """The name a monster goes by at each stage, e.g. Reelfox egg, Reelkit, Reelfox."""
    forms = mon.get("forms") or [mon["name"]] * 3
    return f"{mon['name']} egg" if stage == 0 else forms[min(stage, len(forms)) - 1]


def stage_for(age_days):
    stage = 0
    for i, day in enumerate(EVOLVE[:3]):
        if age_days >= day:
            stage = i + 1
    return stage


def mix_hex(a, b, t=0.5):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb))


def hue_toward(a, b, t):
    """Shift colour a's hue part of the way toward b's, keeping a's brightness and richness."""
    import colorsys
    ra = [int(a[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    rb = [int(b[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    ha, la, sa = colorsys.rgb_to_hls(*ra)
    hb = colorsys.rgb_to_hls(*rb)[0]
    d = ((hb - ha + 0.5) % 1) - 0.5
    r, g, bl = colorsys.hls_to_rgb((ha + d * t) % 1, la, sa)
    return "#" + "".join(f"{round(v * 255):02x}" for v in (r, g, bl))


def hsl_hex(h, s, l):
    import colorsys
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#" + "".join(f"{round(v * 255):02x}" for v in (r, g, b))


def pretty(key):
    words = [w for w in re.split(r"[-_. ]+", key) if w]
    return " ".join(w.capitalize() if not w.isupper() else w for w in words) or key


def root_of(text, n=4):
    letters = re.sub(r"[^A-Za-z]", "", text) or "Wild"
    return letters[:n].capitalize()


def palette_of(mon):
    base = SPECIES.get(mon.get("kind")) or EXTRA_PALETTES.get(mon.get("kind")) or SPECIES["wisp"]
    pal = {k: base[k] for k in ("a", "b", "c")}
    pal.update(mon.get("palette") or {})
    if mon.get("color"):
        pal["a"] = mon["color"]
    return pal


def type_of(mon):
    return mon.get("type") or SPECIES.get(mon.get("kind"), {}).get("type", "")


def make_identity(key, service, parents=None, hints=()):
    """Design a new monster from the species made for its kind of service.

    Children of best friends keep their service's species, and inherit a feature from
    one parent, an accent colour from the other, and a power from both.
    """
    entry = species_for(key, service, *hints)
    if not entry:
        return {"name": "Mystery", "forms": ["Mystery", "Mystery", "Mystery"], "kind": "mystery",
                "trait": None, "palette": {"a": "#8c86a3", "b": "#ece8f4", "c": "#c9b6ff"},
                "type": "???", "catalog": 0,
                "parents": [parents[0]["id"], parents[1]["id"]] if parents else None}
    ident = {"name": entry["name"], "forms": list(entry["forms"]), "kind": entry["species"],
             "trait": None, "palette": {k: entry[k] for k in ("a", "b", "c")},
             "type": entry["type"], "catalog": CATALOG_VERSION, "parents": None}
    if parents:
        a, b = parents
        ident["parents"] = [a["id"], b["id"]]
        for p in (a, b):
            if p.get("kind") in DRAWN and p["kind"] not in (entry["species"], "mystery"):
                ident["trait"] = p["kind"]
                break
        ident["palette"]["c"] = palette_of(b)["c"]
        mix = TYPE_MIX.get(frozenset({type_of(a), type_of(b)}))
        if mix:
            ident["type"] = f"{entry['type']}/{mix}"
    return ident


def redesign(ident, key, service, hints=()):
    """Give an older monster its service's own species, keeping its growth and family."""
    entry = species_for(key, service, *hints)
    if not entry or ident.get("catalog", 0) >= CATALOG_VERSION or ident.get("kind") == entry["species"]:
        return False
    fresh = make_identity(key, service, None, hints)
    for k in ("name", "forms", "kind", "palette", "type", "catalog"):
        ident[k] = fresh[k]
    if ident.get("trait") == ident["kind"]:
        ident["trait"] = None
    return True


class State:
    """Remembers each monster's growth and a short event log between restarts.

    A monster only grows while its service is running (up or sick): time
    spent stopped doesn't count, so neglect slows evolution down.
    """

    SAVE_EVERY = 60  # seconds; important changes are saved straight away

    def __init__(self):
        try:
            self.d = json.loads(STATE_PATH.read_text())
        except Exception:
            self.d = {}
        self.d.setdefault("monsters", {})
        self.d.setdefault("events", [])
        self.d.setdefault("bonds", {})       # "idA|idB" -> {"v": 0..100, "level": 0..3, "child": id}
        self.d.setdefault("adopted", [])     # monsters created for new services
        self.d.setdefault("identities", {})  # generated looks for config monsters with kind "auto"
        self.d.setdefault("spotted", {})     # new containers waiting to get an egg
        self.d.setdefault("backups", {})     # last good / failed backup for backup monsters
        self.dirty = False
        self.urgent = False
        self.last_save = 0.0

    def event(self, now, mon_id, text):
        self.d["events"].append({"t": now, "id": mon_id, "text": text})
        self.d["events"] = self.d["events"][-MAX_EVENTS:]
        self.dirty = self.urgent = True

    def track(self, mon, status, now):
        rec = self.d["monsters"].setdefault(mon["id"], {})
        for key, default in (("alive", 0.0), ("tick", None), ("faints", 0),
                             ("last", None), ("stage", None), ("born", None)):
            rec.setdefault(key, default)
        svc = mon["service"]
        growing = status in ("up", "sick")

        if growing and rec["born"] is None:
            rec["born"] = now
            if not mon.get("born_at"):  # new-service eggs already announced themselves
                self.event(now, mon["id"], f"A {mon['name']} egg appeared ({svc} found)")
        if growing and rec["tick"] is not None:
            rec["alive"] += max(0.0, min(now - rec["tick"], POLL * 6)) * SPEED
        rec["tick"] = now if growing else None
        self.dirty = True

        age_days = rec["alive"] / 86400
        stage = stage_for(age_days)
        if mon.get("kind") == "mystery":
            stage = 0
        name = form_name(mon, stage)

        prev = rec["last"]
        if status != "unknown" and prev not in (None, "unknown") and status != prev:
            if status == "down":
                rec["faints"] += 1
                self.event(now, mon["id"], f"{name} fainted ({svc} stopped)" if stage
                           else f"{name} went cold ({svc} stopped)")
            elif status == "sick":
                self.event(now, mon["id"], f"{name} is feeling sick")
            elif status == "up" and prev == "down":
                self.event(now, mon["id"], f"{name} is back on its feet" if stage
                           else f"{name} is warm again")
            elif status == "up" and prev == "sick":
                self.event(now, mon["id"], f"{name} feels better")
            elif status == "missing":
                self.event(now, mon["id"], f"{name} wandered off ({svc} not found)")
        if rec["stage"] is not None and stage > rec["stage"]:
            old = form_name(mon, rec["stage"])
            verb = "hatched into" if rec["stage"] == 0 else "evolved into"
            self.event(now, mon["id"], f"{old} {verb} {name}!")
        rec["stage"] = stage
        if status != "unknown":
            rec["last"] = status
        return rec["alive"], stage, rec["faints"]

    def bonds(self, monsters, now):
        """Grow friendships between monsters whose services run side by side."""
        tick = self.d.get("bond_tick")
        self.d["bond_tick"] = now
        if tick is None:
            return
        dt = max(0.0, min(now - tick, POLL * 6)) * SPEED
        rate = 75.0 / (BEST_FRIEND_DAYS * 86400)
        live = [m for m in monsters if m["status"] != "missing" and m["stage"] >= 1]
        for i, a in enumerate(live):
            for b in live[i + 1:]:
                key = "|".join(sorted([a["id"], b["id"]]))
                bond = self.d["bonds"].setdefault(key, {"v": 0.0, "level": 0})
                up_a, up_b = a["status"] in ("up", "sick"), b["status"] in ("up", "sick")
                if up_a and up_b:
                    bond["v"] = min(100.0, bond["v"] + dt * rate)
                elif up_a != up_b and "unknown" not in (a["status"], b["status"]):
                    bond["v"] = max(0.0, bond["v"] - dt * rate * 0.5)
                level = max(j for j, (th, _) in enumerate(BOND_LEVELS) if bond["v"] >= th)
                if level > bond["level"]:
                    word = {1: "became buddies", 2: "are now friends", 3: "became best friends"}[level]
                    self.event(now, a["id"], f"{a['form']} and {b['form']} {word}!")
                bond["level"] = level
        self.dirty = True

    def bond_list(self, monsters):
        names = {m["id"]: m["form"] for m in monsters if m["status"] != "missing"}
        out = []
        for key, bond in self.d["bonds"].items():
            a, b = key.split("|")
            if a in names and b in names:
                out.append({"a": a, "b": b, "a_name": names[a], "b_name": names[b],
                            "v": round(bond["v"], 1), "level": bond["level"],
                            "label": BOND_LEVELS[bond["level"]][1]})
        return sorted(out, key=lambda x: -x["v"])

    def forget(self, mon_id):
        """Remove a monster completely: its record, friendships and backup history."""
        self.d["adopted"] = [a for a in self.d["adopted"] if a["id"] != mon_id]
        self.d["monsters"].pop(mon_id, None)
        self.d["backups"].pop(mon_id, None)
        self.d["identities"].pop(mon_id, None)
        for key in [k for k in self.d["bonds"] if mon_id in k.split("|")]:
            del self.d["bonds"][key]
        for bond in self.d["bonds"].values():
            if bond.get("child") == mon_id:
                bond.pop("child")
        self.dirty = self.urgent = True

    def pick_parents(self, monsters):
        """The closest best friends (both Scouts or older, both running) who don't have a child yet."""
        by_id = {m["id"]: m for m in monsters}
        best = None
        for key, bond in self.d["bonds"].items():
            if bond["level"] < 3 or bond.get("child"):
                continue
            a, b = (by_id.get(x) for x in key.split("|"))
            if not a or not b or a["stage"] < 2 or b["stage"] < 2:
                continue
            if a["status"] not in ("up", "sick") or b["status"] not in ("up", "sick"):
                continue
            if best is None or bond["v"] > best[0]:
                best = (bond["v"], key, a, b)
        return best

    def birth(self, key, service, monsters, now, match=None, hints=()):
        """Create the look of a new monster, as a child of best friends if there are any."""
        pick = self.pick_parents(monsters)
        parents = None
        if pick:
            _, bond_key, a, b = pick
            parents = (a["_cfg"], b["_cfg"])
            self.d["bonds"][bond_key]["child"] = key
        ident = make_identity(key, service, parents, hints)
        if ident["kind"] == "mystery":
            self.event(now, key, f"A mystery egg appeared ({service} found). It needs its own species!")
        elif pick:
            self.event(now, key, f"{a['form']} and {b['form']} had an egg together! "
                                 f"It's a {ident['type']}-type {ident['name']} egg ({service})")
        else:
            self.event(now, key, f"A wild {ident['name']} egg appeared ({service} found)")
        ident["born_at"] = now
        if match is not None:
            ident.update({"id": key, "service": service, "match": match})
        self.dirty = self.urgent = True
        return ident

    def save(self, now=None):
        now = now or time.time()
        if not self.dirty or (not self.urgent and now - self.last_save < self.SAVE_EVERY):
            return
        try:
            tmp = STATE_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1))
            os.replace(tmp, STATE_PATH)
            self.dirty = self.urgent = False
            self.last_save = now
        except OSError as e:
            print(f"Couldn't save {STATE_PATH}: {e}", file=sys.stderr, flush=True)


def build_snapshot(cpu, state):
    now = time.time()
    try:
        containers, docker_ok, docker_err = read_docker(), True, ""
    except Exception as e:
        containers, docker_ok, docker_err = [], False, friendly_docker_error(e)

    # Every monster: the ones in config.json plus the ones born for new services.
    gone = [a for a in state.d["adopted"]
            if any(u.lower().startswith(x) for u in (a.get("systemd") or []) for x in SYSTEM_TIMERS)]
    for a in gone:
        state.forget(a["id"])
        state.event(now, a["id"], f"{a['service']} ({a['systemd'][0]}) was a system job, not a backup: its egg was removed")
    for ident in state.d["adopted"]:
        if ident.get("backup_service") and ident.get("service") in ("Backup", "Restic backup"):
            label = backup_label(ident["systemd"][0], ident["backup_service"])
            if label != ident["service"]:
                ident["service"] = label
                state.dirty = True
    for ident in state.d["adopted"]:
        if redesign(ident, ident.get("match", ""), ident.get("service", "")):
            state.event(now, ident["id"], f"{ident['service']}'s monster found its true form: the {ident['name']} line!")
    hints_of = lambda m: [m.get("id"), *(m.get("systemd") or []), m.get("backup_service"), *(m.get("docker") or [])]
    for mon in CFG["monsters"]:
        ident = state.d["identities"].get(mon["id"])
        if mon.get("kind") == "auto" and ident and redesign(ident, mon["id"], mon["service"], hints_of(mon)):
            state.event(now, mon["id"], f"{mon['service']}'s monster found its true form: the {ident['name']} line!")
    roster = []
    for mon in CFG["monsters"]:
        mon = dict(mon)
        if mon.get("kind") == "auto":
            ident = state.d["identities"].get(mon["id"])
            if ident:
                mon.update({k: v for k, v in ident.items() if k not in ("id", "service")})
        roster.append(mon)
    roster += [dict(m) for m in state.d["adopted"]]

    monsters, used = [], set()
    for mon in roster:
        status, items, started, note = evaluate(mon, containers, docker_ok)
        used.update(i["name"] for i in items)
        backup = None
        if mon.get("backup_service"):
            status, note, backup = backup_check(mon, state, status, note, now)
        if mon.get("kind") == "auto" and status in ("up", "sick") and mon["id"] not in state.d["identities"]:
            ident = state.birth(mon["id"], mon["service"], monsters, now, hints=hints_of(mon))
            state.d["identities"][mon["id"]] = ident
            mon.update({k: v for k, v in ident.items() if k not in ("id", "service")})
        alive, stage, faints = state.track(mon, status, now)
        if mon.get("kind") == "mystery":
            stage = 0  # waits as an egg until its species is designed
            if status in ("up", "sick"):
                note = "New species needed: ask Claude to design one"
        pal = palette_of(mon) if (mon.get("palette") or mon.get("parents") or mon.get("kind") == "auto"
                                  or mon.get("match")) else None
        monsters.append({
            "id": mon["id"], "name": mon["name"], "form": form_name(mon, stage),
            "service": mon["service"],
            "kind": mon.get("kind", "slime"), "type": type_of(mon),
            "color": mon.get("color"), "palette": pal, "trait": mon.get("trait"),
            "parents": mon.get("parents"),
            "status": status, "note": note, "up_since": started,
            "age_s": round(alive), "age_days": int(alive // 86400),
            "stage": stage, "stage_name": STAGES[stage],
            "next_stage_day": EVOLVE[stage] if stage < 3 and mon.get("kind") != "mystery" else None,
            "next_form": form_name(mon, stage + 1) if stage < 3 else None,
            "faints": faints,
            "backup": backup,
            "parts": [{"name": i["name"], "state": i["state"], "status": i["status"]} for i in items],
            "_cfg": mon,
        })

    # Spot brand-new services. Containers from one Compose project count as one service.
    waiting = []
    if docker_ok and AUTO_ADOPT:
        groups = {}
        for c in containers:
            if c["name"] in used:
                continue
            key = c.get("project") or c["name"]
            if any(p in key.lower() for p in IGNORE):
                continue
            groups.setdefault(key, []).append(c)
        spotted = state.d["spotted"]
        for key in list(spotted):
            if key not in groups or not any(c["state"] == "running" for c in groups[key]):
                del spotted[key]
        for key, items in groups.items():
            if not any(c["state"] == "running" for c in items):
                continue
            first = spotted.setdefault(key, now)
            if (now - first) * SPEED >= ADOPT_AFTER:
                ident = state.birth("svc-" + re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-"),
                                    pretty(key), monsters, now, match=key)
                state.d["adopted"].append(ident)
                del spotted[key]
            else:
                waiting.append({"service": pretty(key),
                                "egg_in_s": max(0, round((ADOPT_AFTER - (now - first) * SPEED) / max(SPEED, 1)))})

    # Spot backup jobs that run on systemd timers (they aren't Docker containers).
    if AUTO_ADOPT:
        watched = {u for m in roster for u in (m.get("systemd") or [])}
        for timer, service in find_backup_timers():
            if timer in watched or any(p in timer.lower() for p in IGNORE):
                continue
            key = "svc-" + re.sub(r"[^a-z0-9]+", "-", timer[:-6].lower()).strip("-")
            ident = state.birth(key, backup_label(timer, service), monsters, now,
                                match="", hints=(timer, service))
            ident.pop("match", None)
            ident.update({"systemd": [timer], "backup_service": service})
            state.d["adopted"].append(ident)

    state.bonds(monsters, now)
    bonds = state.bond_list(monsters)
    for m in monsters:
        cfg = m.pop("_cfg")
        if m["parents"]:
            names = {x["id"]: x["form"] for x in monsters}
            m["parent_names"] = [names.get(pid, "?") for pid in m["parents"]]
        mine = [b for b in bonds if m["id"] in (b["a"], b["b"])]
        if mine and mine[0]["level"] >= 1:
            top = mine[0]
            m["best_friend"] = {"id": top["b"] if top["a"] == m["id"] else top["a"],
                                "name": top["b_name"] if top["a"] == m["id"] else top["a_name"],
                                "label": top["label"]}
    state.save(now)

    du = shutil.disk_usage(CFG.get("disk_path", "/"))
    return {
        "ok": True,
        "time": now,
        "poll_seconds": POLL,
        "evolve_days": EVOLVE,
        "host": {
            "name": socket.gethostname(),
            "uptime_s": uptime_seconds(),
            "cpu": cpu.sample(),
            "mem": mem_percent(),
            "disk": round(100 * du.used / du.total, 1),
            "disk_used_gb": round(du.used / 1e9, 1),
            "disk_total_gb": round(du.total / 1e9, 1),
            "temp_c": temp_celsius(),
        },
        "docker_ok": docker_ok,
        "docker_error": docker_err,
        "monsters": monsters,
        "unassigned": sorted(c["name"] for c in containers if c["name"] not in used),
        "waiting": waiting,
        "bonds": bonds[:12],
        "events": state.d["events"][-25:][::-1],
    }


# ------------------------------------------------------------ web server ---
SNAPSHOT = {"ok": False, "starting": True}
LOCK = threading.Lock()


def poll_forever():
    cpu, state = Cpu(), State()
    time.sleep(0.5)
    while True:
        try:
            snap = build_snapshot(cpu, state)
        except Exception as e:
            snap = {"ok": False, "error": str(e)}
            print(f"Status check failed: {e}", file=sys.stderr, flush=True)
        with LOCK:
            SNAPSHOT.clear()
            SNAPSHOT.update(snap)
        time.sleep(POLL)


class Handler(BaseHTTPRequestHandler):
    server_version = "habitat/1"

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self.reply(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/status":
            with LOCK:
                body = json.dumps(SNAPSHOT).encode()
            self.reply(200, body, "application/json")
        elif path == "/healthz":
            self.reply(200, b"ok\n", "text/plain")
        else:
            self.reply(404, b"Not found\n", "text/plain")

    def reply(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # keep the journal quiet


def check():
    """Print one status reading as a table, for testing from the terminal."""
    cpu, state = Cpu(), State()
    state.save = lambda *a: None  # a test run shouldn't change saved ages or events
    time.sleep(1)
    snap = build_snapshot(cpu, state)
    h = snap["host"]
    print(f"Host {h['name']}: CPU {h['cpu']}%  memory {h['mem']}%  "
          f"disk {h['disk_used_gb']} of {h['disk_total_gb']} GB  "
          f"temp {str(h['temp_c']) + '°C' if h['temp_c'] is not None else 'n/a'}")
    if not snap["docker_ok"]:
        print(f"Docker: {snap['docker_error']}")
    print()
    print(f"{'Monster':<16} {'Service':<14} {'Status':<8} Containers / units")
    for m in snap["monsters"]:
        parts = ", ".join(f"{p['name']} ({p['status']})" for p in m["parts"]) or m["note"]
        print(f"{m['form']:<16} {m['service']:<14} {m['status']:<8} {parts}")
    if snap["unassigned"]:
        print()
        print("Containers with no monster yet: " + ", ".join(snap["unassigned"]))


def main():
    if "--check" in sys.argv:
        check()
        return
    threading.Thread(target=poll_forever, daemon=True).start()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"habitat is running on http://{HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
