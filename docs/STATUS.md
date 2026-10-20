# Account and prototype status — 20 October 2026

| Service | Existing/new | Access verified | Completed | Blocked / approval needed | Evidence / next action |
| --- | --- | --- | --- | --- | --- |
| GitHub | Existing account, new private Routes repo | Yes | Isolated repo and prototype branch; native pilot source | Full native app compile pending | RealAyd/driving-practice-routes, branch prototype/brentwood-ios |
| Mapbox | Existing | Yes | Account drivingpracticetestroutes; DP 1 secret token verified; only Downloads:Read secret scope selected | Budget alerts and runtime token provisioning not verified; charges require approval | SDK code accepts public pk. token on device; secret not copied |
| RevenueCat | New separate project in existing account | Yes | Driving Practice Routes project created | Test Store/products and integrations pending | Project 08ff5d5d |
| Apple / App Store Connect | Existing | Yes | Account and agreements inspected | New Paid Applications agreement needs Account Holder review; no final identifiers approved | No Routes record created |
| Google Play | Existing | Yes | Existing production apps inspected | Routes record and final package ID pending | Existing applications unchanged |
| Google Cloud | Existing login expected | No | Direct page could not load in cloud browser | Access and service account pending | Recheck when Android billing is needed |
| Stripe | Existing per owner | No | No changes | Live connection requires owner authorization | Defer full billing until navigation works |
| Host/domain | Existing per owner | No | No changes | Provider still unidentified | Audit existing website infrastructure |
| Backend/auth | Existing per owner | No | No changes | Provider still unidentified | Reuse existing infrastructure if suitable |
| Support email | Existing per owner | No | No changes | Provider/access unverified | Audit before public launch |

## Implementation evidence

- Native SwiftUI and Mapbox Navigation SDK app source prepared for iPhone, with simulated and live-location modes.
- Pure Swift geometry/recovery package compiles and its automated tests run on Linux Swift 6.0.3. Test results are separate from full iOS validation.
- iOS source syntax parsing completed. Xcode, Apple SDK type checking, simulator launch, live Mapbox requests and actual iPhone navigation have not been verified in this Linux environment.
- Xcode project and a manual-only GitHub Actions build workflow included. The workflow has not been dispatched; private-repository build allowance must be checked before any hosted run that could incur charges.
- Draft Brentwood route uses nine OpenStreetMap seed nodes on Warley Hill/Eagle Way. Exact route geometry is requested and validated in the app; current road restrictions and start/finish safety remain to be reviewed.
- No final app identifier, app-store record, subscription or live payment connection was created. The simulator bundle identifier is an unregistered local placeholder.
