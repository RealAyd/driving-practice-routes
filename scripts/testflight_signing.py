#!/usr/bin/env python3
"""Reuse an existing distribution certificate; prepare this app's profile only.

Never creates/revokes certificates, deletes profiles or creates store apps.
Credentials remain in the runner's temporary directory and are never logged.
"""
from __future__ import annotations
import argparse
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

APP_ID = "6824964162"
BUNDLE_ID = "com.drivingtestroutespractice.app"
TEAM_ID = "QSS3H4SFQS"
API_ROOT = "https://api.appstoreconnect.apple.com"


class AppleAPI:
    def __init__(self):
        import jwt
        now = datetime.now(timezone.utc)
        key = Path(os.environ["ASC_PRIVATE_KEY_PATH"]).read_text()
        self.token = jwt.encode(
            {"iss": os.environ["ASC_ISSUER_ID"], "iat": now,
             "exp": now + timedelta(minutes=15), "aud": "appstoreconnect-v1"},
            key, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"},
        )

    def request(self, path, method="GET", payload=None):
        url = path if path.startswith("https:") else API_ROOT + path
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc != "api.appstoreconnect.apple.com":
            raise RuntimeError("Refusing credentials outside the Apple API origin")
        request = urllib.request.Request(
            url, data=json.dumps(payload).encode() if payload is not None else None,
            method=method, headers={"Authorization": "Bearer " + self.token,
                                    "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            # Do not dump response bodies or credentials into CI logs.
            raise RuntimeError(f"Apple API HTTP {error.code} for {method} {parsed.path}") from None

    def all(self, path):
        records = []
        while path:
            page = self.request(path)
            records.extend(page["data"])
            path = page.get("links", {}).get("next")
        return records


def expiry(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


SIGN_IN_WITH_APPLE = "APPLE_ID_AUTH"
APPLE_SIGN_IN_ENTITLEMENT = "com.apple.developer.applesignin"


def profile_entitlements(profile_content_b64):
    """Entitlements from a provisioning profile (a CMS-signed plist)."""
    import plistlib
    data = base64.b64decode(profile_content_b64 or "")
    start, end = data.find(b"<?xml"), data.find(b"</plist>")
    if start < 0 or end < 0:
        return {}
    return plistlib.loads(data[start:end + len(b"</plist>")]).get("Entitlements", {})


def ensure_sign_in_with_apple(api, bundle):
    """Enable Sign in with Apple on this app's own App ID, if it is not already.
    Touches nothing else in the account. Returns True if it was enabled now."""
    capabilities = api.all(f"/v1/bundleIds/{bundle['id']}/bundleIdCapabilities")
    if any(c["attributes"].get("capabilityType") == SIGN_IN_WITH_APPLE for c in capabilities):
        return False
    api.request("/v1/bundleIdCapabilities", "POST", {"data": {
        "type": "bundleIdCapabilities",
        "attributes": {"capabilityType": SIGN_IN_WITH_APPLE, "settings": [
            {"key": "APPLE_ID_AUTH_APP_CONSENT", "options": [{"key": "PRIMARY_APP_CONSENT"}]}]},
        "relationships": {"bundleId": {"data": {"type": "bundleIds", "id": bundle["id"]}}},
    }})
    return True


def select_profile(profiles, bundle_resource_id, certificate_id, now):
    for profile in profiles:
        attributes = profile["attributes"]
        relationships = profile.get("relationships", {})
        bundle = relationships.get("bundleId", {}).get("data") or {}
        certificates = relationships.get("certificates", {}).get("data") or []
        if (attributes.get("profileType") == "IOS_APP_STORE"
                and attributes.get("profileState") == "ACTIVE"
                and expiry(attributes["expirationDate"]) > now + timedelta(days=1)
                and bundle.get("id") == bundle_resource_id
                and any(c["id"] == certificate_id for c in certificates)):
            return profile
    return None


def prepare(api, certificate_sha256, *, create_profile=False, enable_sign_in_with_apple=False, now=None):
    now = now or datetime.now(timezone.utc)
    app = api.request(f"/v1/apps/{APP_ID}")["data"]
    if app["attributes"].get("bundleId") != BUNDLE_ID:
        raise RuntimeError("Existing App Store Connect app has an unexpected bundle ID")
    bundles = api.all("/v1/bundleIds?filter[identifier]=" + BUNDLE_ID + "&limit=200")
    bundles = [b for b in bundles if b["attributes"].get("identifier") == BUNDLE_ID]
    if len(bundles) != 1:
        raise RuntimeError("Expected exactly one already-registered bundle identifier")
    bundle = bundles[0]
    # Bundle prefix can differ for a transferred app. This is a new app with a confirmed prefix.
    if bundle["attributes"].get("seedId") != TEAM_ID:
        raise RuntimeError("Registered bundle prefix does not match the confirmed Apple team")
    certificates = api.all("/v1/certificates?limit=200")
    matches = []
    for certificate in certificates:
        attrs = certificate["attributes"]
        if attrs.get("certificateType") not in ("DISTRIBUTION", "IOS_DISTRIBUTION"):
            continue
        content = attrs.get("certificateContent")
        if content is None:
            content = api.request("/v1/certificates/" + certificate["id"])["data"]["attributes"].get("certificateContent")
        if content and hashlib.sha256(base64.b64decode(content)).hexdigest() == certificate_sha256:
            matches.append(certificate)
    if len(matches) != 1:
        raise RuntimeError("Imported certificate is not an unambiguous existing Apple distribution certificate; no replacement was created")
    certificate = matches[0]
    if expiry(certificate["attributes"]["expirationDate"]) <= now + timedelta(days=1):
        raise RuntimeError("Existing distribution certificate is expired or about to expire")
    if enable_sign_in_with_apple:
        ensure_sign_in_with_apple(api, bundle)
    profiles = api.all("/v1/profiles?limit=200&include=bundleId,certificates")
    profile = select_profile(profiles, bundle["id"], certificate["id"], now)
    if profile is not None and enable_sign_in_with_apple:
        # A profile made before the capability was enabled lacks the entitlement
        # and would fail the archive: make a new one for this app instead.
        content = api.request("/v1/profiles/" + profile["id"])["data"]["attributes"].get("profileContent")
        if APPLE_SIGN_IN_ENTITLEMENT not in profile_entitlements(content):
            profile = None
    created = False
    if profile is None:
        if not create_profile:
            raise RuntimeError("No matching active profile. Re-run with --create-profile to create only this app's profile")
        profile = api.request("/v1/profiles", "POST", {"data": {
            "type": "profiles", "attributes": {
                "name": "Routes TestFlight CI " + now.strftime("%Y%m%d%H%M%S"),
                "profileType": "IOS_APP_STORE",
            }, "relationships": {
                "bundleId": {"data": {"type": "bundleIds", "id": bundle["id"]}},
                "certificates": {"data": [{"type": "certificates", "id": certificate["id"]}]},
            },
        }})["data"]
        created = True
    # Fetch profileContent explicitly; collection responses can omit large fields.
    profile = api.request("/v1/profiles/" + profile["id"])["data"]
    return profile, certificate, created


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--certificate-sha256", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--create-profile", action="store_true")
    parser.add_argument("--enable-sign-in-with-apple", action="store_true")
    args = parser.parse_args()
    profile, certificate, created = prepare(AppleAPI(), args.certificate_sha256,
                                           create_profile=args.create_profile,
                                           enable_sign_in_with_apple=args.enable_sign_in_with_apple)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / "Routes.mobileprovision"
    path.write_bytes(base64.b64decode(profile["attributes"]["profileContent"]))
    path.chmod(0o600)
    metadata = {"profile_id": profile["id"], "profile_uuid": profile["attributes"]["uuid"],
                "certificate_id": certificate["id"], "profile_created": created}
    (args.output_dir / "metadata.json").write_text(json.dumps(metadata))
    print("Existing certificate verified; app-specific profile " + ("created" if created else "reused"))


if __name__ == "__main__":
    main()
