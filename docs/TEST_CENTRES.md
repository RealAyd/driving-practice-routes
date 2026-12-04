# UK test centre registry

`route-library/centres/<region>.json` holds every UK practical car test centre the app may offer practice routes for: one file per English region, plus Scotland, Wales and Northern Ireland. Route generation reads centres only from here. A centre is generated only when its record is `active` and complete.

These are centre locations only. Routes generated from them are independent practice journeys, never official DVSA or DVA test routes. Do not add or imply official route information.

## Sources

| Data | Source | Licence |
| --- | --- | --- |
| Centre names, country, region, closures (Great Britain) | DVSA statistics DRT122F, car driving test availability by test centre | Open Government Licence v3.0 |
| Address, postcode, map position, test types, wheelchair access | GOV.UK [Find a driving test centre](https://www.gov.uk/find-driving-test-centre) | Open Government Licence v3.0 |
| Nearest road name at the position (cross-check only) | OpenStreetMap Nominatim reverse geocoding | ODbL |
| Place to start a finder search | postcodes.io (ONS Postcode Directory) | OGL |
| Northern Ireland centres | nidirect (DVA) | OGL |

Every record lists the sources it used, with the date retrieved.

## Record

| Field | Meaning |
| --- | --- |
| `id` | Lower-case slug, unique, never reused. Brentwood keeps `brentwood`. |
| `dvsaName` | Exact name in DRT122F (null in Northern Ireland). |
| `name` | Display name. |
| `country`, `region`, `operator` | DVSA in Great Britain, DVA in Northern Ireland. |
| `address`, `postcode` | As the official finder gives them. |
| `approximate` | `[latitude, longitude]` of the finder's map pin. Not a surveyed entrance. |
| `positionSource` | Where the position came from, ending "not surveyed". |
| `road` | Street the centre is on, spelt as in OpenStreetMap/Mapbox. The generator starts routes from the nearest point on it. |
| `osmNearestRoad` | Road OpenStreetMap gives at the pin. Evidence only. |
| `testTypes`, `wheelchairAccess` | From the finder. |
| `status` | `active`, `closed`, `needs_review` or `unverified`. |
| `notes` | Required for `closed` and `needs_review`: what is known and what is missing. |
| `sources` | `[{url, retrieved, fields}]`. |

`active` means the official finder lists the centre under its DVSA name, and the record has an address, postcode, position and road. It does not mean anyone has visited it.

## Tools

```bash
python3 -m routegen centres check                       # schema and consistency; must report 0 problems
python3 -m routegen centres summary                     # counts by file and status
python3 -m routegen centres lookup --postcode "CM14 5JN"  # official finder results near a postcode
python3 -m routegen centres complete --file wales.json  # fill every `unverified` record in a file
python3 -m routegen centres complete --file wales.json --ids cardiff-llanishen --hint cardiff-llanishen="<postcode near the centre>"
```

`complete` makes a record `active` only on an exact name match in the finder. Anything else becomes `needs_review` with a note. Requests to GOV.UK and Nominatim are limited to one a second across every process on the machine, so several people can run it at once.

## Completing a region

1. Run `complete` for the file.
2. For each `active` record, compare `road` with `osmNearestRoad`:
   - Same street, different spelling ("River Bank Road" / "Riverbank Road", "Sandy lane" / "Sandy Lane"): use the OpenStreetMap spelling.
   - Different streets (the pin is inside an estate or business park): keep the street from the address, unless the address clearly names an access road. Say which in `notes`.
3. For each `needs_review` record, resolve it using the sources above:
   - Not found near the place name: `lookup` from a postcode nearer the real centre (DVSA names are sometimes districts, such as "Birmingham (Kings Heath)"), then rerun `complete` with `--ids` and `--hint`.
   - Not listed anywhere, or DVSA data stopped: set `closed` with a note giving the evidence.
   - Street not readable from the address: set `road` from the address or OpenStreetMap, then `active`.
   - Leave `needs_review` with a clear note if the sources disagree or are unclear. Never guess.
4. `check` must report 0 problems.

Never invent an address, postcode or position. Every value must come from a listed source.

## Generating routes for a centre

Each centre's generation uses several hundred Mapbox requests (Brentwood: 435). Generate centre by centre, within the account's free allowance, and only with the owner's agreement. On the `route-library` branch, a commit message containing `[generate centre=<id>]` runs generation for that centre. The generator refuses any centre that is not `active` and complete.
