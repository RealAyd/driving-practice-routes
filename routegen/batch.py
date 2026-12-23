"""Monthly Mapbox budget and batch generation.

Mapbox lists Directions and Tilequery separately, each free up to 100,000
requests a month (https://www.mapbox.com/pricing). Above that an account with a
card is invoiced, and an account without one loses access to every Mapbox API,
including the app's maps. Generation therefore stops well short of the free
allowance. The count comes from the request logs committed with every library
(route-library/*/requests-log.json), which record each request this pipeline
makes, so usage outside the pipeline (the app itself) is covered by the margin.

The cap applies to the last 31 days, not the calendar month: Mapbox's billing
period may not start on the 1st, and a rolling window keeps any 31-day period,
whatever its start, under the cap. Every logged request counts, refused ones
included.
"""
import concurrent.futures
import datetime
import json
import os
import pathlib
import subprocess
import tempfile
import sys

FREE_MONTHLY = 100_000
# Per API family in any 31 days: 60% of the free allowance, leaving 40,000 for
# the app, testers' drives and any other use of the same token.
DEFAULT_CAP = 60_000
WINDOW_DAYS = 31
# Typical requests for one library (December 2026 runs): Directions about 250,
# Tilequery about 290 before OpenStreetMap via points. Lorry routes are longer.
ESTIMATE = {"car": {"directions": 350, "tilequery": 300}, "motorcycle": {"directions": 350, "tilequery": 300},
            "lorry": {"directions": 500, "tilequery": 300}}


def family(api):
    return "directions" if api.startswith("directions") else api


def month_usage(library="route-library", month=None):
    """Requests per API family logged this month (UTC) across every library."""
    month = month or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m")
    used = {"directions": 0, "tilequery": 0}
    for path in pathlib.Path(library).glob("*/requests-log.json"):
        try:
            entries = json.loads(path.read_text())
        except ValueError:
            continue
        for e in entries:
            if str(e.get("at", "")).startswith(month):
                used[family(e.get("api", ""))] = used.get(family(e.get("api", "")), 0) + 1
    return month, used


def window_usage(library="route-library", days=WINDOW_DAYS, now=None):
    """Requests per API family logged in the last `days` days across every library."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    since = (now - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    used = {"directions": 0, "tilequery": 0}
    for path in pathlib.Path(library).glob("*/requests-log.json"):
        try:
            entries = json.loads(path.read_text())
        except ValueError:
            continue
        for e in entries:
            if str(e.get("at", "")) >= since:
                used[family(e.get("api", ""))] = used.get(family(e.get("api", "")), 0) + 1
    return f"last {days} days (since {since})", used


def cap():
    return int(os.environ.get("MAPBOX_MONTHLY_CAP", DEFAULT_CAP))


def room_for(vehicle, library="route-library", candidates=15):
    """(ok, detail): whether one more library fits under the cap in the last 31 days."""
    month, used = window_usage(library)
    need = {k: round(n * candidates / 15) for k, n in ESTIMATE[vehicle].items()}
    over = [k for k in need if used.get(k, 0) + need[k] > cap()]
    detail = (f"{month}: " + ", ".join(f"{k} {used.get(k, 0):,} used + {need[k]} needed of {cap():,} cap "
                                        f"({FREE_MONTHLY:,} free)" for k in need))
    return not over, detail


def read_batch(path):
    """Lines of 'centre-id vehicle [more=N]'; blank lines and # comments ignored.
    more=N adds N candidates to an existing set instead of generating a new one."""
    items = []
    for line in pathlib.Path(path).read_text().splitlines():
        words = line.split("#", 1)[0].split()
        if words:
            more = next((int(w[5:]) for w in words[2:] if w.startswith("more=") and w[5:].isdigit()), 0)
            items.append((words[0], words[1] if len(words) > 1 else "car", more))
    return items


def run_batch(path, jobs=5, library="route-library", runner=None):
    """Generate every item, `jobs` at a time, each checked against the budget
    first. One failure does not stop the others. Returns one result per item."""
    pace_dir = os.environ.get("ROUTEGEN_MAPBOX_PACE_DIR") or tempfile.mkdtemp(prefix="routegen-pace-")

    def generate(item):
        centre, vehicle, more = item
        try:
            if vehicle not in ESTIMATE:
                return {"centre": centre, "vehicle": vehicle, "status": "failed", "detail": f"unknown vehicle {vehicle!r}"}
            ok, detail = room_for(vehicle, library, more or 15)
            if not ok:
                return {"centre": centre, "vehicle": vehicle, "status": "skipped_budget", "detail": detail}
            cmd = [sys.executable, "-m", "routegen", "generate", "--centre", centre, "--vehicle", vehicle, "--library", library]
            if more:
                cmd += ["--more", str(more)]
            # Parallel jobs share Mapbox's per-minute limits: pace them together.
            env = {**os.environ, "ROUTEGEN_MAPBOX_PACE_DIR": pace_dir}
            done = (runner or subprocess.run)(cmd, capture_output=True, text=True, timeout=3600, env=env)
            if done.returncode != 0:
                return {"centre": centre, "vehicle": vehicle, "status": "failed", "detail": (done.stderr or "")[-600:]}
            result = json.loads(done.stdout.strip().splitlines()[-1])
            return {**result, "status": "generated"}
        except Exception as error:  # one bad item never stops the batch or its summary
            return {"centre": centre, "vehicle": vehicle, "status": "failed", "detail": f"{type(error).__name__}: {error}"[-600:]}
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(generate, read_batch(path)))
