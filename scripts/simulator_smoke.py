#!/usr/bin/env python3
"""Boot an existing iPhone simulator and capture the actual credential-free launch UI."""
import json
from pathlib import Path
import subprocess
import time

def run(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT)

devices = json.loads(run("xcrun", "simctl", "list", "devices", "available", "-j"))["devices"]
choices = [(runtime, d) for runtime, rows in devices.items() if "iOS" in runtime
           for d in rows if "iPhone" in d["name"] and d.get("isAvailable")]
if not choices:
    raise SystemExit("No available iPhone simulator runtime")
runtime, device = sorted(choices, key=lambda x: (x[0], "Pro Max" in x[1]["name"]), reverse=True)[0]
udid = device["udid"]
if device["state"] != "Booted":
    run("xcrun", "simctl", "boot", udid)
run("xcrun", "simctl", "bootstatus", udid, "-b")
run("xcrun", "simctl", "install", udid, "DerivedData/Build/Products/Debug-iphonesimulator/RoutesPilot.app")
run("xcrun", "simctl", "launch", udid, "com.drivingtestroutespractice.app")
time.sleep(4)
out = Path("artifacts")
out.mkdir(exist_ok=True)
run("xcrun", "simctl", "io", udid, "screenshot", str(out / "RoutesPilot-launch.png"))
(out / "simulator.json").write_text(json.dumps({"device": device["name"], "runtime": runtime,
    "scope": "Native setup screen launch only; no token, route request, GPS or voice test"}, indent=2))
print(f"Launched RoutesPilot on {device['name']} ({runtime})")
