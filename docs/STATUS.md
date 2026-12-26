# Account and prototype status — 20 October 2026

| Service | Existing/new | Access verified | Completed | Blocked / approval needed | Evidence / next action |
| --- | --- | --- | --- | --- | --- |
| GitHub | Existing account, new private Routes repo | Yes | Isolated repo and prototype branch; native pilot source | Full native app compile and setup-screen launch passed; actual iPhone navigation pending | RealAyd/driving-practice-routes, branch prototype/brentwood-ios |
| Mapbox | Existing | Yes | Account drivingpracticetestroutes; DP 1 secret token verified; only Downloads:Read secret scope selected | Budget alerts and runtime token provisioning not verified; charges require approval | SDK code accepts public pk. token on device; secret not copied |
| RevenueCat | New separate project in existing account | Yes | Driving Practice Routes project created | Test Store/products and integrations pending | Project 08ff5d5d |
| Apple / App Store Connect | Existing | Yes | Account and agreements inspected | Signing certificate/profile and signed TestFlight upload pending | New app 6824964162; approved bundle com.drivingtestroutespractice.app registered; agreement warning cleared |
| Google Play | Existing | Yes | Existing production apps inspected | Routes record and final package ID pending | Existing applications unchanged |
| Google Cloud | Existing login expected | No | Direct page could not load in cloud browser | Access and service account pending | Recheck when Android billing is needed |
| Stripe | Existing per owner | No | No changes | Live connection requires owner authorization | Defer full billing until navigation works |
| Host/domain | Existing per owner | No | No changes | Provider still unidentified | Audit existing website infrastructure |
| Backend/auth | Existing per owner | No | No changes | Provider still unidentified | Reuse existing infrastructure if suitable |
| Support email | Existing per owner | No | No changes | Provider/access unverified | Audit before public launch |

## Implementation evidence

- Native SwiftUI and Mapbox Navigation SDK app source prepared for iPhone, with simulated and live-location modes.
- Pure Swift geometry/recovery package compiles and its automated tests run on Linux Swift 6.0.3. Test results are separate from full iOS validation.
- Full Apple SDK build passed on GitHub macOS with Xcode 26.3 at commit 33cea84ee0eada229da40808de8ae42da802dbf1. Setup screen launched on iPhone 17 Pro Max simulator, iOS 26.2. Live Mapbox route requests, GPS and voice were not exercised by this launch check. Actual iPhone navigation remains pending.
- Manual-only GitHub Actions workflow dispatched after verifying 0/2,000 included minutes used. The final run passed both jobs: https://github.com/RealAyd/driving-practice-routes/actions/runs/39422604989. No build signing or store upload occurred.
- Draft Brentwood route uses nine OpenStreetMap seed nodes on Warley Hill/Eagle Way. Exact route geometry is requested and validated in the app; current road restrictions and start/finish safety remain to be reviewed.
- Apple identifier `com.drivingtestroutespractice.app` registered and App Store Connect record `6824964162` created with the confirmed name, English (U.K.) and SKU `DTRP-IOS-001`. Source identifier and team updated; no signed archive, subscription or live payment connection created.

## Native signing automation follow-up

Prepared a manual-only TestFlight workflow for existing app 6824964162, team QSS3H4SFQS, bundle com.drivingtestroutespractice.app. It is opt-in after existing tests, uses a temporary keychain and existing certificate, and can create only this app's provisioning profile. The supplied Apple signing/API credentials and an approved App Store icon are still missing from this session; GitHub secret inventory was denied HTTP 403. No Apple signing credential, profile, certificate, public distribution or TestFlight upload was created here. Detailed handoff: [NATIVE_TESTFLIGHT_CI.md](NATIVE_TESTFLIGHT_CI.md).

## Missed-turn recovery evidence — 21 October 2026

Native simulator run https://github.com/RealAyd/driving-practice-routes/actions/runs/39641302205 (commit 5141598) passed a synthetic rehearsal on mapped Mapbox geometry. CI recomputed every step itself from the retained geometry and per-second samples, rather than trusting the app's own milestones:

- Wrong turn: left Warley Hill at the mapped Woodman Road junction; stayed within the original 30 m corridor until then. Mapbox's own off-route state, now the same input live GPS uses, fired only at 40–42 s on Woodman Road.
- Deviation confirmed at 42 s, 63 m past the junction and 55 m from the original route.
- Connector to original checkpoint 3: Woodman Road → Queen Street → Albert Street → Warley Hill (674 m, no U-turn manoeuvre, sharpest bend 124°). The vehicle stayed on it throughout.
- Rejoined original section 4 at 125 s, 10 m from checkpoint 3. Sections 4–8 were then driven in order to the finish (16 m from endpoint) at 329 s; one skipped range recorded.

Still outstanding: physical iPhone GPS, spoken guidance, real-road missed-turn recovery and start-from-current-location validation. After rejoin, the banner shows a generic "Continue on the original practice route" until the next SDK instruction arrives; visual banner instructions are not yet wired.

TestFlight build 6 (commit 54acb3f) was uploaded to existing app 6824964162 by https://github.com/RealAyd/driving-practice-routes/actions/runs/39642965557. The upload was gated on that run's own core tests and independently validated simulator recovery. Apple processing and tester availability still need checking in App Store Connect. Nothing was submitted for review or public release.

That gating run received a different legal connector from Mapbox: Woodman Road → round Hampden Crescent → back along Woodman Road → Warley Hill (1,103 m, no U-turn manoeuvre). It then rejoined 7 m from checkpoint 3 and completed. Connector choice varies between requests; whether a residential loop back along the wrong road is acceptable for learners is an open product decision.

Physical iPhone, 21 October 2026 (build 6, reported by the owner): the synthetic missed-turn rehearsal completed on the device with all four milestones (18:50 approaching the rejoin, 18:54 "Practice route complete · 7 sections driven · 1 skipped ranges"). Positions were synthetic, not the phone's GPS. Separately, live GPS mode obtained a fix and correctly refused to start away from the Warley Hill start. The connector's arrival instruction reads "You have arrived at Rejoin practice route." about 70 yards before rejoining; that wording should be revised.

## Build 7 — guidance to the start (21 October 2026)

Uploaded to existing app 6824964162 from commit 9d7f18b by https://github.com/RealAyd/driving-practice-routes/actions/runs/39651518797. The upload was gated on that run's own validation. Nothing was submitted for review or public release.

- Live GPS practice no longer refuses to start away from Warley Hill. Beyond 50 m (up to 25 km) the app guides the car to the start, labelled "Driving to the start · not part of practice". Practice begins automatically on reaching the start heading south.
- Simulator, independently validated: the rehearsal started on Brook Street (A1023), 1.9 km away. It followed a 2.4 km Mapbox approach (A1023 → Kavanaghs Road → Warley Hill, no U-turn, no reroutes) and practice began 6 m from the start at 176 s. The existing Woodman Road missed-turn recovery then passed again, finishing at 506 s.
- The rejoin destination now reads "You have arrived at your practice route."

Outstanding: the approach, spoken guidance and missed-turn recovery on a physical iPhone with real GPS. After arrival and after rejoin, the banner shows a generic line until the next SDK instruction arrives.

## App structure (21 October 2026, not yet uploaded)

Modelled on the tab structure the owner supplied as a reference; no routes, names, artwork or branding were copied.

- Tabs: Test Centres (search, nearest first), My Routes (saved centre and on-device practice history), Menu (navigation settings, missed-turn explainer, data summary, history reset, Pilot testing).
- Centre page with route filters (all, to practise, completed) and completion badges. Route page with Mapbox map, distance, time, history, Navigate after a parked-safely confirmation, previous/next arrows and a settings sheet.
- Settings: Standard 2D or 3D, satellite, dark map, spoken directions, speed-limit reminder, miles or kilometres. The drive screen adds a speed-limit sign with a tolerant spoken reminder, and shows the SDK's banner instruction.
- TestFlight archives embed the existing public Mapbox token from CI.

Validation: commit aa59804 compiled and passed run https://github.com/RealAyd/driving-practice-routes/actions/runs/39658494564. That run screenshotted each new screen and independently verified the approach and missed-turn recovery again.

Commit 2e573dc then silenced "You will arrive at Warley Hill checkpoint N" in banners and speech, since internal checkpoints are not destinations, and made the app speak the filtered instructions itself. It has 41 passing core tests but has NOT been compiled or validated on Xcode. Run https://github.com/RealAyd/driving-practice-routes/actions/runs/39661141870 was refused by GitHub before starting: "recent account payments have failed or your spending limit needs to be increased". Build 8 cannot be produced until GitHub Actions billing is resolved.

## Build 8 — new app structure (21 October 2026)

Actions billing was resolved by the owner. Validation run https://github.com/RealAyd/driving-practice-routes/actions/runs/39675747472 compiled commit 2e573dc's guidance fix (as part of 50d4994) and screenshotted the new screens. It then independently verified the approach and the missed-turn recovery, with no checkpoint-arrival banner. Build 8 was uploaded from commit 50d4994 by https://github.com/RealAyd/driving-practice-routes/actions/runs/39677754657, gated on that run's own validation. It is the first TestFlight build with the embedded public Mapbox token. Nothing was submitted for review or public release.

## Build 9 — missed-turn announcements (22 October 2026)

Owner's device rehearsal on build 8: after the wrong turn only "Drive east on Woodman Road…" was heard. Cause: the deviation message was stopped when the connector was accepted within the same second, and each direction also interrupted speech. There was no rejoin message.

Fixed in 9099269. "You've missed a turn. Finding a way back to your practice route.", "You're back on your practice route.", the start-reached message and route completion are priority messages; directions queue behind them. The drive screen shows an orange "Missed turn" label during recovery. Rehearsal reports now log each spoken message and whether it finished or was cancelled. CI fails if the missed-turn or back-on-route message is missing or cut off.

Validated by https://github.com/RealAyd/driving-practice-routes/actions/runs/39689486154: missed-turn message at 216 s and back-on-route at 299 s, both spoken in full. Uploaded as build 9 by https://github.com/RealAyd/driving-practice-routes/actions/runs/39691107093. Simulator speech completion is evidence of the app's speech logic, not of audibility on a phone; that still needs the owner's listening test.

Owner device check, build 9 (22 October 2026): during the synthetic missed-turn rehearsal the phone said "You've missed a turn" followed by "Finding a way back to your practice route", then the connector directions. The back-on-route message on the device is not yet confirmed. Positions were synthetic; real-road GPS recovery is still outstanding.

## Route generation and approval proof of concept (22 October 2026, branch `route-library`)

Process and rules: [ROUTE_LIBRARY.md](ROUTE_LIBRARY.md).

- Implemented and tested: `routegen` generator, validator, versioned library, revalidation and publication gate. 18 Python tests, run in CI on every push to the branch.
- Real output: Brentwood batch v1.2 (generator 1.2) from Mapbox Directions on 22 October 2026, 435 Mapbox requests in the free tier. 15 candidates: 4 Ready for review, 7 Needs investigation (mostly live Mapbox roadworks), 4 Rejected (U-turns, motorway-junction flag, 38% self-repetition). Stored in `route-library/brentwood/`.
- Dashboard: private claude.ai page https://claude.ai/artifact/Kffh9LXv8xBPh3X56ozEV3. It has an OpenStreetMap street map, evidence, approve/reject/request changes/suspend/regenerate, batch approval and decision history. Decisions are writable only by the owner; an Editor-level test write was refused by the server.
- App: generated candidate g14 loaded in the native navigation engine in a simulator test build (17 checkpoints accepted, 16 sections, ready), labelled "Test only · not approved" (https://github.com/RealAyd/driving-practice-routes/actions/runs/39852832744). The Woodman Road recovery proof still passed in the same run. The release packaging check refuses test-only and unapproved generated routes.
- Not yet done: no route approved, published or in a TestFlight build; nothing road-verified. Published routes reach the app through the bundle at build time; a live remote library needs public hosting (not set up).

## Recovery from a moving car, connector quality (4 December 2026, not uploaded)

Audit of build 9's recovery for a real drive found three faults the synthetic rehearsal hid, because the rehearsal held the car still while Mapbox calculated the connector:

1. **Moving car rejected.** A connector was accepted only if its first point was within 30 m of the car. At 30 mph a car covers 30 m in about 2 s, so any normal response time would have rejected a valid connector on the road. Now the car is projected onto the connector's opening 250 m and accepted part-way along it (heading within 60° when moving, at least 30 m left). Commit 7b61c51.
2. **Unanswered route requests stalled recovery and the approach forever.** Mapbox's routing call waits for a native callback with no timeout, and cancelling the task does not end the wait. CI run https://github.com/RealAyd/driving-practice-routes/actions/runs/47410270669 failed this way: deviation confirmed, then nothing. Requests are now made one at a time, each raced against a 12 s limit; a timed-out or failed request is logged and the next checkpoint tried, then the app holds and says no connection was found. The approach request has the same limit. Commit 2c398b4.
3. **Connector arrival speech.** "You will arrive at your practice route" was spoken before rejoining. It is now suppressed while connecting, so "You're back on your practice route" is the only rejoin message. Commit 7b61c51.

**Connector quality.** A legal connector with no U-turn can still loop through a residential street and back along the wrong road. Every candidate is now scored: duration, plus 0.25 s per metre driven back along road already used (the car's recent trail or the connector itself), 0.5 s per metre against the practice route, and 0.1 s per metre of practice route skipped. The lowest score wins. Every candidate, with its roads, metres retraced and outcome, is in the test report.

**Evidence from real road drives.** Reports now include the app version and build, route id, every speech message with its outcome, and the connector candidates, on every drive, not only rehearsals. They still exclude GPS positions and the token. The passenger-operated road procedure is [ROAD_ACCEPTANCE_TEST.md](ROAD_ACCEPTANCE_TEST.md).

**CI** (all with upload off, build number blank):

- https://github.com/RealAyd/driving-practice-routes/actions/runs/47410270669 (7b61c51): failed, the stall above.
- https://github.com/RealAyd/driving-practice-routes/actions/runs/47413970392 (2c398b4): passed. Mapbox offered only the Hampden Crescent loop (about 290 m retraced) to all three checkpoints ahead. Responses arrived within a second, so movement during planning was not exercised.
- https://github.com/RealAyd/driving-practice-routes/actions/runs/47416748814 (9ad951e): passed. The rehearsal now keeps driving the wrong road during a 3 s simulated network delay, and CI fails unless the car moved at least 25 m. It moved 36 m and was accepted 36 m along the connector. Mapbox offered Woodman Road → Queen Street → Albert Street → Warley Hill (674 m, 0 m retraced, score 160) and ranked it above the two longer candidates. Missed-turn message at 216 s, back-on-route at 297 s, both spoken in full; finish at 501 s, 16 m from the endpoint.

CI now also recomputes, from the retained geometry, the metres the chosen connector retraces, and fails if the app's figure differs by more than 60 m or if the chosen candidate was not the lowest-scored one.

**Not established.** Recovery on real roads with the phone's GPS; that speech is audible in the car; the back-on-route message on the phone. Simulator speech completion is not audibility. Connector choice depends on what Mapbox returns, which differed between two runs an hour apart.

**Next build.** Builds 1–9 have been used by earlier uploads, so 10 is the likely next number. App Store Connect must be checked before upload. No upload has been made; it awaits the owner's approval.

## Build 10 — reviewed routes at 63 centres (23 December 2026)

The owner asked for a review and a TestFlight build, and chose the scope: premium-requested and simulator centres, car
and motorcycle, up to 6 routes per centre, with Claude recording the approvals on the owner's behalf.

- **Review:** `routegen/review.py`, record in [route-library/reviews/2026-12-23-report.md](../route-library/reviews/2026-12-23-report.md).
  456 routes approved across 88 libraries; all passed the publication gate (owner-delegated approval of that exact
  version, Ready for Review, every check passed or non-blocking, checks under 14 days old). 29 libraries were
  re-checked first (3,027 Mapbox requests).
- **App catalogue:** 63 centres and 457 routes (329 car, 127 motorcycle, plus the hand-built Brentwood pilot).
  Motorcycle routes are labelled as such. Every generated route shows "approved, not field verified". Lorry routes are
  not included; the app cannot navigate them yet.
- **Recovery:** this build also carries the moving-car recovery work above (first build to include it).
- **Build number:** the upload now checks App Store Connect for every existing build of the app before signing, and
  refuses a number that is not above all of them.
- **Not established:** no route has been driven; positions of centres are published map positions, not surveyed
  entrances. Mapbox may route between checkpoints differently on the day (roadworks, closures).

**Uploaded as build 10** from commit 799fffe by https://github.com/RealAyd/driving-practice-routes/actions/runs/51282273800 (attempt 2; attempt 1's core-test job was cancelled because no macOS runner became available, and nothing was signed).
- **Build number:** before signing, App Store Connect listed builds 1–9 for app 6824964162, and the guard accepted 10.
- **Checks before upload:**
  - Swift core and Python tests passed.
  - The simulator build proved the missed-turn recovery.
  - Screenshots show the 63-centre catalogue, with Brentwood's routes labelled "Approved · not road-verified".
- **Apple:** validation and upload succeeded (1 warning). Apple processing and tester availability still need checking in App Store Connect. Nothing was submitted for review or public release.
- **Known cosmetic issue:** motorcycle routes show the car icon. Their names start "Motorcycle ·". To be fixed in the next build.

## Build 11 preparation — lorry routes and sign-in (23 December 2026, not uploaded)

- **Lorry navigation.** Route seeds carry the vehicle profile the route was checked with. The app routes with it everywhere: the route, the approach to the start and missed-turn connectors.
  - Cars and motorcycles avoid motorways.
  - Lorries may use motorways and send Mapbox `max_height` 4.0 m, `max_width` 2.55 m and `max_weight` 18 t.
- **Lorry routes.** 20 reviewed lorry routes at 4 priority centres, added by owner decision ([review](../route-library/reviews/2026-12-23-lorry-report.md)). The catalogue now has 63 centres and 477 routes. Route rows show a car, motorcycle or lorry symbol.
- **Sign in with Apple and Google.** Accounts stay on the device (owner decision), with sign-out and deletion from the phone. Signing enables Sign in with Apple on this App ID and requires the entitlement in the profile. The Google button appears only when an iOS OAuth client ID is configured. The packaging check refuses an upload until it is set.
- **CI.** https://github.com/RealAyd/driving-practice-routes/actions/runs/51340394291 (fdb2fa4, upload off) passed:
  - Swift core tests, including the new vehicle and account tests.
  - The simulator build with GoogleSignIn 10.1.0.
  - Missed-turn recovery: rejoined at 299 s, all three messages spoken.
  - UI screenshots, including the Account screen with Sign in with Apple. The Google button is hidden because no client ID is set.
- **Not established:**
  - Real sign-in on a device.
  - That the App Store Connect API key can enable the capability; this is checked at upload.
  - Lorry navigation on a real road.
- **Blocked:** the owner's Google iOS client ID.
- **New icon and name (owner approved 25 December 2026).** The app icon is the new logo: a teal road shaped like a map pin, with a learner plate and a tick, on navy ([design/logo](../design/logo/README.md)). The app is renamed Driving Practice Test Routes in `product.json`, which sets the iPhone name and in-app title. The App Store Connect record keeps the old name until the owner changes it there. The packaging check now reads the name from `product.json`. Checked in https://github.com/RealAyd/driving-practice-routes/actions/runs/51866554913 (50b7100, upload off): Swift core tests, the simulator build with the new icon, and missed-turn recovery (rejoined at 298 s, finished at 502 s) passed. The home-screen name and icon are not visible in the simulator screenshots; the packaging check confirms the name in Info.plist and the icon in the asset catalog.
