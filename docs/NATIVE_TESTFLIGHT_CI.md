# Native SwiftUI TestFlight signing and upload

Prepared 20 October 2026 for the existing Routes app. Expo/EAS is not used. Hostless website/backend hosting is independent of this native release pipeline.

## Fixed destination and scope

- Source: RealAyd/driving-practice-routes, prototype/brentwood-ios.
- App: Driving Practice Test Routes (renamed 25 December 2026; the App Store Connect record keeps its old name, Driving Test Routes Practice, until the owner renames it there).
- Bundle ID: com.drivingtestroutespractice.app.
- Apple Developer team: QSS3H4SFQS.
- Existing App Store Connect app: 6824964162.
- Existing TestFlight group: Brentwood iPhone Pilot (its current membership/type has not been re-read by this session).
- Existing successful simulator/core run: https://github.com/RealAyd/driving-practice-routes/actions/runs/39422604989.

The workflow uploads only to the existing app. It does not create another app record, revoke/create distribution certificates, delete profiles, submit App Review, or distribute to external/public testers. Upload acceptance is not a claim that Apple processing or a real iPhone navigation test passed. Verify processing in App Store Connect, then assign the processed build to the existing pilot group under the account's normal test-distribution controls. Do not enable a public TestFlight link or public release as part of this task.

## What is prepared

The existing Native pilot checks (manual) workflow keeps upload disabled by default. The optional upload_testflight input calls the reusable .github/workflows/testflight.yml workflow after the recovery tests and simulator checks pass. It runs on macos-15 with the already-used Xcode 26.3 path.

Signing uses an existing distribution certificate and its private key, imported into a temporary runner keychain. scripts/testflight_signing.py verifies the existing app/bundle/team and matches the supplied certificate's SHA-256 fingerprint against Apple's current certificate inventory. It reuses a matching active App Store profile or creates a profile bound only to this bundle and that existing certificate. It never creates a replacement certificate or revokes a certificate/profile. Other installed keychains are preserved and the runner's original search list is restored during cleanup.

The archive uses target-specific signing settings in ignored ios/Local.xcconfig, an explicit unused build number, and a manual app-store-connect export. xcrun altool validates/uploads the exported IPA using App Store Connect API authentication. Credentials stay under RUNNER_TEMP, are not uploaded as artifacts and are deleted after the run.

## One consolidated owner/account handoff

An agent with access to the existing Apple account/keychain should do this, rather than asking the owner to locate every file manually:

1. Inventory existing distribution certificates, expiry, app usage and corresponding usable private keys before proposing any certificate creation. Select an existing usable Apple Distribution identity for team QSS3H4SFQS. A public .cer downloaded from Apple is not enough: signing also needs the matching private key. Export a password-protected .p12 from the authorized signing system if available. If no usable existing private key can be obtained, report that fact and the proposed additional-certificate action; do not revoke shared certificates to free a slot.
2. Configure an App Store Connect API key with permission to read this existing app, bundle, certificates and profiles, create its profile, and upload builds. For a team key, record its key ID and issuer ID and securely retain the private .p8. This is a submission/signing API credential, not Sign in with Apple. This agent currently has no Apple API credential binding and cannot reuse another agent's browser login automatically.
3. Place the five secrets below in GitHub's testflight environment for this repository (repository secrets also work if the workflow is allowed to use them). Configure environment access/branch controls appropriate to the signing team's policy. Do not paste secret values into chat, Git, workflow YAML or issue/PR text.
4. Supply an approved opaque 1024x1024 RGB PNG as ios/RoutesPilot/Resources/AppIcon.png. The generator builds the single-size iOS AppIcon asset catalog and adds it to the Xcode project. No other product's branding is selected automatically. The current source contains no App Store icon and the release packaging check deliberately refuses upload until this is supplied.
5. Choose an unused Apple build number, review available private-repository Actions allowance, and dispatch the native-checks workflow with upload_testflight=true. Existing SwiftUI/Mapbox simulator compilation success does not establish distribution signing, App Store validation, actual GPS, voice or on-road recovery.

| GitHub environment secret | Contents |
| --- | --- |
| ASC_KEY_ID | App Store Connect API key ID |
| ASC_ISSUER_ID | API issuer ID for the authorized team key |
| ASC_PRIVATE_KEY_BASE64 | Base64 of that key's .p8 private key file |
| IOS_DISTRIBUTION_P12_BASE64 | Base64 of the selected existing distribution identity's .p12 export |
| IOS_DISTRIBUTION_P12_PASSWORD | Password protecting that .p12 |

No provisioning-profile export is required from the owner: the helper reuses or creates the app-specific profile through Apple after credential verification. No Mapbox download secret is required by default because the prior pinned SDK build downloaded successfully; add a scoped download credential only if a specific dependency actually requires it. The public Mapbox runtime token continues to be entered on-device; never embed the DP 1 secret token in the app.

## Invocation after review and prerequisites

The established native-checks workflow is already registered in GitHub, so it can call the reusable workflow on the selected release branch; the reusable workflow is not a separate public release trigger.

```bash
gh workflow run native-checks.yml \
  --repo RealAyd/driving-practice-routes \
  --ref prototype/brentwood-ios \
  -f upload_testflight=true \
  -f build_number=1
```

Use a build number that has not already been uploaded; do not blindly retry a previously accepted upload with the same number. A run without upload_testflight=true performs the original native checks only. There is no push or pull-request signing trigger. Keep public distribution and App Review as separate owner decisions.

## Current verification and blockers

- Read-only GitHub repository/workflow/run access succeeded. Existing successful native build evidence was inspected.
- GitHub repository-secret listing returned HTTP 403 Resource not accessible by integration. The repository's reported admin/push role does not grant this token secret-management access. Secret names/values have not been enumerated or read through another route.
- No Apple signing/API credential names are injected in this session. Existing certificate/private-key inventory in Apple/the signing system is still required; no Apple account mutation has been performed here.
- actionlint 1.7.7 passed both workflow files; shell syntax and Python compilation checks passed. The official actionlint archive checksum was verified before use.
- Five local signing-safety tests cover existing-profile reuse, unrelated-profile preservation, exact app/certificate scoping, unknown-certificate refusal and explicit profile-creation gating. These are not an actual Apple signing/upload test.
- GitHub Actions billing-usage inspection also returned HTTP 403, so no paid macOS run was started from this session.
- Native compilation of this new workflow cannot run locally on Linux. Its macOS archive/export/upload stages remain unverified until the secure credentials and icon are configured. The known 13 recovery tests/simulator run are earlier evidence, not a fresh signed-release result.
- Packaging preflight currently exits 1 with a missing-icon message, as expected for the present source. Do not describe this as a passing release check.

## Android

This work continues the existing native iOS implementation only. A native Android app/build/signing pipeline is a separate implementation milestone; the SwiftUI iOS project does not become an Android app through signing or store configuration.
