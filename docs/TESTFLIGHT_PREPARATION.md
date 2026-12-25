# Driving Practice Test Routes — TestFlight preparation

The owner renamed the app **Driving Practice Test Routes** on 25 December 2026 (it was **Driving Test Routes Practice**, confirmed 20 October 2026). Builds from 11 carry the new name. The App Store Connect record below still shows the old name until the owner changes it there. The iOS display name and in-app title are generated from `product.json`.

## Prepared

- Isolated native SwiftUI/Mapbox application and Xcode project.
- GPS permission wording and native background location/audio modes.
- Spoken navigation, original-route tracking, forward checkpoint recovery, and skipped-section evidence export.
- Thirteen recovery tests pass; the previous build compiled and launched on an iPhone simulator. Actual GPS, voice and on-road recovery have not been verified.
- Public runtime token entry is on-device; no secret token or Apple credential is in the repository.

## Apple access and signing gates

- Apple sign-in is verified. The earlier agreement warning cleared after the owner accepted the update.
- Owner approved `com.drivingtestroutespractice.app` on 20 October 2026; it is now registered in Apple Developer under team `QSS3H4SFQS`.
- Separate iOS App Store Connect record created: **Driving Test Routes Practice**, Apple ID `6824964162`, English (U.K.), SKU `DTRP-IOS-001`. Limited Access selected; no additional users selected.
- App record: https://appstoreconnect.apple.com/apps/6824964162/distribution
- TestFlight: https://appstoreconnect.apple.com/teams/49b335d7-7806-4863-addc-0f2ce7e88c01/apps/6824964162/testflight
- Source configuration and simulator launch script now use the approved bundle ID; source also records the observed developer team.
- No distribution certificate/private key, signing profile, signed archive or TestFlight upload has been created. New signing credentials require confirmation at the action that grants security-sensitive access.
- TestFlight test metadata and compliance details are not yet submitted. Use a real support contact; do not fabricate review details.
- Earlier browser timeouts recovered sufficiently to register the identifier and create the app. Opening TestFlight then timed out; creation was verified on the app's own Distribution page.

## Build and device acceptance

1. Establish distribution signing access for the already-created app record and supply the approved App Store icon. Do not create another app record.
2. Validate live Mapbox route preparation and simulator navigation with a public token.
3. Build and sign an iPhone archive, upload it to the separate TestFlight app and verify Apple's processing result.
4. Install on the owner's iPhone and execute `IPHONE_TEST.md`, including GPS, spoken instructions, missed turns, a second connector deviation, weak GPS, screen locking and audio interruptions.

Until these gates pass, describe the build as prepared source and a verified simulator launch, not a ready or validated TestFlight driving build.

## GitHub and hosting

GitHub stores the private source repository, version history and build workflows. The native iPhone/Android application runs on the installed device and uses Mapbox services. TestFlight distributes iPhone beta builds. Website hosting and backend/authentication hosting are separate infrastructure decisions and remain unaudited; no public Routes website has been deployed.

## Native distribution workflow prepared

The existing manual native checks can now optionally call a macOS signing/upload workflow. It reuses a supplied existing distribution identity, verifies Apple app/bundle/team/certificate records, and creates only an app-specific profile if no suitable active one exists. It does not replace/revoke shared certificates or create another app listing. See [NATIVE_TESTFLIGHT_CI.md](NATIVE_TESTFLIGHT_CI.md) for the exact secure credential handoff, missing approved icon, validation results and dispatch instructions. No signed archive or TestFlight upload has been performed by this session.
