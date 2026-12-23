# iPhone acceptance record

For the first real-road missed-turn test, follow [ROAD_ACCEPTANCE_TEST.md](ROAD_ACCEPTANCE_TEST.md). The build-and-prepare steps below predate TestFlight and the embedded token; the case table remains the wider checklist.

Status: not yet executed. Use an iPhone 14 Pro Max if available. Record iOS version, build commit, date, mode and pass/fail for each case. Keep the driver free of phone interaction.

## Build and prepare

1. On a Mac with Xcode 26.3 or later, open `ios/RoutesPilot.xcodeproj`. Resolve the pinned SDK packages. Simulator builds use an unregistered placeholder and no Apple account changes.
2. Compile the simulator target. Confirm the public token entry, route preparation, map, native turn instructions and local speech. Confirm wrong or secret tokens fail without disclosing them.
3. For an actual iPhone, obtain approval for a development identifier and signing setup. Put local signing values in ignored `ios/Local.xcconfig` or configure the target in Xcode. No signing credentials are provided in this repository. No TestFlight build or app record has been created.
4. Inspect the full route on the preview and physically review restrictions/closures and legal start/finish stopping positions. Adjust the draft before any unsuitable maneuver is tested.
5. Enter the public token on the device. Choose iPhone GPS, enable Precise Location and review the location disclosure. Begin only while safely parked. Within 50 m of the seed start, practice begins directly; elsewhere the app first guides the car to the start.

## Cases

| Case | Expected result | Result |
| --- | --- | --- |
| Start away from the route (e.g. 1–2 km) | "Driving to the start" guidance to Warley Hill heading south; no practice progress until arrival; practice begins automatically and announces it | Pending |
| Ignore the approach guidance | New approach route after sustained off-route; practice still begins on reaching the start heading south | Pending |
| Entire original route | All sections driven, speech timely, GPS follows road, zero skipped ranges | Pending |
| Miss a turn early | Old guidance pauses, connector joins ahead with correct direction, original route resumes | Pending |
| Miss a turn midway | Same, with skipped distance recorded and no finish shortcut | Pending |
| Miss another turn on connector | New attempt preserves original geometry/history | Pending |
| Pass near an earlier/later section | No jump backward or around loop geometry | Pending |
| Opposite direction near rejoin point | Does not mark rejoined until moving correctly | Pending |
| Last-leg deviation | Pauses if no eligible remaining checkpoint | Pending |
| Poor GPS / Precise Location off | Preparation or guidance pauses; no invented progress | Pending |
| Signal loss then recovery | Reacquires locally without a large progress jump | Pending |
| Connector request fails / no network | Safe hold, bounded retry, no route rewrite | Pending |
| Lock screen / background for several minutes | Location and spoken instructions continue appropriately | Pending |
| Phone call / Bluetooth / audio interruption | No competing or stale instructions; audio resumes appropriately | Pending |
| End during a network request | No late connector restarts navigation | Pending |
| Export report | Event times, completed/skipped sections; no token or GPS trace | Pending |

The standard Mapbox simulation can verify normal instructions and UI. Missed-turn recovery requires the core tests plus controlled GPS replay or supervised device testing. Do not mark the full milestone passed from simulation alone.
