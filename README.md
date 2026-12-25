# Driving Practice Test Routes

Repository for Driving Practice Test Routes (renamed by the owner on 25 December 2026; previously Driving Test Routes Practice), the name for the real-world GPS practice-route navigation product. `product.json` is the name source for iOS, Android and Web preparation. This repository is private and separate from the Driving Practice judgement simulator, its VR repository, and other live apps.

## First milestone: Brentwood iPhone navigation proof

Build one independently designed Brentwood practice route using verified road geometry. On an actual iPhone, demonstrate:

- GPS position and route progress.
- Spoken turn-by-turn guidance with enough notice for a safe decision.
- A missed turn followed by a legal route back to a suitable point **ahead on the remaining original route**. Preserve the original geometry, checkpoint history, and skipped segments.
- Several missed-turn cases, weak GPS and background/audio interruptions, without demanding an illegal or sudden manoeuvre.

The app is a native navigation implementation. A browser map or webview is not the acceptance test. The route must be checked in person before release; do not describe it as an official or current DVSA examiner route.

## Product boundaries

- iOS and Android driving experience; website and admin dashboard may share a backend.
- RevenueCat unifies weekly and monthly auto-renewing subscriptions across Apple, Google Play and web/Stripe through a stable signed-in App User ID. Prices and centre-switch terms remain provisional.
- No referral programme at launch. Public store reviews must remain unincentivized; any reward for private route-error feedback follows verification of a substantive report.
- Keep the existing live products and their credentials untouched.

## Setup status

- RevenueCat project **Driving Practice Routes** exists, with Native Apple, Native Android and Web selected. No store products or live billing connections are configured.
- Mapbox account access is verified. Secret token **DP 1** was verified with only `Downloads:Read` among secret scopes. Do not commit any token. The app uses a separate public token. The pinned stable SDK supports public downloads; keep DP 1 available securely only if a build dependency needs authenticated downloads.
- Apple App Store Connect and Google Play Console were inspected by the prior agent. The Apple agreement warning cleared, bundle ID com.drivingtestroutespractice.app was registered under team QSS3H4SFQS, and separate iOS app 6824964162 was created. This session has no shared Apple signing/API credentials; distribution remains pending.
- Google Cloud Console, current website host, backend/auth provider and Stripe remain unaudited.

The approved iOS identity is recorded in ios/Config.xcconfig and docs/TESTFLIGHT_PREPARATION.md. Android identity, live prices and billing credentials remain separate owner decisions.

## Native pilot source

The `prototype/brentwood-ios` branch adds a native SwiftUI iPhone application using Mapbox Navigation SDK 3.27.3 (maps, on-device spoken instructions and GPS), a pure Swift recovery engine, and a draft Warley Hill → Eagle Way route based on OpenStreetMap road nodes.

- Open `ios/RoutesPilot.xcodeproj` on a Mac with Xcode 26.3 or later.
- Run the core checks with `swift test --package-path Core -j 2`.
- Build without signing: `xcodebuild -project ios/RoutesPilot.xcodeproj -scheme RoutesPilot -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO build`.
- The app asks for a **public `pk.` token** on the device and stores it in Keychain. Never put the DP 1 `sk.` token into the app.
- Start in **Simulated drive** mode and inspect the draft route preview. Simulation follows the planned route; deviation logic is additionally exercised by the core test suite.

The project uses the owner-approved `com.drivingtestroutespractice.app` identifier and existing App Store Connect record `6824964162`. Distribution signing still needs authorized access to an existing distribution private key/API credential and an approved App Store icon. See [native signing and TestFlight workflow](docs/NATIVE_TESTFLIGHT_CI.md).

See [pilot architecture and limitations](docs/PILOT.md), [device test checklist](docs/IPHONE_TEST.md), and [account/build status](docs/STATUS.md). Do not call this milestone complete until the full app compiles and the actual iPhone test passes.


## Verification

All 13 recovery tests pass on Linux and macOS. The full app compiled with Xcode 26.3 and launched its setup screen on an iPhone 17 Pro Max simulator running iOS 26.2. [Successful build and simulator launch](https://github.com/RealAyd/driving-practice-routes/actions/runs/39422604989) verified commit `33cea84ee0eada229da40808de8ae42da802dbf1`. The setup screenshot contains no token. This check did not request the live route or exercise GPS, voice, or on-road recovery. The real iPhone acceptance gate is still pending.
