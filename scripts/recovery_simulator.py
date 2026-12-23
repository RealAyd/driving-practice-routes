#!/usr/bin/env python3
"""Prove native Mapbox missed-turn recovery; compilation alone cannot pass."""
import json, os, pathlib, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recovery_evidence import load_checkpoints, validate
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
bundle = "com.drivingtestroutespractice.app"
artifacts = pathlib.Path("artifacts"); artifacts.mkdir(exist_ok=True)
# Screens of the app structure, opened with debug-only launch options. A failure
# here is reported but does not replace the recovery proof below.
try:
    run("xcrun", "simctl", "privacy", udid, "grant", "location", bundle)
except subprocess.CalledProcessError as error:
    print("Could not pre-grant simulator location:", error.output.strip()[:200], flush=True)
for name, args, wait in [("test_centres", ["--ui-tab=centres"], 10), ("centre", ["--ui-tab=centres", "--ui-open=centre"], 10),
                         ("route", ["--ui-tab=centres", "--ui-open=route"], 25), ("my_routes", ["--ui-tab=routes"], 8),
                         ("menu", ["--ui-tab=menu"], 8), ("settings", ["--ui-tab=menu", "--ui-open=settings"], 8),
                         ("account", ["--ui-tab=menu", "--ui-open=account"], 8)]:
    try:
        run("xcrun", "simctl", "launch", "--terminate-running-process", udid, bundle, *args, env=env)
        time.sleep(wait)
        run("xcrun", "simctl", "io", udid, "screenshot", str(artifacts / ("ui_" + name + ".png")))
    except subprocess.CalledProcessError as error:
        print("UI screenshot", name, "failed:", error.output.strip()[:300], flush=True)
# Generated candidate (simulator test build only): it must load in the app's
# navigation engine with Mapbox reproducing its checkpoints.
candidate = os.environ.get("TEST_CANDIDATE", "")
if candidate:
    run("xcrun", "simctl", "launch", "--terminate-running-process", udid, bundle,
        "--ui-tab=centres", "--ui-open=route", "--ui-route=" + candidate, env=env)
    data = pathlib.Path(run("xcrun", "simctl", "get_app_container", udid, bundle, "data"))
    check_path = data / "Documents" / "ui-route-check.json"
    for _ in range(60):
        if check_path.exists():
            break
        time.sleep(1)
    time.sleep(4)
    run("xcrun", "simctl", "io", udid, "screenshot", str(artifacts / "ui_candidate_route.png"))
    result = json.loads(check_path.read_text()) if check_path.exists() else {"ready": False, "status": "no report"}
    (artifacts / "candidate-route-check.json").write_text(json.dumps(result, indent=2))
    print("Generated candidate in native engine: " + json.dumps(result), flush=True)
    if not result.get("ready") or result.get("sections", 0) < 2:
        raise SystemExit("Generated candidate " + candidate + " did not load in the navigation engine: " + str(result.get("status")))
try:
    run("xcrun", "simctl", "terminate", udid, bundle)
except subprocess.CalledProcessError:
    pass
run("xcrun", "simctl", "launch", udid, "com.drivingtestroutespractice.app", "--recovery-check", env=env)
container = pathlib.Path(run("xcrun", "simctl", "get_app_container", udid, "com.drivingtestroutespractice.app", "data"))
report_path = container / "Documents" / "recovery-check.json"
captured = set(); deadline = time.monotonic() + 900
latest = None
while time.monotonic() < deadline:
    if report_path.exists():
        try:
            latest = json.loads(report_path.read_text())
        except (OSError, json.JSONDecodeError):
            time.sleep(2); continue
        # Approach and wrong-road entry are captured too, so the car is seen being
        # guided to the start and on Woodman Road before deviation; fast polling
        # keeps each image at its own stage. The approach image waits 15 s so
        # the map and first instruction are drawn.
        logged = {e.get("event"): e.get("seconds", 0) for e in latest.get("events", [])}
        elapsed = max((s.get("seconds", 0) for s in latest.get("matchSnapshots", [])), default=0)
        extra = []
        if "approach_route_ready" in logged and elapsed >= logged["approach_route_ready"] + 15:
            extra.append("approach_route_ready")
        extra += [e for e in ("start_reached", "mapped_wrong_turn_entered") if e in logged]
        for stage in extra + latest.get("milestones", []):
            if stage not in captured:
                run("xcrun", "simctl", "io", udid, "screenshot", str(artifacts / (stage + ".png")))
                captured.add(stage)
        if latest.get("state") in ("failed", "passed"):
            break
    time.sleep(0.5)
if latest:
    (artifacts / "recovery-check.json").write_text(json.dumps(latest, indent=2))
    if latest.get("state") == "failed":
        snapshots = latest.get("matchSnapshots", [])
        print("DEBUG: last 12 synthetic route-match samples (no token/live GPS):", flush=True)
        for row in snapshots[-12:]:
            print(json.dumps(row, sort_keys=True), flush=True)
failures, summary = validate(latest, load_checkpoints()) if latest else (["no final event report"], {})
if latest is not None and latest.get("wrongTurnEntered") is not True:
    failures.append("app did not record entry to the mapped wrong road")
(artifacts / "validation.json").write_text(json.dumps({"failures": failures, "summary": summary}, indent=2))
print("Independent evidence summary: " + json.dumps(summary, sort_keys=True), flush=True)
if failures:
    run("xcrun", "simctl", "io", udid, "screenshot", str(artifacts / "failure-or-timeout.png"))
    raise SystemExit("Native recovery check FAILED: " + "; ".join(failures)
                     + (" | state=" + str(latest.get("state")) + " failure=" + str(latest.get("failure")) if latest else ""))
print("Native recovery: independently verified Woodman Road departure, connector, rejoin and completion; inspect screenshots before TestFlight upload.")
