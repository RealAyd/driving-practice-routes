# Route library: generate, validate, review, publish

Development branch: `route-library`. The working iOS branch `ci/native-testflight`
and existing TestFlight builds are not changed until integration is validated.

## Flow for a test centre

Centres come from the UK test centre registry: see [TEST_CENTRES.md](TEST_CENTRES.md).

Select centre → generate candidates → automatic validation → review exceptions →
approve eligible routes → publication gate → app build → monitor (revalidate).

1. **Generate** (GitHub Actions, `.github/workflows/route-library.yml`): push a
   commit to `route-library` whose message contains `[generate]`. To regenerate
   particular routes: `[generate brentwood-g03 brentwood-g07 attempt=1]`.
   `routegen` builds loops from the test centre with Mapbox Directions using the
   iOS app's routing options, places checkpoints the app reproduces exactly, and
   fetches OpenStreetMap roads for the review map.
2. **Validate**: every candidate gets eight checks, each with outcome, data
   source and time:
   geometry, restrictions, duration, road types and situations, closures and
   roadworks (Mapbox traffic incidents), app compatibility (the app's own request
   reproduces the route), missed-turn reconnection (wrong exits at real junctions,
   judged by the app's connector rules) and similarity.
   - Any failure → **Rejected**.
   - A blocking warning (roadworks, weak recovery, access doubt) → **Needs investigation**.
   - Otherwise → **Ready for review**, with advisory warnings (similarity,
     duration, variety) shown for the reviewer.
   A successful Mapbox calculation is not physical road verification.
3. **Review** in the Route Review dashboard (a private claude.ai page). Approve,
   reject, request changes, suspend, ask to regenerate, or batch-approve. Decisions
   are stored in the page's database under a rule that only the library owner can
   write (enforced by claude.ai, not the page). Each decision records route id,
   version, content hash, note and time, so history is kept and an approval
   applies only to the exact version reviewed.
4. **Publish**: `python -m routegen publish --decisions <export>` runs the
   publication gate. It publishes a route only if its latest decision is an owner
   approval of the current version, it is Ready for review, no check fails or
   blocks, and validation is under 14 days old. Everything else is refused with a
   reason. `--ios-resources ios/RoutesPilot/Resources` writes the app seeds and
   catalogue entries (status `approved_not_field_verified`).
   For a delegated review (the owner asks Claude to approve on their behalf),
   `python -m routegen review` applies the reviewer checks in `routegen/review.py`,
   writes approvals that name the reviewer and the delegation, and a report;
   `python -m routegen publish-all` then gates every library in that file and
   writes one app catalogue for all centres.
5. **App build**: the release packaging check refuses any generated route that is
   not approved, and any simulator test-only route.
6. **Monitor**: `[revalidate]` in a commit message re-runs every check on the
   committed routes without changing them. Suspend a route from the dashboard to
   withdraw it at the next build.

## Status labels

- **Ready for review / Needs investigation / Rejected**: automated classification.
- **Approved**: the owner accepted the automated evidence for that version.
- **Not road-verified**: nobody has recorded driving it. "Road-verified" is shown
  only after a physical check is recorded; none has been.
- **Test only**: a candidate placed in a simulator test build by CI; never shipped.

## Known limits

- Roadworks come from Mapbox traffic incidents at check time. UK street-works
  registers (e.g. one.network) are not consulted.
- Restrictions are those encoded in Mapbox road data; there is no site survey.
- Duration is Mapbox's estimate; real traffic varies.
- The test centre position is the nearest point on Warley Hill to the CM14 5JN
  postcode centre, not a surveyed entrance.
- The iOS app reads published routes from its bundle. A live remote library
  needs public hosting, which has not been set up.
