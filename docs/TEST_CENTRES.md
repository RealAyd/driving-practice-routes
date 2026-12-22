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

### Cars, motorcycles and lorries (22 December 2026)

A centre gets practice routes for each vehicle class that has on-road tests there, read from its GOV.UK test types (`routegen/vehicles.py`):

| Class | Test types | Library | Routing (Mapbox `driving`) | Target |
| --- | --- | --- | --- | --- |
| Car | car, Cars, Cars (and trailer), Extended test (category B) | `<id>` | no motorways, tolls or ferries | about 30 min |
| Motorcycle | motorcycle module 2 (on-road), Motorcycles (DVA) | `<id>-motorcycle` | no motorways, tolls or ferries; learner riders must not use motorways (Highway Code rule 253) | about 30 min |
| Lorry and bus | lorry and bus, LGV Cat C/C1, Buses Cat D, Minibus Cat D1 | `<id>-lorry` | motorways allowed; no tolls or ferries; `max_height` 4.0 m, `max_width` 2.55 m, `max_weight` 18 t | about 60 min |

Motorcycle module 1 is off-road manoeuvres only and gets no route. Lorry routes also get a **lorry limits** check against OpenStreetMap `maxheight`, `maxwidth`, `maxweight` and `hgv` tags (ways and height-restrictor nodes). A route that follows a restricted road fails. A short restricted section (under 40 m, which may be a branch at a junction), a height limit within 15 cm of the lorry, or an Overpass failure needs a person to look. The iOS app routes with car options only, so lorry routes cannot be published until it sends lorry options; the publication gate refuses them.

The ten lorry-only centres closed for car practice on 4 December are `active` again for lorry routes only (owner request, 22 December). Their earlier note is kept in `previousNotes`, and the generator still refuses them for cars.

**Mapbox cap.** Directions and Tilequery are each free up to 100,000 requests a month. `python3 -m routegen budget` counts requests from every committed `requests-log.json` over the last 31 days, not the calendar month, because Mapbox's billing period may not start on the 1st; generation stops at 60,000 per API in any 31 days (`MAPBOX_MONTHLY_CAP`), leaving 40,000 for the app and any other use of the token. A failed run still logs its requests, refused ones included. Parallel batch jobs share a pace of at most 240 Directions and 480 Tilequery requests a minute (Mapbox's limits are 300 and 600). Via points come from OpenStreetMap through roads, so a centre now needs only a few Tilequery requests.

**Batches.** `[generate batch=<name>]` runs `route-library/batches/<name>.txt` (lines of `centre-id vehicle`), five at a time, each checked against the cap first; one failure does not stop the rest. Workflow runs queue one at a time so the cap always sees the previous run's committed logs. A single centre: `[generate centre=<id> vehicle=<car|motorcycle|lorry>]`.

## Registry status (4 December 2026)

385 centres: 322 `active`, 11 `needs_review`, 52 `closed`. Every region has been completed with the procedure above; `check` reports 0 problems. `active` still means desk-checked from public sources, not visited. Nothing has been generated for any centre except Brentwood.

### Owner decisions (4 December 2026)

1. **Lorry/bus-only centres are closed for car practice**: `watnall`, `norwich-jupiter-road`, `enfield-brancroft-way`, `greenham`, `kirkham-lgv`, `inverness-seafield-road`, `exeter-lgv`, `plymouth-lgv`, `swindon-lgv`, `beverley-lgv`. Rule from now on: a centre the finder lists without car tests is closed for car practice. `complete` already refuses to make such a centre active.
2. **`ashford-london-middlesex`** stays closed, following DVSA, although the finder still listed it.
3. **Workington** starts routes from its temporary site (Allerdale House, CA14 3YJ, on William Street). The usual site is kept in the record's `permanentSite`; restore it when the finder notice is removed.
4. **Numbered roads are accepted** where OpenStreetMap gives no street name and the address names none: Benbecula (B892), Isle of Mull (A849), Isle of Tiree (B8065), Launceston (B3362). Each record's `notes` says why.
5. **Start road check at generation.** The generator looks for the registry `road` in Mapbox by its name, its Welsh/Gaelic/English name variants or its road number. If Mapbox has no such road within 400 m, generation stops with a message, after one lookup, instead of starting routes on another road. This covers Stornoway (Sràid a' Chidhe) and Pwllheli (Ffordd Caerdydd).

6. **Finder names that differ from DVSA's name** are the same centre and active: Greenford (Horsenden Lane) = "Greenford (London)", Carlisle LGV (Cars) = "Carlisle LGV", Widnes = "Widnes (Liverpool)", Birmingham (Cocks Moors) = "Birmingham (Cocks Moors Woods Leisure Centre)", Dunfermline (Vine) = "Dunfermline". `medway-ambley-road` ("Medway Ambely Road (Formally Gillingham LGV)") is closed under rule 1 until the finder lists car tests there.

### Other records needing review

Each record's `notes` gives the evidence.

| Centre | File | Reason |
| --- | --- | --- |
| `chesterfield` | east-midlands | Address street (Approach Road) not in OpenStreetMap |
| `grantham-somerby` | east-midlands | Address says Blue Harbour; OpenStreetMap has Cold Harbour |
| `bury-manchester` | north-west | Address says Smith Street; none in OpenStreetMap nearby |
| `londonderry` | northern-ireland | Address names no street; two candidates |
| `cookstown` | northern-ireland | Postcode centre 1.5 km from nidirect's map point |
| `omagh` | northern-ireland | Mullaghmena Park vs OpenStreetMap Mullaghmenagh Park Road |
| `dunoon` | scotland | Finder pin 2.6 km from the mapped centre; finder postcode probably wrong |
| `isle-of-skye-portree` | scotland | Finder gives no postcode |
| `wick` | scotland | No named road at the centre |
| `weston-super-mare` | south-west | Sunnyside Road or Sunnyside Road North |
| `bangor` | wales | No named road at the centre |

The finder also lists car test centres that are not in DVSA's car data and so are not in the registry: Isle of Skye (Broadford), South Uist and Lairg.
