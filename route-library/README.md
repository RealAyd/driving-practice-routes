# Route library

Generated practice-route candidates, their validation evidence and review state.
These are independent practice journeys built from Mapbox road data. They are
not official DVSA test routes, and nothing here has been driven to verify it
unless a route says `fieldVerified: true`.

- `<centre>/library.json`: index of candidates with classification and score.
- `<centre>/routes/<id>.json`: one candidate with checkpoints, geometry, steps,
  driving situations, every check (outcome, source, time) and missed-turn probes.
- `<centre>/versions/`: earlier versions of regenerated routes.
- `<centre>/basemap.json`: OpenStreetMap roads for the review map (ODbL).
- `<centre>/decisions.json`: review decisions exported from the review dashboard.
- `<centre>/published.json`: output of the publication gate (`python -m routegen publish`).

Generation runs in GitHub Actions on this branch when a commit message contains
`[generate]`, or `[generate brentwood-g03 attempt=1]` to regenerate one route.
