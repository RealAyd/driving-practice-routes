import base64
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testflight_signing import APP_ID, BUNDLE_ID, TEAM_ID, prepare

NOW = datetime(2026, 10, 20, tzinfo=timezone.utc)
CERT_BYTES = b"fixture-public-certificate"
FINGERPRINT = hashlib.sha256(CERT_BYTES).hexdigest()


def profile(bundle="bundle-routes", cert="cert-existing"):
    return {"id": "profile-existing", "attributes": {"profileType": "IOS_APP_STORE",
        "profileState": "ACTIVE", "expirationDate": "2027-10-20T00:00:00Z",
        "profileContent": base64.b64encode(b"fixture-profile").decode(), "uuid": "fixture-uuid"},
        "relationships": {"bundleId": {"data": {"id": bundle}},
        "certificates": {"data": [{"id": cert}]}}}


class FakeAPI:
    def __init__(self, profiles=None, certificate=True):
        self.profiles = [profile()] if profiles is None else profiles
        self.certificate = certificate
        self.mutations = []
        self.bundle_id = BUNDLE_ID

    def all(self, path):
        if path.startswith('/v1/bundleIds'):
            return [{"id": "bundle-routes", "attributes": {"identifier": BUNDLE_ID, "seedId": TEAM_ID}}]
        if path.startswith('/v1/certificates'):
            return [{"id": "cert-existing", "attributes": {"certificateType": "DISTRIBUTION",
                "expirationDate": "2027-10-20T00:00:00Z", "certificateContent":
                base64.b64encode(CERT_BYTES).decode()}}] if self.certificate else []
        if path.startswith('/v1/profiles'):
            return self.profiles
        raise AssertionError(path)

    def request(self, path, method="GET", payload=None):
        if method != 'GET':
            self.mutations.append((path, method, payload))
            if (path, method) != ('/v1/profiles', 'POST'):
                raise AssertionError('Unexpected account mutation')
            return {"data": profile()}
        if path == '/v1/apps/' + APP_ID:
            return {"data": {"attributes": {"bundleId": self.bundle_id}}}
        if path.startswith('/v1/profiles/'):
            return {"data": profile()}
        raise AssertionError(path)


class SigningSafetyTests(unittest.TestCase):
    def test_reuses_existing_profile_without_any_account_mutation(self):
        api = FakeAPI()
        _, certificate, created = prepare(api, FINGERPRINT, create_profile=True, now=NOW)
        self.assertEqual(certificate['id'], 'cert-existing')
        self.assertFalse(created)
        self.assertEqual(api.mutations, [])

    def test_other_apps_profile_is_preserved_and_new_profile_is_scoped(self):
        api = FakeAPI(profiles=[profile(bundle='another-app')])
        _, _, created = prepare(api, FINGERPRINT, create_profile=True, now=NOW)
        self.assertTrue(created)
        self.assertEqual(len(api.mutations), 1)
        path, method, body = api.mutations[0]
        self.assertEqual((path, method), ('/v1/profiles', 'POST'))
        relationships = body['data']['relationships']
        self.assertEqual(relationships['bundleId']['data']['id'], 'bundle-routes')
        self.assertEqual(relationships['certificates']['data'][0]['id'], 'cert-existing')

    def test_unknown_distribution_certificate_is_not_replaced(self):
        api = FakeAPI(certificate=False)
        with self.assertRaisesRegex(RuntimeError, 'no replacement'):
            prepare(api, FINGERPRINT, create_profile=True, now=NOW)
        self.assertEqual(api.mutations, [])

    def test_missing_profile_does_not_mutate_without_creation_flag(self):
        api = FakeAPI(profiles=[])
        with self.assertRaisesRegex(RuntimeError, 'No matching active profile'):
            prepare(api, FINGERPRINT, now=NOW)
        self.assertEqual(api.mutations, [])

    def test_wrong_existing_app_stops_before_signing_mutations(self):
        api = FakeAPI(); api.bundle_id = 'com.another.app'
        with self.assertRaisesRegex(RuntimeError, 'unexpected bundle ID'):
            prepare(api, FINGERPRINT, create_profile=True, now=NOW)
        self.assertEqual(api.mutations, [])


if __name__ == '__main__':
    unittest.main()


def profile_with(entitlements):
    import plistlib
    body = b"CMS-HEADER" + plistlib.dumps({"Entitlements": entitlements}) + b"CMS-SIGNATURE"
    p = profile()
    p["attributes"]["profileContent"] = base64.b64encode(body).decode()
    return p


class SignInWithAppleAPI(FakeAPI):
    """Fake Apple API that also serves App ID capabilities."""
    def __init__(self, capabilities, existing_profile):
        super().__init__(profiles=[existing_profile])
        self.capabilities = capabilities
        self.existing = existing_profile

    def all(self, path):
        if path.endswith('/bundleIdCapabilities'):
            assert path == '/v1/bundleIds/bundle-routes/bundleIdCapabilities', path
            return self.capabilities
        return super().all(path)

    def request(self, path, method="GET", payload=None):
        if (path, method) == ('/v1/bundleIdCapabilities', 'POST'):
            self.mutations.append((path, method, payload))
            return {"data": {}}
        if method == 'GET' and path.startswith('/v1/profiles/'):
            return {"data": self.existing}
        return super().request(path, method, payload)


class SignInWithAppleTests(unittest.TestCase):
    ENTITLED = {"application-identifier": TEAM_ID + "." + BUNDLE_ID, "com.apple.developer.applesignin": ["Default"]}

    def test_enables_capability_on_this_app_only_and_replaces_stale_profile(self):
        api = SignInWithAppleAPI([], profile_with({"application-identifier": TEAM_ID + "." + BUNDLE_ID}))
        _, _, created = prepare(api, FINGERPRINT, create_profile=True, enable_sign_in_with_apple=True, now=NOW)
        self.assertTrue(created)
        (cap_path, _, cap), (profile_path, _, _) = api.mutations
        self.assertEqual(cap_path, '/v1/bundleIdCapabilities')
        self.assertEqual(cap['data']['attributes']['capabilityType'], 'APPLE_ID_AUTH')
        self.assertEqual(cap['data']['relationships']['bundleId']['data']['id'], 'bundle-routes')
        self.assertEqual(profile_path, '/v1/profiles')

    def test_no_mutation_when_capability_and_profile_already_have_it(self):
        api = SignInWithAppleAPI([{"attributes": {"capabilityType": "APPLE_ID_AUTH"}}], profile_with(self.ENTITLED))
        _, _, created = prepare(api, FINGERPRINT, create_profile=True, enable_sign_in_with_apple=True, now=NOW)
        self.assertFalse(created)
        self.assertEqual(api.mutations, [])

    def test_reads_entitlements_from_signed_profile(self):
        from testflight_signing import profile_entitlements
        content = profile_with(self.ENTITLED)["attributes"]["profileContent"]
        self.assertEqual(profile_entitlements(content)["com.apple.developer.applesignin"], ["Default"])
        self.assertEqual(profile_entitlements(base64.b64encode(b"no plist").decode()), {})
