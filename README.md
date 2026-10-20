# Driving Practice Routes

Working repository for a real-world GPS practice-route navigation product. The product name is provisional. This repository is private and separate from the Driving Practice judgement simulator, its VR repository, and other live apps.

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
- Mapbox account access is verified. The owner reports creating a dedicated token; its scope and restrictions still need verification. Do not commit any token. For a native iOS build, an SDK download secret with `Downloads:Read` must stay in a secure build environment; the runtime uses a public token.
- Apple App Store Connect and Google Play Console access are verified. The latest Apple Paid Applications agreement awaits Account Holder review. No Routes app records exist.
- Google Cloud Console, current website host, backend/auth provider and Stripe remain unaudited.

Do not add final Apple bundle ID, Google package ID, SKU, live prices or billing credentials until their specific decisions and approvals are recorded.
