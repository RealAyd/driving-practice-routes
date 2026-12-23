"""python -m routegen <command> — see README in route-library/."""
import argparse
import json
import os
import pathlib
import sys

from . import centres, generate as g, geo, hgv, library, osm, publish, review


def main(argv=None):
    p = argparse.ArgumentParser(prog="routegen")
    sub = p.add_subparsers(dest="cmd", required=True)
    gen = sub.add_parser("generate", help="generate and validate candidates with Mapbox")
    gen.add_argument("--centre", default="brentwood")
    gen.add_argument("--count", type=int, default=15)
    gen.add_argument("--only", nargs="*", help="regenerate these route ids only")
    gen.add_argument("--attempt", type=int, default=0, help="variation number for regeneration")
    gen.add_argument("--more", type=int, default=0, help="add this many candidates after the set's existing ones")
    gen.add_argument("--library", default="route-library")
    gen.add_argument("--vehicle", default="car", choices=["car", "motorcycle", "lorry"])
    rev = sub.add_parser("revalidate", help="re-run every check on existing routes without changing them")
    rev.add_argument("--centre", default="brentwood")
    rev.add_argument("--library", default="route-library")
    base = sub.add_parser("basemap", help="fetch OpenStreetMap roads covering the library")
    base.add_argument("--centre", default="brentwood")
    base.add_argument("--library", default="route-library")
    bud = sub.add_parser("budget", help="Mapbox requests used this month against the cap")
    bud.add_argument("--library", default="route-library")
    bud.add_argument("--vehicle", help="fail (exit 3) when one more library of this vehicle would pass the cap")
    bat = sub.add_parser("batch", help="generate a list of centre/vehicle pairs in parallel, within the budget")
    bat.add_argument("--file", required=True, help="lines of 'centre-id vehicle'")
    bat.add_argument("--jobs", type=int, default=5)
    bat.add_argument("--library", default="route-library")
    bat.add_argument("--out", default="batch-summary.json")
    dash = sub.add_parser("dashboard-data", help="bundle the library for the review dashboard")
    dash.add_argument("--centre", default="brentwood")
    dash.add_argument("--library", default="route-library")
    dash.add_argument("--out", required=True)
    pub = sub.add_parser("publish", help="apply review decisions through the publication gate")
    pub.add_argument("--centre", default="brentwood")
    pub.add_argument("--library", default="route-library")
    pub.add_argument("--decisions", required=True)
    pub.add_argument("--ios-resources", help="also export published routes to the iOS app bundle")
    rv = sub.add_parser("review", help="reviewer pass over Ready for Review routes; writes approvals and a report")
    rv.add_argument("--libraries", nargs="+", required=True, help="library ids, e.g. stafford stafford-motorcycle")
    rv.add_argument("--library", default="route-library")
    rv.add_argument("--max", type=int, default=None, help="cap per set (default: per-vehicle target)")
    rv.add_argument("--reviewer", required=True)
    rv.add_argument("--delegated-by", required=True)
    rv.add_argument("--decisions-out", required=True)
    rv.add_argument("--report-out", required=True)
    pa = sub.add_parser("publish-all", help="gate every library named in a decisions file; export them all to the app")
    pa.add_argument("--library", default="route-library")
    pa.add_argument("--decisions", nargs="+", required=True, help="one or more decision files")
    pa.add_argument("--ios-resources", required=True)
    cen = sub.add_parser("centres", help="UK test centre registry: check, look up and complete")
    cen.add_argument("action", choices=["check", "lookup", "complete", "summary"])
    cen.add_argument("--postcode", help="lookup: list the GOV.UK finder results near this postcode")
    cen.add_argument("--file", help="complete: the region file in route-library/centres/")
    cen.add_argument("--ids", nargs="*", help="complete: only these centre ids, space- or comma-separated (also re-checks completed ones)")
    cen.add_argument("--hint", nargs="*", default=[], help="complete: id=POSTCODE to search from for a centre")
    args = p.parse_args(argv)

    if args.cmd == "generate":
        from .mapbox import Mapbox
        from .vehicles import get as vehicle_of
        vehicle = vehicle_of(args.vehicle)
        mapbox = Mapbox(os.environ.get("MAPBOX_PUBLIC_TOKEN", ""), options=vehicle.mapbox_options())
        centre = g.centre_for_generation(args.centre, vehicle)
        # Free OpenStreetMap through roads for via points; Tilequery only where none is near.
        roads = osm.via_roads(tuple(centre["approximate"]), vehicle.max_radius + 1500)
        library_id = vehicle.library_id(args.centre)
        written = False
        first, count = 1, args.count
        if args.more:
            numbers = [int(r["id"].rsplit("-g", 1)[1]) for r in library.load_routes(args.library, library_id)]
            first, count = max(numbers, default=0) + 1, args.more
        try:
            generated = g.generate(mapbox, args.centre, count=count, only=set(args.only or []), attempt=args.attempt,
                                   vehicle=vehicle, roads=roads, first=first)
            hgv.attach(generated, vehicle)
            existing = [r for r in library.load_routes(args.library, library_id) if r["id"] not in {d["id"] for d in generated["drafts"]}]
            routes = g.validate_all(mapbox, generated, existing=[r for r in existing if "geometry" in r])
            index = library.write(args.library, generated, routes, mapbox.log)
            written = True
        finally:
            # Requests spent on a failed run still count against the monthly budget.
            if not written:
                library.append_log(args.library, library_id, mapbox.log)
        summary = {k: sum(1 for r in index["routes"] if r["classification"] == k)
                   for k in ("ready_for_review", "needs_investigation", "rejected")}
        print(json.dumps({"centre": args.centre, "library": library_id, "vehicle": vehicle.key, "routes": len(index["routes"]),
                          **summary, "mapboxRequests": len(mapbox.log), "osmViaRoads": roads is not None}))
    elif args.cmd == "revalidate":
        from .mapbox import Mapbox
        from .vehicles import get as vehicle_of
        index = json.loads((pathlib.Path(args.library) / args.centre / "library.json").read_text())
        vehicle = vehicle_of(index["centre"].get("vehicle", "car"))
        mapbox = Mapbox(os.environ.get("MAPBOX_PUBLIC_TOKEN", ""), options=vehicle.mapbox_options())
        written = False
        try:
            generated = hgv.attach(g.revalidation(mapbox, index, library.load_routes(args.library, args.centre)), vehicle)
            routes = g.validate_all(mapbox, generated)
            index = library.write(args.library, generated, routes, mapbox.log)
            written = True
        finally:
            if not written:
                library.append_log(args.library, args.centre, mapbox.log)
        summary = {k: sum(1 for r in index["routes"] if r["classification"] == k)
                   for k in ("ready_for_review", "needs_investigation", "rejected")}
        print(json.dumps({"centre": args.centre, "revalidated": len(routes), **summary, "mapboxRequests": len(mapbox.log)}))
    elif args.cmd == "basemap":
        routes = library.load_routes(args.library, args.centre)
        lines = [geo.decode_polyline(r["geometry"]) for r in routes if "geometry" in r]
        data = osm.basemap(osm.bbox_of(lines))
        index = json.loads((pathlib.Path(args.library) / args.centre / "library.json").read_text())
        try:
            data["testCentreCandidates"] = osm.test_centre_candidates(tuple(index["centre"]["approximate"]))
        except RuntimeError as error:
            data["testCentreCandidates"] = {"error": str(error)}
        (pathlib.Path(args.library) / args.centre / "basemap.json").write_text(json.dumps(data, separators=(",", ":")))
        print(json.dumps({"roads": len(data["roads"]), "bbox": data["bbox"]}))
    elif args.cmd == "budget":
        from . import batch
        month, used = batch.month_usage(args.library)
        window, recent = batch.window_usage(args.library)
        print(json.dumps({"month": month, "used": used, "window": window, "usedInWindow": recent,
                          "cap": batch.cap(), "freeMonthly": batch.FREE_MONTHLY}))
        if args.vehicle:
            ok, detail = batch.room_for(args.vehicle, args.library)
            print(detail)
            if not ok:
                return 3
    elif args.cmd == "batch":
        from . import batch
        results = batch.run_batch(args.file, jobs=args.jobs, library=args.library)
        for r in results:  # OpenStreetMap review maps, one at a time to be polite to Overpass
            if r["status"] == "generated":
                try:
                    main(["basemap", "--centre", r["library"], "--library", args.library])
                    r["basemap"] = True
                except Exception as error:  # the routes stand without a review map
                    r["basemap"] = f"failed: {error}"[:200]
        month, used = batch.month_usage(args.library)
        window, recent = batch.window_usage(args.library)
        out = {"results": results, "month": month, "used": used, "window": window, "usedInWindow": recent,
               "cap": batch.cap()}
        pathlib.Path(args.out).write_text(json.dumps(out, indent=1))
        print(json.dumps({k: sum(1 for r in results if r["status"] == k) for k in ("generated", "failed", "skipped_budget")}
                         | {"used": used}))
    elif args.cmd == "dashboard-data":
        base = pathlib.Path(args.library) / args.centre
        index = json.loads((base / "library.json").read_text())
        published = json.loads((base / "published.json").read_text()) if (base / "published.json").exists() else {"published": [], "refused": []}
        out = pathlib.Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{args.centre}.json").write_text(json.dumps(
            {"library": index, "routes": library.load_routes(args.library, args.centre), "published": published}, separators=(",", ":")))
        if (base / "basemap.json").exists():
            (out / f"{args.centre}-roads.json").write_text((base / "basemap.json").read_text())
        print(json.dumps({"routes": len(index["routes"]), "out": str(out)}))
    elif args.cmd == "centres":
        if args.action == "check":
            records = centres.load()
            problems = centres.check(records)
            for problem in problems:
                print(problem)
            print(json.dumps({"centres": len(records), "problems": len(problems)}))
            return 1 if problems else 0
        if args.action == "summary":
            records = centres.load()
            by = {}
            for r in records:
                by.setdefault(r["_file"], {}).setdefault(r["status"], 0)
                by[r["_file"]][r["status"]] += 1
            print(json.dumps({"files": by, "generationReady": sum(centres.generation_ready(r) for r in records)}, indent=1))
        elif args.action == "lookup":
            print(json.dumps(centres.finder_lookup(args.postcode), indent=1))
        elif args.action == "complete":
            hints = dict(h.split("=", 1) for h in args.hint)
            centres.complete(pathlib.Path(centres.REGISTRY) / args.file, ids={i for arg in args.ids or [] for i in arg.split(",") if i}, hints=hints)
    elif args.cmd == "review":
        decisions, lines = [], []
        for lib in args.libraries:
            index = json.loads((pathlib.Path(args.library) / lib / "library.json").read_text())
            routes = library.load_routes(args.library, lib)
            result = review.choose(routes, index["centre"], args.max or review.MAX_PER_VEHICLE.get(index["centre"].get("vehicle", "car"), 6))
            decisions += review.decision_records(result, args.reviewer, args.delegated_by)
            chosen = [d for d in result if d["approve"]]
            lines.append(f"## {index['centre']['name']} ({index['centre'].get('vehicle', 'car')}, `{lib}`)")
            lines.append(f"{len(chosen)} approved of {sum(1 for r in routes if r['classification'] == review.READY)} "
                         f"Ready for Review ({len(routes)} generated).")
            for d in result:
                r = d["route"]
                mark = "approved" if d["approve"] else "not chosen: " + "; ".join(d["reasons"])
                lines.append(f"- `{r['id']}` {r['title']}, {round(r['durationSeconds'] / 60)} min, score {r.get('score')}: {mark}")
            lines.append("")
        pathlib.Path(args.decisions_out).write_text(json.dumps(decisions, indent=1) + "\n")
        pathlib.Path(args.report_out).write_text("\n".join(lines))
        print(json.dumps({"libraries": len(args.libraries), "approved": len(decisions)}))
    elif args.cmd == "publish-all":
        decisions = [d for f in args.decisions for d in json.loads(pathlib.Path(f).read_text())]
        libs = sorted({d["routeId"].rsplit("-g", 1)[0] for d in decisions})
        everything, refused_all = [], []
        for lib in libs:
            published, refused = publish.gate(library.load_routes(args.library, lib), decisions)
            out = {"centre": lib, "published": [{"id": i["route"]["id"], "version": i["route"]["version"],
                                                 "contentHash": i["route"]["contentHash"], "approval": i["approval"]}
                                                for i in published], "refused": refused}
            (pathlib.Path(args.library) / lib / "published.json").write_text(json.dumps(out, indent=1))
            everything += published
            refused_all += refused
        registry = {r["id"]: r for r in centres.load()}
        catalogue = publish.export_catalogue(everything, registry, args.ios_resources)
        print(json.dumps({"libraries": len(libs), "published": len(everything), "refused": refused_all,
                          "catalogueCentres": len(catalogue["centres"]), "catalogueRoutes": len(catalogue["routes"])}))
    elif args.cmd == "publish":
        routes = library.load_routes(args.library, args.centre)
        decisions = json.loads(pathlib.Path(args.decisions).read_text())
        published, refused = publish.gate(routes, decisions)
        index = json.loads((pathlib.Path(args.library) / args.centre / "library.json").read_text())
        out = {"centre": args.centre, "published": [{"id": i["route"]["id"], "version": i["route"]["version"],
                                                      "contentHash": i["route"]["contentHash"], "approval": i["approval"]} for i in published],
               "refused": refused}
        (pathlib.Path(args.library) / args.centre / "published.json").write_text(json.dumps(out, indent=1))
        if args.ios_resources:
            publish.export_ios(published, index["centre"], args.ios_resources)
        print(json.dumps({"published": len(published), "refused": refused}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
