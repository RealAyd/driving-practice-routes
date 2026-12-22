"""Mapbox Directions and Tilequery client. Requests mirror the iOS app's
RouteOptions so generated routes behave the same on the phone."""
import datetime
import fcntl
import http.client
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.mapbox.com"
# Same as the app: no motorways, tolls or ferries; no U-turns at waypoints.
APP_OPTIONS = {"exclude": "motorway,toll,ferry", "continue_straight": "true",
               "language": "en-GB", "voice_units": "imperial"}


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class MapboxError(Exception):
    pass


# Mapbox's default per-minute limits are 300 Directions and 600 Tilequery
# requests per token. Parallel batch jobs share these, so they pace
# themselves through a lock file each (ROUTEGEN_MAPBOX_PACE_DIR, set by
# `routegen batch`), below the limits.
PER_MINUTE = {"directions": 240, "tilequery": 480}


class SharedPace:
    """Minimum interval between request starts across processes sharing `folder`."""

    def __init__(self, folder, per_minute=PER_MINUTE, clock=time.time, sleep=time.sleep):
        self.folder, self.per_minute, self.clock, self.sleep = folder, per_minute, clock, sleep

    @classmethod
    def from_env(cls):
        folder = os.environ.get("ROUTEGEN_MAPBOX_PACE_DIR")
        return cls(folder) if folder else None

    def wait(self, label):
        family = label.split(":")[0]
        interval = 60.0 / self.per_minute.get(family, 240)
        os.makedirs(self.folder, exist_ok=True)
        with open(os.path.join(self.folder, f"{family}.pace"), "a+") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                handle.seek(0)
                text = handle.read().strip()
                last = float(text) if text else 0.0
                gap = last + interval - self.clock()
                if gap > 0:
                    self.sleep(gap)
                handle.seek(0)
                handle.truncate()
                handle.write(repr(self.clock()))
                handle.flush()
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)


def retry_wait(error, attempt, clock=None):
    """Seconds to wait before retrying. A 429 waits for the rate-limit window
    to reset (Mapbox sends X-Rate-Limit-Reset, epoch seconds), else a minute."""
    if error.code == 429:
        reset = (error.headers or {}).get("X-Rate-Limit-Reset") if hasattr(error, "headers") else None
        try:
            return min(65.0, max(1.0, float(reset) - (clock or time.time)() + 1))
        except (TypeError, ValueError):
            return 60.0
    return float(2 ** attempt)


class Mapbox:
    def __init__(self, token, opener=None, pause=0.15, options=None, pace=None, sleep=time.sleep):
        if not token.startswith("pk.") or len(token) < 40:
            raise MapboxError("A public Mapbox token (pk.) is required")
        self.token = token
        self.opener = opener or urllib.request.urlopen
        self.pause = pause
        self.pace = pace if pace is not None else SharedPace.from_env()
        self.sleep = sleep
        # Vehicle options (exclusions, lorry dimensions) replace the car defaults.
        self.options = {**APP_OPTIONS, **(options or {})}
        self.log = []  # every request: endpoint, profile, time, outcome (never the token)

    def _get(self, path, params, label):
        query = urllib.parse.urlencode({**params, "access_token": self.token})
        url = f"{API}{path}?{query}"
        attempts = 6  # enough to wait out two rate-limit windows
        for attempt in range(attempts):
            if self.pace:
                self.pace.wait(label)
            started = now()
            try:
                with self.opener(url, timeout=30) as response:
                    body = json.loads(response.read().decode())
                self.log.append({"api": label, "path": path, "at": started, "status": 200})
                self.sleep(self.pause)
                return body
            except urllib.error.HTTPError as error:
                detail = error.read().decode(errors="replace")[:300]
                self.log.append({"api": label, "path": path, "at": started, "status": error.code})
                if error.code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                    self.sleep(retry_wait(error, attempt))
                    continue
                raise MapboxError(f"{label} HTTP {error.code}: {detail}") from None
            except (OSError, http.client.HTTPException, ValueError) as error:  # network, dropped connection, bad JSON
                self.log.append({"api": label, "path": path, "at": started, "status": "network"})
                if attempt < attempts - 1:
                    self.sleep(2 ** min(attempt, 4))
                    continue
                raise MapboxError(f"{label} network failure: {error}") from None

    def directions(self, waypoints, profile="driving", bearings=None, radiuses=None, extra=None):
        """waypoints: [(lat, lon)]. bearings: [deg or None]. Returns the first route
        with its waypoints, or raises MapboxError when none exists."""
        coords = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in waypoints)
        params = {**self.options, "alternatives": "false", "geometries": "geojson", "overview": "full",
                  "steps": "true", "annotations": "distance,duration,maxspeed"}
        if bearings:
            params["bearings"] = ";".join("" if b is None else f"{round(b) % 360},45" for b in bearings)
        if radiuses:
            params["radiuses"] = ";".join("unlimited" if r is None else str(r) for r in radiuses)
        if extra:
            params.update(extra)
        body = self._get(f"/directions/v5/mapbox/{profile}/{coords}", params, f"directions:{profile}")
        if body.get("code") != "Ok" or not body.get("routes"):
            raise MapboxError(f"directions:{profile} returned {body.get('code')}: {body.get('message', '')}")
        return body

    def tilequery(self, point, radius=400, limit=20):
        lat, lon = point
        params = {"radius": radius, "limit": limit, "layers": "road", "geometry": "linestring", "dedupe": "true"}
        return self._get(f"/v4/mapbox.mapbox-streets-v8/tilequery/{lon:.6f},{lat:.6f}.json", params, "tilequery")
