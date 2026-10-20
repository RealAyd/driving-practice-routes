# Driving Test Routes Practice — TestFlight preparation

The owner confirmed **Driving Test Routes Practice** as the app name for Apple, Google and all other product surfaces on 20 October 2026. The iOS display name and in-app title are generated from `product.json`.

## Prepared

- Isolated native SwiftUI/Mapbox application and Xcode project.
- GPS permission wording and native background location/audio modes.
- Spoken navigation, original-route tracking, forward checkpoint recovery, and skipped-section evidence export.
- Thirteen recovery tests pass; the previous build compiled and launched on an iPhone simulator. Actual GPS, voice and on-road recovery have not been verified.
- Public runtime token entry is on-device; no secret token or Apple credential is in the repository.

## Apple access and signing gates

- Apple sign-in completed and the signed-in Apps page was verified on 20 October 2026. Existing applications were left unchanged.
- Apple still displays an updated Paid Applications Schedule requiring Account Holder review, and says the latest Developer Program agreement must be accepted first. No legal agreement was accepted by the agent. Developer portal membership and signing details remain unverified.
- The New App menu opened, but opening the form failed with browser transport/input timeouts. A fresh Apps tab also timed out. No new app record was submitted.
- No final bundle ID, distribution certificate, signing profile, App Store record or TestFlight upload has been created.
- The current local simulator bundle ID is `local.unregistered.routespilot`. The final app identifier and signing credentials still need to be established in the Apple account.
- A signed archive requires a distribution certificate/private key and profile, or a supported Apple-managed signing build service. Creating security-sensitive credentials requires confirmation at the action that grants access.
- TestFlight metadata can use the confirmed name. Supply a real support contact, test notes and any required review details; do not fabricate them.

## Build and device acceptance

1. Resolve Apple authentication and signing gates; create the separate app record using the confirmed name.
2. Validate live Mapbox route preparation and simulator navigation with a public token.
3. Build and sign an iPhone archive, upload it to the separate TestFlight app and verify Apple's processing result.
4. Install on the owner's iPhone and execute `IPHONE_TEST.md`, including GPS, spoken instructions, missed turns, a second connector deviation, weak GPS, screen locking and audio interruptions.

Until these gates pass, describe the build as prepared source and a verified simulator launch, not a ready or validated TestFlight driving build.

## GitHub and hosting

GitHub stores the private source repository, version history and build workflows. The native iPhone/Android application runs on the installed device and uses Mapbox services. TestFlight distributes iPhone beta builds. Website hosting and backend/authentication hosting are separate infrastructure decisions and remain unaudited; no public Routes website has been deployed.
