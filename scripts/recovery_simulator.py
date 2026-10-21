#!/usr/bin/env python3
"""Prove native Mapbox missed-turn recovery; compilation alone cannot pass."""
import json, os, pathlib, subprocess, time
def run(*args, env=None):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT, env=env).strip()
token = os.environ.get("MAPBOX_PUBLIC_TOKEN", "")
if not token.startswith("pk.") or len(token) < 40:
    raise SystemExit("Missing public Mapbox CI token; actual recovery was not exercised")
devices = json.loads(run("xcrun", "simctl", "list", "devices", "available", "-j"))["devices"]
choices = [(runtime, d) for runtime, rows in devices.items() if "iOS" in runtime
           for d in rows if "iPhone" in d["name"] and d.get("isAvailable")]
if not choices:
    raise SystemExit("No iPhone simulator available")
runtime, device = sorted(choices, key=lambda x: (x[0], "Pro Max" in x[1]["name"]), reverse=True)[0]
udid = device["udid"]
if device["state"] != "Booted":
    run("xcrun", "simctl", "boot", udid)
run("xcrun", "simctl", "bootstatus", udid, "-b")
run("xcrun", "simctl", "install", udid, "DerivedData/Build/Products/Debug-iphonesimulator/RoutesPilot.app")
env = dict(os.environ, SIMCTL_CHILD_PILOT_AUTOMATION_TOKEN=token)
run("xcrun", "simctl", "launch", udid, "com.drivingtestroutespractice.app", "--recovery-check", env=env)
container = pathlib.Path(run("xcrun", "simctl", "get_app_container", udid, "com.drivingtestroutespractice.app", "data"))
report_path = container / "Documents" / "recovery-check.json"
artifacts = pathlib.Path("artifacts"); artifacts.mkdir(exist_ok=True)
expected = ["deviation_confirmed", "connector_accepted", "original_rejoined", "remainder_completed"]
captured = set(); deadline = time.monotonic() + 720
latest = None
while time.monotonic() < deadline:
    if report_path.exists():
        try:
            latest = json.loads(report_path.read_text())
        except (OSError, json.JSONDecodeError):
            time.sleep(2); continue
        for stage in latest.get("milestones", []):
            if stage not in captured:
                run("xcrun", "simctl", "io", udid, "screenshot", str(artifacts / (stage + ".png")))
                captured.add(stage)
        if latest.get("state") in ("failed", "passed"):
            break
    time.sleep(2)
if latest:
    (artifacts / "recovery-check.json").write_text(json.dumps(latest, indent=2))
    if latest.get("state") == "failed":
        snapshots = latest.get("matchSnapshots", [])
        print("DEBUG: last 12 synthetic route-match samples (no token/live GPS):", flush=True)
        for row in snapshots[-12:]:
            print(json.dumps(row, sort_keys=True), flush=True)
events = [e.get("event") for e in (latest or {}).get("events", [])]
physical_departure = ((latest or {}).get("wrongTurnEntered") is True
                      and (latest or {}).get("maxRouteSeparationMetres", 0) >= 60
                      and "mapped_wrong_turn_entered" in events
                      and "deviation_confirmed" in events
                      and events.index("mapped_wrong_turn_entered") < events.index("deviation_confirmed"))
if latest is None or latest.get("state") != "passed" or latest.get("milestones") != expected or not physical_departure:
    run("xcrun", "simctl", "io", udid, "screenshot", str(artifacts / "failure-or-timeout.png"))
    raise SystemExit("Native recovery check FAILED: "+str(latest if latest else "no final event report"))
print("Native recovery: confirmed Woodman Road departure plus all four milestones; inspect screenshots before TestFlight upload.")
