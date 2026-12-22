"""UK practical driving test centre registry.

One JSON file per region in route-library/centres/. Each record says where a
centre is and which public source says so. A centre is used for route
generation only once its record is complete and verified (`generationReady`).

Sources:
- DVSA statistics DRT122F (Open Government Licence) lists every Great Britain
  car test centre with its country and region, and marks closed centres.
- GOV.UK "Find a driving test centre" gives the centre's address, postcode,
  test types, wheelchair access and map position.
- Northern Ireland centres are run by DVA, not DVSA, and come from nidirect.

These are test centre locations only. Routes generated from them are practice
journeys, never official DVSA or DVA test routes.
"""
import datetime
import fcntl
import html
import http.cookiejar
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

from .vehicles import classes_of

REGISTRY = pathlib.Path(__file__).resolve().parents[1] / "route-library" / "centres"
COUNTRIES = {"England", "Scotland", "Wales", "Northern Ireland"}
OPERATORS = {"England": "DVSA", "Scotland": "DVSA", "Wales": "DVSA", "Northern Ireland": "DVA"}
# active: open, record complete and checked against the gov.uk finder (or nidirect).
# closed: DVSA marks it closed, or the finder no longer lists it.
# needs_review: something did not match; `notes` says what.
# unverified: seeded from the DVSA list, not yet looked up.
STATUSES = {"active", "closed", "needs_review", "unverified"}
REQUIRED_ACTIVE = ("name", "address", "postcode", "approximate", "positionSource", "road", "sources")
# Mainland UK, Northern Ireland, islands (Scilly to Shetland).
UK_BOUNDS = (49.8, -8.7, 60.9, 1.8)
POSTCODE = re.compile(r"^(GIR 0AA|[A-Z]{1,2}[0-9][A-Z0-9]? [0-9][A-Z]{2})$")
ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
USER_AGENT = "driving-test-routes-practice-registry/1.0"


def has_field(record, field):
    """A required field is present. A centre whose access road has no name in
    OpenStreetMap or Mapbox sets `roadUnnamed` (with a note saying how that
    was checked) instead of `road`; routes then start on the nearest road."""
    if field == "road" and record.get("roadUnnamed") and record.get("notes"):
        return True
    return bool(record.get(field))


def slug(text):
    """Stable id from a centre name: 'Brentwood (London)' -> 'brentwood-london'."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("&", " and ")).strip("-")


def region_file(country, region):
    return slug(region if country == "England" else country) + ".json"


def load(registry=REGISTRY):
    """All records from every region file, in file order."""
    records = []
    for path in sorted(pathlib.Path(registry).glob("*.json")):
        for record in json.loads(path.read_text())["centres"]:
            records.append(dict(record, _file=path.name))
    return records


def check(records):
    """Problems that make the registry unusable; an empty list means valid."""
    problems = []
    seen_ids, seen_names = {}, {}
    for r in records:
        where = f"{r.get('_file', '?')}:{r.get('id', '?')}"
        rid = r.get("id", "")
        if not ID.match(rid):
            problems.append(f"{where}: id must be lower-case words joined by hyphens")
        if rid in seen_ids:
            problems.append(f"{where}: duplicate id (also in {seen_ids[rid]})")
        seen_ids[rid] = r.get("_file")
        key = (r.get("dvsaName") or r.get("name") or "").lower()
        if key and key in seen_names:
            problems.append(f"{where}: duplicate centre name {key!r}")
        seen_names[key] = rid
        if r.get("country") not in COUNTRIES:
            problems.append(f"{where}: unknown country {r.get('country')!r}")
        elif r.get("operator") != OPERATORS[r["country"]]:
            problems.append(f"{where}: operator must be {OPERATORS[r['country']]}")
        if r.get("status") not in STATUSES:
            problems.append(f"{where}: status must be one of {sorted(STATUSES)}")
        if r.get("postcode") is not None and not POSTCODE.match(r["postcode"]):
            problems.append(f"{where}: postcode {r['postcode']!r} is not a full UK postcode in standard form")
        pos = r.get("approximate")
        if pos is not None:
            if not (isinstance(pos, list) and len(pos) == 2 and all(isinstance(v, (int, float)) for v in pos)):
                problems.append(f"{where}: approximate must be [latitude, longitude]")
            elif not (UK_BOUNDS[0] <= pos[0] <= UK_BOUNDS[2] and UK_BOUNDS[1] <= pos[1] <= UK_BOUNDS[3]):
                problems.append(f"{where}: position {pos} is outside the UK")
        for source in r.get("sources", []):
            if not str(source.get("url", "")).startswith("https://") or not source.get("retrieved"):
                problems.append(f"{where}: every source needs an https url and a retrieved date")
        if r.get("status") == "active":
            missing = [f for f in REQUIRED_ACTIVE if not has_field(r, f)]
            if missing:
                problems.append(f"{where}: active centre is missing {', '.join(missing)}")
        if r.get("status") in ("needs_review", "closed") and not r.get("notes"):
            problems.append(f"{where}: {r.get('status')} needs a note saying why")
        if r.get("officialRoute"):
            problems.append(f"{where}: the registry must never mark a route as official")
    return problems


def generation_ready(record, vehicle="car"):
    """Complete, active and verified enough to generate practice routes from,
    for a vehicle class that has on-road tests at this centre."""
    return (record.get("status") == "active" and all(has_field(record, f) for f in REQUIRED_ACTIVE)
            and vehicle in classes_of(record))


def as_generator_centre(record):
    """The shape routegen.generate expects."""
    return {k: record[k] for k in ("id", "name", "address", "postcode", "approximate", "road", "positionSource")}


# --- GOV.UK "Find a driving test centre" -----------------------------------

FINDER = "https://www.gov.uk/find-driving-test-centre"


def polite(host, interval):
    """Wait until `interval` seconds have passed since the last request to
    `host` from ANY process on this machine. Several people or agents may run
    the tool at once; Nominatim's policy is at most one request a second."""
    path = pathlib.Path("/tmp") / f"routegen-rate-{host}.lock"
    with open(path, "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.seek(0)
        last = float(handle.read() or 0)
        wait = last + interval - time.time()
        if wait > 0:
            time.sleep(wait)
        handle.seek(0); handle.truncate(); handle.write(str(time.time())); handle.flush()
        fcntl.flock(handle, fcntl.LOCK_UN)


def _opener():
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", USER_AGENT)]
    return opener


def _text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def parse_finder(page):
    """Centres from a finder results page, nearest first. Uses the page's own
    address markup (street-address, locality, postal-code)."""
    start = page.find('id="results"')
    if start < 0:
        return []
    results = []
    for block in page[start:].split("place-list__item")[1:]:
        name = re.search(r"<h3[^>]*>(.*?)</h3>", block, re.S)
        if not name:
            continue
        street = [_text(x) for x in re.findall(r'class="street-address">(.*?)</span>', block, re.S)]
        locality = [_text(x) for x in re.findall(r'class="locality">(.*?)</span>', block, re.S)]
        postcode = re.search(r'class="postal-code">(.*?)</span>', block, re.S)
        postcode = _text(postcode.group(1)).upper() if postcode else None
        loc = re.search(r"loc:(-?\d+\.\d+)%2C(-?\d+\.\d+)", block)
        text = _text(block)
        tests = re.search(r"provides these types of tests:\s*(.*?)\.(\s|$)", text)
        results.append({
            "name": _text(name.group(1)),
            "addressLines": [x for x in street + locality if x],
            "postcode": postcode if postcode and POSTCODE.match(postcode) else None,
            "position": [round(float(loc.group(1)), 6), round(float(loc.group(2)), 6)] if loc else None,
            # The wheelchair sentence can follow the list without a full stop.
            "testTypes": _test_types(tests.group(1)) if tests else [],
            "wheelchairAccess": "if you use a wheelchair" in text and "cannot access" not in text,
        })
    return results


def _test_types(listed):
    """Test types are lower case apart from "ADI". The finder can run a notice
    straight on ("... bus You can access ...", "DVSA will make arrangements
    ...", "Workington Test Centre is temporarily moving"); cut it off."""
    types = []
    for item in listed.split(","):
        # A notice is a capitalised word followed by at least two more words.
        # Short codes the finder uses ("SC", "ADI part 3") are kept.
        item = item.strip()
        if item[:1].isupper() and len(item.split()) >= 4 and not item.startswith("ADI"):
            continue
        item = re.split(r"\s+(?=[A-Z]\w*\s+\w+\s+\w+)", item)[0]
        if item:
            types.append(item)
    return types


def finder_lookup(postcode, pause=1.0):
    """Ask the GOV.UK finder for the centres nearest a postcode."""
    opener = _opener()
    polite("www.gov.uk", pause)
    form = opener.open(FINDER, timeout=30).read().decode("utf-8", "replace")
    token = re.search(r'name="authenticity_token" value="([^"]+)"', form)
    data = urllib.parse.urlencode({"authenticity_token": token.group(1) if token else "", "postcode": postcode}).encode()
    polite("www.gov.uk", pause)  # a public service, not a bulk API
    page = opener.open(urllib.request.Request(FINDER, data=data), timeout=30).read().decode("utf-8", "replace")
    return parse_finder(page)


def postcode_info(postcode):
    """ONS Postcode Directory data via postcodes.io, or None if unknown."""
    url = "https://api.postcodes.io/postcodes/" + urllib.parse.quote(postcode)
    try:
        body = json.loads(_opener().open(url, timeout=30).read())
    except urllib.error.HTTPError:
        return None
    return body.get("result")


# postcodes.io place records use older names for some regions.
REGION_NAMES = {"East of England": {"east of england", "eastern"}}


def place_postcode(name, country=None, region=None):
    """A postcode in a place of this name (to start a finder search), or None.
    Prefers a town or city in the centre's own country and region."""
    url = "https://api.postcodes.io/places?limit=20&q=" + urllib.parse.quote(name)
    places = json.loads(_opener().open(url, timeout=30).read()).get("result") or []
    def rank(p):
        return (p.get("country") != country if country else 0,
                (p.get("region") or "").lower() not in REGION_NAMES.get(region, {region.lower()})
                if region and country == "England" else 0,
                p.get("local_type") not in ("City", "Town", "Suburban Area", "Village"),
                p.get("name_1", "").lower() != name.lower())
    for place in sorted(places, key=rank)[:1]:
        near = json.loads(_opener().open(
            f"https://api.postcodes.io/postcodes?lon={place['longitude']}&lat={place['latitude']}&limit=1&radius=2000",
            timeout=30).read())
        if near.get("result"):
            return near["result"][0]["postcode"]
    return None


STREET = re.compile(r"\b(road|rd|street|st|lane|ln|avenue|ave|way|drive|dr|hill|place|crescent|close|terrace|row|"
                    r"parade|boulevard|walk|wynd|brae|gate|bank|broadway|square|circus|green|mews|rise|vale|view|court|approach|batt|drove|grove|parkway)\.?"
                    r"(\s+(?:north|south|east|west))?$", re.I)
ABBREVIATIONS = {"rd": "Road", "st": "Street", "ln": "Lane", "ave": "Avenue", "dr": "Drive"}


def street_from_address(lines):
    """The first address part that reads as a street, without a house number.
    Abbreviations are expanded so the name can match map data."""
    for part in (p.strip() for line in lines for p in line.split(",")):
        # "Driving Test Centre Bridlington Units 23 & 24 Enterprise Way" -> "Enterprise Way"
        name = re.sub(r"^.*?\b(unit|units|suite|plot)\s+[0-9][0-9a-z\-/]*(\s*(&|and|-)\s*[0-9][0-9a-z\-/]*)*\s+",
                      "", part, flags=re.I)
        name = re.sub(r"^(off\s+)?[0-9][0-9a-z/]*(\s*[-–&]\s*[0-9][0-9a-z/]*)*\s+", "", name, flags=re.I)
        name = re.sub(r"^off\s+", "", name, flags=re.I).strip()
        # "Ground Floor Wedgnock House Wedgnock Lane" -> "Wedgnock Lane"
        name = re.sub(r"^.*\b(house|floor|building)\s+(?=\S+\s+\S)", "", name, flags=re.I)
        match = STREET.search(name)
        # A building, estate or park name is not a street, unless a street word
        # ends it ("Gibfield Park Avenue", "Arrowe Park Rd").
        if (re.search(r"\b(house|estate|park|centre|center|court|floor|dvsa|business|industrial)\b", name, re.I)
                and not (match and match.group(1).lower() not in ("court", "green", "view", "gate", "bank"))
                and not re.search(r"\b(road|street|lane|way|drive)\b", name, re.I)):
            continue
        if match and len(name.split()) >= 2:
            word = match.group(1).lower()
            return (name[:match.start()] + ABBREVIATIONS.get(word, match.group(1))
                    + (match.group(2) or ""))
    return None


NOMINATIM = "https://nominatim.openstreetmap.org/reverse"


def osm_nearest_road(position, pause=1.0):
    """Name of the road nearest a position (OpenStreetMap Nominatim, 1 request/s)."""
    polite("nominatim.openstreetmap.org", max(pause, 1.1))
    url = (NOMINATIM + "?format=jsonv2&zoom=17&lat=%f&lon=%f" % tuple(position))
    for attempt in range(2):
        try:
            body = json.loads(_opener().open(url, timeout=30).read())
            return (body.get("address") or {}).get("road")
        except urllib.error.HTTPError as error:
            # Nominatim answers 429 or 629 when it wants clients to slow down.
            if error.code in (429, 629) and attempt == 0:
                time.sleep(10); polite("nominatim.openstreetmap.org", 1.1); continue
            print(f"warning: Nominatim HTTP {error.code} at {position}; osmNearestRoad left empty", file=sys.stderr)
            return None
        except (urllib.error.URLError, ValueError) as error:
            print(f"warning: Nominatim failed at {position} ({error}); osmNearestRoad left empty", file=sys.stderr)
            return None


def record_from_finder(seed, found, today=None):
    """Complete a seeded record from a matching finder result. `road` is left to
    the reviewer when the first address line is not a plain street address."""
    today = today or datetime.date.today().isoformat()
    road = street_from_address(found["addressLines"])
    record = dict(seed)
    record.update({
        "address": ", ".join(found["addressLines"]),
        "postcode": found["postcode"],
        "approximate": found["position"],
        "positionSource": f"GOV.UK Find a driving test centre map position, retrieved {today}; not surveyed",
        "road": road,
        "testTypes": found["testTypes"],
        "wheelchairAccess": found["wheelchairAccess"],
        "sources": [{"url": FINDER, "retrieved": today, "fields": ["address", "postcode", "approximate", "testTypes"]}]
                   + [s for s in seed.get("sources", []) if s.get("url") != FINDER],
    })
    return record


def _key(name):
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def complete(path, ids=None, hints=None, lookup=None, today=None, log=print, nearest_road=osm_nearest_road):
    """Fill unverified records in one region file from the GOV.UK finder.

    A record becomes `active` only when the finder lists a centre with exactly
    its DVSA name and the address yields a street name; otherwise it becomes
    `needs_review` with a note for a person to resolve. Each finder page lists
    about ten nearby centres, so one lookup can complete several records. The
    file is rewritten after every record so an interrupted run can resume.
    """
    lookup = lookup or finder_lookup
    hints = hints or {}
    path = pathlib.Path(path)
    data = json.loads(path.read_text())
    seen = {}
    for i, record in enumerate(data["centres"]):
        if (ids and record["id"] not in ids) or (not ids and record["status"] != "unverified"):
            continue
        target = _key(record.get("dvsaName") or record["name"])
        if target not in seen:
            postcode = hints.get(record["id"]) or place_postcode(re.sub(r"\s*\(.*?\)", "", record["name"]),
                                                                  record.get("country"), record.get("region"))
            if not postcode:
                data["centres"][i] = dict(record, status="needs_review", notes="No postcode found for the place name; give a --hint.")
                log(f"{record['id']}: needs_review (no postcode for the place name)")
                path.write_text(json.dumps(data, indent=1) + "\n"); continue
            for found in lookup(postcode):
                seen.setdefault(_key(found["name"]), dict(found, searchedFrom=postcode))
        found = seen.get(target)
        if not found:
            near = [f["name"] for f in seen.values()][:5]
            data["centres"][i] = dict(record, status="needs_review",
                notes=f"Not listed by the GOV.UK finder near the place name (searched {len(seen)} results; e.g. {near}). Possibly closed or renamed.")
        else:
            updated = record_from_finder(record, found, today)
            if found["position"] and nearest_road:
                updated["osmNearestRoad"] = nearest_road(found["position"])
                if updated["osmNearestRoad"] and not any(src.get("url", "").startswith(NOMINATIM)
                                                         for src in updated["sources"]):
                    updated["sources"].append({"url": NOMINATIM, "retrieved": updated["sources"][0]["retrieved"],
                                               "fields": ["osmNearestRoad"]})
            if not found["postcode"] or not found["position"]:
                updated.update(status="needs_review", notes="Finder entry has no postcode or map position.")
            elif not classes_of(updated):
                updated.update(status="needs_review",
                               notes=f"The GOV.UK finder lists no on-road car, motorcycle or lorry tests here ({found['testTypes'] or 'none listed'}).")
            elif not updated.get("road"):
                updated.update(status="needs_review", notes=f"Set `road`: the street the centre is on could not be read from {found['addressLines']}.")
            else:
                updated["status"] = "active"; updated.pop("notes", None)
            data["centres"][i] = updated
        log(f"{record['id']}: {data['centres'][i]['status']}")
        path.write_text(json.dumps(data, indent=1) + "\n")
    return data
