#!/usr/bin/env python3
"""Cheap release checks; simulator success alone does not make a store archive valid."""
import json
from pathlib import Path
import plistlib
import struct

ROOT = Path(__file__).resolve().parents[1]
config = (ROOT / 'ios/Config.xcconfig').read_text()
assert 'com.drivingtestroutespractice.app' in config, 'Unexpected bundle ID'
assert 'QSS3H4SFQS' in config, 'Unexpected developer team'
info = plistlib.loads((ROOT / 'ios/RoutesPilot/Info.plist').read_bytes())
APP_NAME = json.loads((ROOT / 'product.json').read_text())['name']
assert info['CFBundleDisplayName'] == APP_NAME, 'Info.plist display name differs from product.json: run scripts/generate_xcode_project.py'
icons = ROOT / 'ios/RoutesPilot/Assets.xcassets/AppIcon.appiconset'
manifest = icons / 'Contents.json'
if not manifest.exists():
    raise SystemExit('App Store icon is missing. Add an approved opaque 1024x1024 RGB PNG at ios/RoutesPilot/Resources/AppIcon.png and run scripts/generate_xcode_project.py before uploading.')
images = json.loads(manifest.read_text()).get('images', [])
large = [i for i in images if i.get('size') == '1024x1024' and i.get('filename')]
if not large:
    raise SystemExit('AppIcon must include a 1024x1024 image')
for image in large:
    filename = image['filename']
    if Path(filename).name != filename:
        raise SystemExit('AppIcon filename must stay inside the icon set')
    data = (icons / filename).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n' or struct.unpack('>II', data[16:24]) != (1024, 1024):
        raise SystemExit('App Store icon must be a 1024x1024 PNG')
    # An opaque RGB PNG avoids App Store alpha-channel rejection.
    if data[25] != 2:
        raise SystemExit('Use an opaque RGB PNG for the App Store icon')
catalogue = json.loads((ROOT / 'ios/RoutesPilot/Resources/catalogue.json').read_text())
if any(r.get('status') == 'candidate_test_only' for r in catalogue['routes']) or list((ROOT / 'ios/RoutesPilot/Resources').glob('gen-test-*')):
    raise SystemExit('A simulator test-only route is in the app bundle; only published routes may ship')
unapproved = [r['id'] for r in catalogue['routes'] if r['id'].split('-')[-1].startswith('g') and not r.get('status', '').startswith('approved')]
if unapproved:
    raise SystemExit('Generated routes without approval in the catalogue: ' + ', '.join(unapproved))
project = (ROOT / 'ios/RoutesPilot.xcodeproj/project.pbxproj').read_text()
if 'Assets.xcassets' not in project or 'ASSETCATALOG_COMPILER_APPICON_NAME' not in project:
    raise SystemExit('Register Assets.xcassets and ASSETCATALOG_COMPILER_APPICON_NAME=AppIcon in the Xcode project/generator')
# Sign in with Apple and Google Sign-In: both must be configured before upload.
entitlements = plistlib.loads((ROOT / 'ios/RoutesPilot/RoutesPilot.entitlements').read_bytes())
if entitlements.get('com.apple.developer.applesignin') != ['Default']:
    raise SystemExit('Sign in with Apple entitlement missing from RoutesPilot.entitlements')
if 'CODE_SIGN_ENTITLEMENTS = "RoutesPilot/RoutesPilot.entitlements"' not in project and 'RoutesPilot/RoutesPilot.entitlements' not in project:
    raise SystemExit('The Xcode project does not sign with RoutesPilot.entitlements')
settings = dict(line.split('=', 1) for line in config.splitlines() if '=' in line and not line.strip().startswith('//'))
settings = {k.strip(): v.strip() for k, v in settings.items()}
client = settings.get('GOOGLE_IOS_CLIENT_ID', '')
reversed_id = settings.get('GOOGLE_IOS_REVERSED_CLIENT_ID', '')
import re
match = re.fullmatch(r'([0-9]+-[a-z0-9]+)\.apps\.googleusercontent\.com', client)
if not match:
    raise SystemExit('Set GOOGLE_IOS_CLIENT_ID in ios/Config.xcconfig to the iOS OAuth client ID before uploading')
if reversed_id != 'com.googleusercontent.apps.' + match.group(1):
    raise SystemExit('GOOGLE_IOS_REVERSED_CLIENT_ID must be com.googleusercontent.apps.' + match.group(1))
if info.get('GIDClientID') != '$(GOOGLE_IOS_CLIENT_ID)' or info.get('CFBundleURLTypes', [{}])[0].get('CFBundleURLSchemes') != ['$(GOOGLE_IOS_REVERSED_CLIENT_ID)']:
    raise SystemExit('Info.plist does not take the Google client ID and URL scheme from the build settings')
print('Release identity, icon and sign-in packaging validated')
