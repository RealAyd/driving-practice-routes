# Brentwood native navigation pilot

## Implemented

Native SwiftUI interface and Mapbox Navigation Core 3.27.3 / Maps 11.27.3. The SDK supplies driving routes, map matching, map rendering, visual maneuver instructions, and local speech. Native location and audio background modes are declared. A real iPhone is required to assess lock-screen audio and GPS behavior.

The draft route runs south on Warley Hill then east along Eagle Way. Its nine seed checkpoints are selected from OpenStreetMap road nodes, with bearings derived from the adjacent nodes. They are not advertised as examiner routes. Exact navigable geometry and instructions are fetched from Mapbox when the user prepares the route. A checkpoint snapping more than 25 m from its seed fails preparation. The driver must inspect the route before a supervised test. Current restrictions, closures and suitable start/finish stopping places remain unverified.

## Getting to the start

Live GPS practice can begin anywhere within 25 km. Within 50 m of the start it begins directly. Otherwise the app requests a separate Mapbox route to the start that arrives in the route's direction without a U-turn, labelled "Driving to the start · not part of practice". Sustained off-route on that approach requests a new one. If none is acceptable, guidance pauses and the driver may make their own way. Practice begins only after two consecutive moving fixes at the start, or on the first 120 m of the route, in its driving direction. No progress, checkpoint or skipped range is recorded during the approach.

## Recovery contract

1. Retain the original `NavigationRoutes` value and leg geometries for the entire session. Disable SDK automatic rerouting, faster routes, route refresh and alternative switching. Core progression controls leg changes explicitly.
2. Validate recent raw GPS fixes: horizontal accuracy at most 25 m and age at most 8 seconds. Reject duplicate timestamps. Search only a bounded forward window so repeated geometry cannot jump progress around a loop.
3. Confirm a deviation using at least three accurate fixes over five seconds. Either geometric deviation/wrong direction or the SDK's off-route classification can trigger it; the latter helps on nearby parallel roads.
4. Mute and interrupt old guidance while planning. Ask Mapbox for a driving connector to one of the next three eligible original leg boundaries, at least 100 m ahead and leaving at least 200 m of original route. Never use the final destination as a fallback shortcut.
5. Constrain departure and approach headings, avoid motorway/ferry/toll/restricted routes, reject U-turn maneuvers, excessive snapping, a stale start and reverse approach. Routing uses Mapbox's road rules; this does not guarantee that every real-world restriction is current.
6. A connector is a temporary route. Two consecutive accurate, moving fixes are required before switching the SDK back to the saved original route at the selected leg index: each must be either within 22 m of the rejoin point near the connector's end in the original route direction, or matched within 20 m to the first 150 m of the target leg in its driving direction (once the connector is nearly complete, or if the driver reached the route by their own legal way). This rejoin evidence takes precedence over SDK off-route, which is measured against the connector and is expected beyond its destination. Record the skipped distance range without counting those sections as completed.
7. A second deviation during a connector triggers a new attempt while retaining the original geometry and original progress history. A failed request pauses guidance and retries no sooner than 20 seconds with a recent fix. End practice cancels late responses.

The custom map/guidance interface deliberately owns route completion, so arrival at the connector endpoint cannot open an end-of-trip screen. Voice remains the SDK's local speech implementation.

## Limits to validate

- Recovery selects leg boundaries, not every possible point along the route. This can skip a substantial section; the event report records it.
- On the last leg, there may be no eligible forward checkpoint. Guidance then pauses rather than routing directly to the finish. A richer reviewed rejoin-point library is future work.
- Geometric thresholds are pilot values. Parallel roads, roundabouts, junction crossings, tunnels, GPS drift and high-speed traffic need field validation. SDK map matching is an additional signal, not proof of the correct carriageway.
- The core's bounded progress window can reject valid recovery after an extended GPS outage. This intentionally favors pausing guidance over inventing route progress.
- No offline connector computation is implemented. Network failures preserve the original route and pause guidance.
- Standard SDK simulation follows the route. It does not prove missed-turn recovery on a real road; deterministic core tests and the iPhone deviation cases cover different aspects.
- No subscription, authentication backend, route library, CarPlay or Android implementation is included in this first iPhone milestone.

## Credentials and evidence

The public runtime token is entered on the device and stored in Keychain, never written to source or reports. The app rejects `sk.` tokens. No precise GPS trace is exported by our event report; it records elapsed event times, leg numbers, completed sections and skipped ranges. Mapbox receives location for the native navigation service when a live session runs; its SDK privacy/telemetry requirements must be reviewed before release.

Source references:

- https://github.com/mapbox/mapbox-navigation-ios/tree/v3.27.3
- https://docs.mapbox.com/ios/navigation/guides/install/
- https://docs.mapbox.com/api/navigation/directions/
- https://www.openstreetmap.org/copyright
- https://www.openstreetmap.org/way/49796262
- https://www.openstreetmap.org/way/49218145
- https://www.openstreetmap.org/way/5930543
- https://www.openstreetmap.org/way/176061298
- https://www.openstreetmap.org/way/25894974

Public SDK installation documentation and the repository README differ on download-token requirements. Try the pinned stable package without a secret first; if a dependency requires authentication, place only `Downloads:Read` in a local `.netrc` or protected build secret. Never log it or embed it into an app.
