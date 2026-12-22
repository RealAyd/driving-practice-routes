"""Mapbox Directions and Tilequery client. Requests mirror the iOS app's
RouteOptions so generated routes behave the same on the phone."""
import datetime
import http.client
import json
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


class Mapbox:
    def __init__(self, token, opener=None, pause=0.15, options=None):
        if not token.startswith("pk.") or len(token) < 40:
            raise MapboxError("A public Mapbox token (pk.) is required")
        self.token = token
        self.opener = opener or urllib.request.urlopen
        self.pause = pause
        # Vehicle options (exclusions, lorry dimensions) replace the car defaults.
        self.options = {**APP_OPTIONS, **(options or {})}
        self.log = []  # every request: endpoint, profile, time, outcome (never the token)

    def _get(self, path, params, label):
        query = urllib.parse.urlencode({**params, "access_token": self.token})
        url = f"{API}{path}?{query}"
        for attempt in range(4):
            started = now()
            try:
                with self.opener(url, timeout=30) as response:
                    body = json.loads(response.read().decode())
                self.log.append({"api": label, "path": path, "at": started, "status": 200})
                time.sleep(self.pause)
                return body
            except urllib.error.HTTPError as error:
                detail = error.read().decode(errors="replace")[:300]
                self.log.append({"api": label, "path": path, "at": started, "status": error.code})
                if error.code in (429, 500, 502, 503, 504) and attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                raise MapboxError(f"{label} HTTP {error.code}: {detail}") from None
            except (OSError, http.client.HTTPException, ValueError) as error:  # network, dropped connection, bad JSON
                self.log.append({"api": label, "path": path, "at": started, "status": "network"})
                if attempt < 3:
                    time.sleep(2 ** attempt)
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
