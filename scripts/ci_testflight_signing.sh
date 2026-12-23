#!/usr/bin/env bash
# Runs only on the ephemeral GitHub macOS runner. Never enable shell tracing.
set -euo pipefail
SIGNING_DIR="$RUNNER_TEMP/routes-signing"
export SIGNING_DIR
mkdir -p "$SIGNING_DIR/private_keys"
chmod 700 "$SIGNING_DIR" "$SIGNING_DIR/private_keys"
python3 - <<'PY'
import base64, json, os, pathlib, secrets, shlex, subprocess
root = pathlib.Path(os.environ['SIGNING_DIR'])
files = {'ASC_PRIVATE_KEY_BASE64': root / 'private_keys' / ('AuthKey_' + os.environ['ASC_KEY_ID'] + '.p8'),
         'IOS_DISTRIBUTION_P12_BASE64': root / 'Distribution.p12'}
for name, path in files.items():
    path.write_bytes(base64.b64decode(''.join(os.environ[name].split()), validate=True))
    path.chmod(0o600)
(root / 'keychain-password').write_text(secrets.token_urlsafe(32))
(root / 'keychain-password').chmod(0o600)
original = subprocess.check_output(['security', 'list-keychains', '-d', 'user'], text=True)
(root / 'original-keychains.json').write_text(json.dumps(shlex.split(original)))
PY
KEYCHAIN="$SIGNING_DIR/routes-ci.keychain-db"
KEYCHAIN_PASSWORD="$(cat "$SIGNING_DIR/keychain-password")"
security create-keychain -p "$KEYCHAIN_PASSWORD" "$KEYCHAIN"
security set-keychain-settings -lut 21600 "$KEYCHAIN"
security unlock-keychain -p "$KEYCHAIN_PASSWORD" "$KEYCHAIN"
security import "$SIGNING_DIR/Distribution.p12" -k "$KEYCHAIN" \
  -P "$IOS_DISTRIBUTION_P12_PASSWORD" -T /usr/bin/codesign -T /usr/bin/security
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$KEYCHAIN_PASSWORD" "$KEYCHAIN" >/dev/null
python3 - <<'PY'
import json, os, pathlib, subprocess
root = pathlib.Path(os.environ['SIGNING_DIR'])
original = json.loads((root / 'original-keychains.json').read_text())
subprocess.run(['security', 'list-keychains', '-d', 'user', '-s', str(root / 'routes-ci.keychain-db'), *original], check=True)
PY
openssl pkcs12 -in "$SIGNING_DIR/Distribution.p12" -clcerts -nokeys \
  -passin env:IOS_DISTRIBUTION_P12_PASSWORD -out "$SIGNING_DIR/certificate.pem"
python3 - <<'PY'
import json, os, pathlib, subprocess
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.x509.oid import NameOID
root = pathlib.Path(os.environ['SIGNING_DIR'])
certificate = x509.load_pem_x509_certificate((root / 'certificate.pem').read_bytes())
teams = [x.value for x in certificate.subject.get_attributes_for_oid(NameOID.ORGANIZATIONAL_UNIT_NAME)]
if teams != ['QSS3H4SFQS']:
    raise SystemExit('Imported certificate does not belong to the confirmed Apple team')
fingerprints = {'sha256': certificate.fingerprint(hashes.SHA256()).hex(),
                'sha1': certificate.fingerprint(hashes.SHA1()).hex().upper()}
identities = subprocess.check_output(['security', 'find-identity', '-v', '-p', 'codesigning',
                                     str(root / 'routes-ci.keychain-db')], text=True)
if fingerprints['sha1'] not in identities:
    raise SystemExit('Imported identity has no usable matching private key or trust chain')
(root / 'fingerprints.json').write_text(json.dumps(fingerprints))
PY
export ASC_PRIVATE_KEY_PATH="$SIGNING_DIR/private_keys/AuthKey_$ASC_KEY_ID.p8"
# Stop before signing anything if the build number is already used.
python3 scripts/check_build_number.py
CERTIFICATE_SHA256="$(python3 -c 'import json,os; print(json.load(open(os.environ["SIGNING_DIR"]+"/fingerprints.json"))["sha256"])')"
python3 scripts/testflight_signing.py --certificate-sha256 "$CERTIFICATE_SHA256" \
  --output-dir "$SIGNING_DIR" --create-profile --enable-sign-in-with-apple
security cms -D -i "$SIGNING_DIR/Routes.mobileprovision" > "$SIGNING_DIR/profile.plist"
python3 - <<'PY'
from datetime import datetime, timezone
import json, os, pathlib, plistlib, shutil
root = pathlib.Path(os.environ['SIGNING_DIR'])
profile = plistlib.loads((root / 'profile.plist').read_bytes())
expected = 'QSS3H4SFQS.com.drivingtestroutespractice.app'
if profile['Entitlements'].get('application-identifier') != expected:
    raise SystemExit('Provisioning profile does not authorize this exact app')
if profile.get('TeamIdentifier') != ['QSS3H4SFQS'] or profile['Entitlements'].get('get-task-allow', False):
    raise SystemExit('Unexpected profile team or development entitlement')
if profile['Entitlements'].get('com.apple.developer.applesignin') != ['Default']:
    raise SystemExit('Provisioning profile does not include Sign in with Apple')
if profile.get('ProvisionedDevices') or profile.get('ProvisionsAllDevices'):
    raise SystemExit('Expected an App Store distribution profile')
if profile['ExpirationDate'].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
    raise SystemExit('Provisioning profile has expired')
profiles = pathlib.Path.home() / 'Library/Developer/Xcode/UserData/Provisioning Profiles'
profiles.mkdir(parents=True, exist_ok=True)
destination = profiles / (profile['UUID'] + '.mobileprovision')
if destination.exists():
    if destination.read_bytes() != (root / 'Routes.mobileprovision').read_bytes():
        raise SystemExit('Refusing to replace a different installed provisioning profile')
else:
    shutil.copyfile(root / 'Routes.mobileprovision', destination)
    (root / 'installed-profile-path').write_text(str(destination))
# Target-specific config avoids imposing app profiles on package/framework targets.
sha1 = json.loads((root / 'fingerprints.json').read_text())['sha1']
pathlib.Path('ios/Local.xcconfig').write_text('CODE_SIGN_STYLE = Manual\nDEVELOPMENT_TEAM = QSS3H4SFQS\n'
    + 'CODE_SIGN_IDENTITY = ' + sha1 + '\nPROVISIONING_PROFILE_SPECIFIER = ' + profile['UUID'] + '\n')
options = {'method': 'app-store-connect', 'signingStyle': 'manual', 'teamID': 'QSS3H4SFQS',
           'signingCertificate': sha1, 'manageAppVersionAndBuildNumber': False,
           'provisioningProfiles': {'com.drivingtestroutespractice.app': profile['UUID']}}
(root / 'ExportOptions.plist').write_bytes(plistlib.dumps(options))
PY
