#!/usr/bin/env python3
"""Refuse a TestFlight build number that App Store Connect has already seen.

Lists every build of the existing app (any version, any processing state) and
requires the requested CFBundleVersion to be higher than all of them. Prints
the numbers already used, never credentials.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))


def as_tuple(number):
    return tuple(int(p) for p in str(number).split("."))


def verdict(requested, used):
    """(ok, message) for a requested build number given the numbers already used."""
    used = sorted(set(used), key=as_tuple)
    highest = used[-1] if used else None
    if requested in used:
        return False, f"Build {requested} is already in App Store Connect (used: {', '.join(used)})"
    if highest and as_tuple(requested) <= as_tuple(highest):
        return False, f"Build {requested} is not above the highest used build {highest} (used: {', '.join(used)})"
    return True, f"Build {requested} is unused; highest existing build is {highest or 'none'} (used: {', '.join(used) or 'none'})"


def main():
    from testflight_signing import APP_ID, AppleAPI
    requested = os.environ["BUILD_NUMBER"]
    builds = AppleAPI().all(f"/v1/builds?filter[app]={APP_ID}&limit=200&fields[builds]=version")
    ok, message = verdict(requested, [b["attributes"]["version"] for b in builds])
    print(message)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(message + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
