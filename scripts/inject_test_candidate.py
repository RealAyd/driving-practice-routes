#!/usr/bin/env python3
"""Simulator test builds only: add the best generated candidate to the app so
CI can prove generated route data works in the native navigation engine.
Never committed and never part of a TestFlight build (the release packaging
check refuses test-only routes)."""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from routegen.publish import seed  # noqa: E402

base = ROOT / "route-library/brentwood/routes"
routes = [json.loads(p.read_text()) for p in sorted(base.glob("*.json"))]
order = {"ready_for_review": 0, "needs_investigation": 1}
usable = sorted((r for r in routes if r.get("classification") in order),
                key=lambda r: (order[r["classification"]], -r.get("score", 0)))
if not usable:
    raise SystemExit("No generated candidate is usable for the simulator test")
route = usable[0]
resources = ROOT / "ios/RoutesPilot/Resources"
(resources / f"gen-test-{route['id']}.json").write_text(json.dumps(seed(route), indent=1))
catalogue = json.loads((resources / "catalogue.json").read_text())
catalogue["routes"].append({"id": route["id"], "centreId": route["centreId"], "name": route["title"],
                            "summary": f"Simulator test of generated candidate v{route['version']} ({route['classification']}).",
                            "resource": f"gen-test-{route['id']}", "status": "candidate_test_only", "rehearsal": False})
(resources / "catalogue.json").write_text(json.dumps(catalogue, indent=2) + "\n")
subprocess.run([sys.executable, str(ROOT / "scripts/generate_xcode_project.py")], check=True, stdout=subprocess.DEVNULL)
print(f"route={route['id']}")
print(f"checkpoints={len(route['checkpoints'])}")
