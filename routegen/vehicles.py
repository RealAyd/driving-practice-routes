"""Vehicle profiles: what changes between car, motorcycle and lorry practice
routes. Facts from GOV.UK (checked 22 December 2026):

- Car: about 30 minutes of driving; the app excludes motorways.
- Motorcycle module 2: the test "normally takes about 40 minutes" including
  eyesight and questions, on "various road and traffic conditions, but not on
  motorways"; provisional motorcycle licence holders must not use motorways
  (Highway Code rule 253). Normal stops, an angle start and a hill start
  "where possible" happen during the ride.
  https://www.gov.uk/motorcycle-test/module-2-onroad-test
- Lorry and bus (C, C1, C+E, D, D1) part 3b: "1 hour of practical road
  driving". Learners in category C, C+E and D are not among the vehicle
  classes barred from motorways (SI 1982/1163 reg. 11), so motorways are
  allowed; tolls and ferries are not. Test vehicles: C at least 8 m long, 12 t
  MAM, 2.4 m wide; D at least 10 m long. No minimum height is set, so the
  height used for routing is a typical rigid test lorry with a box body.
  https://www.gov.uk/become-lorry-bus-driver/driver-cpc-part-3b-on-road-test
  https://www.gov.uk/rules-for-lorries-used-for-driving-tests
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Vehicle:
    key: str
    label: str
    target_seconds: int
    duration_pass: tuple  # minutes
    duration_warn: tuple  # minutes
    exclude: str
    forbidden_flags: frozenset
    start_radius: float
    max_radius: float
    dimensions: dict = field(default_factory=dict)  # Mapbox max_height / max_width / max_weight
    # Largest gap between reconnection points before the missed-turn check warns.
    # The app sends at most 25 waypoints, so an hour-long lorry route has
    # checkpoints about 2 km apart however they are placed.
    recovery_gap: float = 1600.0

    def mapbox_options(self):
        return {"exclude": self.exclude, **{k: str(v) for k, v in self.dimensions.items()}}

    def library_id(self, centre_id):
        return centre_id if self.key == "car" else f"{centre_id}-{self.key}"

    def source(self):
        extra = ", ".join(f"{k} {v}" for k, v in self.dimensions.items())
        return (f"Mapbox Directions API v5, mapbox/driving with the {self.label.lower()} options (exclude "
                f"{self.exclude.replace(',', ', ')}{'; ' + extra if extra else ''}; no U-turns at waypoints)")


CAR = Vehicle("car", "Car", 1800, (24, 36), (18, 45), "motorway,toll,ferry",
              frozenset({"restricted", "toll", "motorway", "ferry"}), 2600.0, 7000.0)
MOTORCYCLE = Vehicle("motorcycle", "Motorcycle", 1800, (24, 36), (18, 45), "motorway,toll,ferry",
                     frozenset({"restricted", "toll", "motorway", "ferry"}), 2600.0, 7000.0)
# Rigid category C test lorry: 4.0 m high box, 2.55 m wide (the legal maximum,
# so any width restriction counts), 18 t gross. Buses (D) are lower and lighter,
# so a route that suits this lorry suits a test bus.
LORRY = Vehicle("lorry", "Lorry and bus", 3600, (50, 70), (40, 80), "toll,ferry",
                frozenset({"restricted", "toll", "ferry"}), 5000.0, 16000.0,
                {"max_height": 4.0, "max_width": 2.55, "max_weight": 18}, recovery_gap=3500.0)

VEHICLES = {v.key: v for v in (CAR, MOTORCYCLE, LORRY)}

# GOV.UK finder test types that mean on-road tests of each kind run from a centre.
# Motorcycle module 1 (off-road manoeuvres) has no road route.
_TYPES = {
    "car": {"car", "cars", "cars (and trailer)", "extended practical driving test (category b)",
            "extended practical driving test (category b) extended practical driving test (category a)"},
    # GB finder: module 2; DVA (Northern Ireland): "Motorcycles" on-road tests.
    "motorcycle": {"motorcycle module 2 (on-road)", "motorcycles",
                   "extended practical driving test (category b) extended practical driving test (category a)"},
    "lorry": {"lorry and bus", "lgv cat c (and trailer)", "lgv cat c1 (and trailer)", "buses cat d",
              "buses cat d (and trailer)", "minibus cat d1", "minibus cat d1 (and trailer)"},
}


def classes_of(record):
    """Vehicle classes with on-road tests at this centre, from its test types.
    Records added by hand before the GOV.UK finder import (Brentwood, Worthing)
    have no test types; they were added as car test centres."""
    if not record.get("testTypes"):
        return {"car"}
    types = {t.strip().lower() for t in record["testTypes"]}
    return {key for key, names in _TYPES.items() if types & names}


def get(key):
    if key not in VEHICLES:
        raise KeyError(f"unknown vehicle {key!r}; one of {', '.join(VEHICLES)}")
    return VEHICLES[key]
