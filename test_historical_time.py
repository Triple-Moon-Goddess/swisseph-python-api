"""
US births before the 1967 Uniform Time Act get the state's own daylight-time
rule, not the zone's reference city, and uncertain ones are marked for a check.

Run from the repo root:  .venv/bin/python test_historical_time.py
(the image runs it with every other test_*.py: scripts/image.sh build <tag>)

Fixture points are cities and the dates are picked for the rule they exercise;
none is a person's birth data.
"""
import os
import sys
from datetime import date, datetime

os.environ.setdefault("AUTH_MODE", "cloud-run-iam")
os.environ.pop("API_KEY", None)

import historical_time as ht

passes = failures = 0


def check(name, ok, detail=""):
    global passes, failures
    if ok:
        passes += 1
        print(f"  PASS {name}")
    else:
        failures += 1
        print(f"  FAIL {name} {detail}")


SPOKANE = (47.6588, -117.4260, "America/Los_Angeles")
LOS_ANGELES = (34.0522, -118.2437, "America/Los_Angeles")
PORTLAND = (45.5152, -122.6784, "America/Los_Angeles")
DALLAS = (32.7767, -96.7970, "America/Chicago")
NASHVILLE = (36.1627, -86.7816, "America/Chicago")
MILWAUKEE = (43.0389, -87.9065, "America/Chicago")
MINNEAPOLIS = (44.9778, -93.2650, "America/Chicago")
CHEYENNE = (41.1400, -104.8202, "America/Denver")
DENVER = (39.7392, -104.9903, "America/Denver")
COLUMBUS = (39.9612, -82.9988, "America/New_York")
NEW_YORK = (40.7128, -74.0060, "America/New_York")
WASHINGTON_DC = (38.9072, -77.0369, "America/New_York")
BOSTON = (42.3601, -71.0589, "America/New_York")
LONDON = (51.5074, -0.1278, "Europe/London")
OMAHA = (41.2565, -95.9345, "America/Chicago")
CHICAGO = (41.8781, -87.6298, "America/Chicago")
ATLANTA = (33.7490, -84.3880, "America/New_York")
SALT_LAKE_CITY = (40.7608, -111.8910, "America/Denver")
MONTGOMERY = (32.3792, -86.3077, "America/Chicago")
LOUISVILLE = (38.2527, -85.7585, "America/Kentucky/Louisville")
PHOENIX = (33.4484, -112.0740, "America/Phoenix")
ATCHISON = (39.5633, -95.1213, "America/Chicago")
DETROIT = (42.3314, -83.0458, "America/Detroit")
SEATTLE = (47.6062, -122.3321, "America/Los_Angeles")

PST, PDT, MST, MDT, CST, CDT, EST, EDT = -480, -420, -420, -360, -360, -300, -300, -240


def resolved(place, year, month, day, hour=12):
    lat, lon, zone = place
    return ht.resolve_birth_time(datetime(year, month, day, hour, 0), lat, lon, zone)


def expect(name, place, when, offset, source, flagged):
    got = resolved(place, *when)
    ok = (got.utc_offset_minutes, got.source, got.check) == (offset, source, flagged)
    check(name, ok, f"got {got.utc_offset_minutes} {got.source} check={got.check}")
    check(f"{name}: a reason is given exactly when flagged", (got.reason is not None) == flagged, got.reason)


print("1. calendar helpers")
check("last Sunday of April 1955", ht.last_sunday_april(1955) == date(1955, 4, 24))
check("last Sunday of September 1962", ht.last_sunday_september(1962) == date(1962, 9, 30))
check("last Sunday of October 1954", ht.last_sunday_october(1954) == date(1954, 10, 31))
check("fourth Sunday of May 1959/60/61",
      [ht.fourth_sunday_may(y) for y in (1959, 1960, 1961)]
      == [date(1959, 5, 24), date(1960, 5, 22), date(1961, 5, 28)])
check("Tuesday after Labor Day 1959/60/61",
      [ht.tuesday_after_labor_day(y) for y in (1959, 1960, 1961)]
      == [date(1959, 9, 8), date(1960, 9, 6), date(1961, 9, 5)])

print("\n2. which state a place is in")
STATES = {
    "WA": SPOKANE, "CA": LOS_ANGELES, "OR": PORTLAND, "TX": DALLAS, "TN": NASHVILLE,
    "WI": MILWAUKEE, "MN": MINNEAPOLIS, "WY": CHEYENNE, "CO": DENVER, "OH": COLUMBUS,
    "NY": NEW_YORK, "DC": WASHINGTON_DC, "MA": BOSTON, "NE": OMAHA, "IL": CHICAGO,
    "GA": ATLANTA, "UT": SALT_LAKE_CITY, "AL": MONTGOMERY, "KY": LOUISVILLE, "AZ": PHOENIX,
}
for code, (lat, lon, _zone) in STATES.items():
    check(f"{code}", ht.state_at(lat, lon) == code, ht.state_at(lat, lon))
check("Kansas City, Missouri", ht.state_at(39.0997, -94.5786) == "MO", ht.state_at(39.0997, -94.5786))
check("Kansas City, Kansas", ht.state_at(39.1141, -94.6275) == "KS", ht.state_at(39.1141, -94.6275))
check("El Paso, Texas", ht.state_at(31.7619, -106.4850) == "TX", ht.state_at(31.7619, -106.4850))
check("London is in no state", ht.state_at(51.5074, -0.1278) is None)
check("mid-Atlantic is in no state", ht.state_at(35.0, -45.0) is None)

print("\n3. a state's own rule replaces the reference city")
expect("Spokane, summer 1955: banned (Initiative 181)", SPOKANE, (1955, 7, 15), PST, "state-rule", False)
expect("Spokane, winter 1955", SPOKANE, (1955, 1, 15), PST, "state-rule", False)
expect("Los Angeles, summer 1955: unchanged", LOS_ANGELES, (1955, 7, 15), PDT, "iana", False)
expect("Spokane, summer 1961: daylight time back", SPOKANE, (1961, 7, 15), PDT, "iana", False)
expect("Spokane, 10 Oct 1962: ended 30 Sep", SPOKANE, (1962, 10, 10), PST, "state-rule", False)
expect("Spokane, summer 1962", SPOKANE, (1962, 7, 15), PDT, "state-rule", False)
expect("Nashville, summer 1955: banned 1949-66", NASHVILLE, (1955, 7, 15), CST, "state-rule", False)
expect("Milwaukee, summer 1950: illegal to 1956", MILWAUKEE, (1950, 7, 15), CST, "state-rule", False)
expect("Milwaukee, 10 Oct 1960: ended in September", MILWAUKEE, (1960, 10, 10), CST, "state-rule", False)
expect("Milwaukee, summer 1960", MILWAUKEE, (1960, 7, 15), CDT, "state-rule", False)
expect("Cheyenne, summer 1965: Wyoming stayed on standard", CHEYENNE, (1965, 7, 15), MST, "state-rule", False)
expect("Denver, summer 1965: unchanged", DENVER, (1965, 7, 15), MDT, "iana", False)
expect("Washington DC, summer 1946: none", WASHINGTON_DC, (1946, 7, 15), EST, "state-rule", False)
expect("Washington DC, 10 Oct 1955: ended in September", WASHINGTON_DC, (1955, 10, 10), EST, "state-rule", False)
expect("Dallas, summer 1964: none (congressional survey)", DALLAS, (1964, 7, 15), CST, "state-rule", False)

print("\n4. thin evidence: the rule is applied and the chart is flagged")
expect("Dallas, summer 1955", DALLAS, (1955, 7, 15), CST, "state-rule", True)
expect("Dallas, winter 1955: nothing to check", DALLAS, (1955, 1, 15), CST, "state-rule", False)
expect("Portland, summer 1955", PORTLAND, (1955, 7, 15), PST, "state-rule", True)
expect("Minneapolis, 10 May 1960: season starts late May", MINNEAPOLIS, (1960, 5, 10), CST, "state-rule", True)
expect("Minneapolis, summer 1960", MINNEAPOLIS, (1960, 7, 10), CDT, "state-rule", True)
expect("Boston, 10 Oct 1954: ran to end of October", BOSTON, (1954, 10, 10), EDT, "state-rule", True)

print("\n5. towns chose for themselves, or not researched: IANA kept, chart flagged")
expect("Spokane, summer 1951", SPOKANE, (1951, 7, 15), PDT, "iana", True)
expect("Columbus, summer 1955", COLUMBUS, (1955, 7, 15), EDT, "iana", True)
expect("Columbus, winter 1955: nothing to check", COLUMBUS, (1955, 1, 15), EST, "iana", False)
expect("Seattle area, summer 1949: IANA has none, towns had it", SPOKANE, (1949, 7, 15), PST, "iana", True)
expect("Dallas, summer 1966: no direct evidence", DALLAS, (1966, 7, 15), CDT, "iana", True)
expect("New York, summer 1930: towns chose", NEW_YORK, (1930, 7, 15), EDT, "iana", True)
expect("Boston, 1880: before standard time", BOSTON, (1880, 7, 15),
       resolved(BOSTON, 1880, 7, 15).utc_offset_minutes, "iana", True)

print("\n5a. 1920-1941: the state's rule from Doane, flagged as thin evidence")
expect("Omaha, 29 Aug 1930: Nebraska kept standard time", OMAHA, (1930, 8, 29, 15), CST, "state-rule", True)
omaha = resolved(OMAHA, 1930, 8, 29, 15)
check("Omaha 3:00 PM CST is 21:00 UT", (omaha.utc.day, omaha.utc.hour) == (29, 21), omaha.utc)
expect("Omaha, winter 1930: nothing to check", OMAHA, (1930, 1, 15), CST, "state-rule", False)
expect("Omaha, summer 1936: Central standard, not Chicago's EST", OMAHA, (1936, 7, 15), CST, "state-rule", True)
expect("Nashville, summer 1930", NASHVILLE, (1930, 7, 15), CST, "state-rule", True)
expect("Atlanta, summer 1930", ATLANTA, (1930, 7, 15), EST, "state-rule", True)
expect("Washington DC, summer 1930", WASHINGTON_DC, (1930, 7, 15), EST, "state-rule", True)
expect("Salt Lake City, summer 1920: Denver alone had it", SALT_LAKE_CITY, (1920, 7, 15), MST, "state-rule", True)
expect("Montgomery, 1 Aug 1941: statewide from 21 July", MONTGOMERY, (1941, 8, 1), CDT, "state-rule", True)
expect("Montgomery, 1 Jul 1941: not yet", MONTGOMERY, (1941, 7, 1), CST, "state-rule", True)
expect("Montgomery, 15 Oct 1941: ended 1 October", MONTGOMERY, (1941, 10, 15), CST, "state-rule", True)
expect("Chicago, summer 1930: towns chose", CHICAGO, (1930, 7, 15), CDT, "iana", True)
expect("Denver, summer 1920: Denver alone", DENVER, (1920, 7, 15), MDT, "iana", True)
expect("Atlanta, summer 1939: Atlanta and Albany chose", ATLANTA, (1939, 7, 15), EDT, "iana", True)
expect("Nashville, summer 1940: Nashville chose", NASHVILLE, (1940, 7, 15), CDT, "iana", True)
expect("Seattle, summer 1933: towns chose", SEATTLE, (1933, 7, 15), PST, "iana", True)
expect("Louisville, summer 1930: its own zone is kept", LOUISVILLE, (1930, 7, 15),
       resolved(LOUISVILLE, 1930, 7, 15).utc_offset_minutes, "iana", True)
check("Louisville: the reason names its own zone",
      resolved(LOUISVILLE, 1930, 7, 15).reason == ht.REASON_OWN_ZONE)
expect("Boston, summer 1930: Massachusetts matched New York", BOSTON, (1930, 7, 15), EDT, "iana", False)
expect("New York, summer 1920: statewide", NEW_YORK, (1920, 7, 15), EDT, "iana", False)
expect("Los Angeles, summer 1930: none, like the reference", LOS_ANGELES, (1930, 7, 15), PST, "iana", False)
expect("Seattle, summer 1934", SEATTLE, (1934, 7, 15), PST, "iana", False)
expect("Phoenix, summer 1930: no rule", PHOENIX, (1930, 7, 15), MST, "iana", False)
expect("Omaha, 15 Jan 1942: before War Time", OMAHA, (1942, 1, 15), CST, "iana", False)
expect("Omaha, 15 Oct 1945: after War Time", OMAHA, (1945, 10, 15), CST, "iana", False)
expect("Omaha, summer 1919: national daylight time", OMAHA, (1919, 7, 15), CDT, "iana", False)

print("\n5a2. 1883 to 1901: before pytz's zone records")
expect("Atchison, summer 1897: Central standard time", ATCHISON, (1897, 7, 15), CST, "standard-time", False)
expect("New York, winter 1890: Eastern standard time", NEW_YORK, (1890, 1, 15), EST, "standard-time", False)
expect("Los Angeles, summer 1895: Pacific standard time", LOS_ANGELES, (1895, 7, 15), PST, "standard-time", False)
expect("Denver, summer 1895: Mountain standard time", DENVER, (1895, 7, 15), MST, "standard-time", False)
expect("Chicago, 19 Nov 1883: the day after standard time", CHICAGO, (1883, 11, 19), CST, "standard-time", False)
expect("Chicago, 13 Dec 1901 noon: last day before the records", CHICAGO, (1901, 12, 13), CST, "standard-time", False)
expect("Chicago, 15 Dec 1901: the zone's own record", CHICAGO, (1901, 12, 15), CST, "iana", False)
expect("Chicago, summer 1910", CHICAGO, (1910, 7, 15), CST, "iana", False)
detroit = resolved(DETROIT, 1897, 7, 15)
expect("Detroit, summer 1897: its own zone, flagged", DETROIT, (1897, 7, 15),
       detroit.utc_offset_minutes, "iana", True)
check("Detroit 1897: the reason says the records start in 1901", detroit.reason == ht.REASON_NO_ZONE_RECORD)
expect("Chicago, summer 1880: before standard time, flagged", CHICAGO, (1880, 7, 15),
       resolved(CHICAGO, 1880, 7, 15).utc_offset_minutes, "iana", True)
late_1897 = ht.resolve_birth_time(datetime(1897, 7, 15, 22, 45), *ATCHISON)
check("Atchison 22:45 CST 1897 is 04:45 UT next day",
      (late_1897.utc.day, late_1897.utc.hour, late_1897.utc.minute) == (16, 4, 45), late_1897.utc)

print("\n5b. the rules table")
for state, rules in sorted(ht.STATE_RULES.items()):
    spans = sorted((r.first_year, r.last_year) for r in rules)
    overlap = any(a[1] >= b[0] for a, b in zip(spans, spans[1:]))
    check(f"{state}: no two rules cover the same year", not overlap and all(a <= b for a, b in spans), spans)
check("every 1920-1941 rule lies in 1920-1941",
      all(1920 <= r.first_year <= r.last_year <= ht.EARLY_RULES_END_YEAR
          for rules in ht.EARLY_RULES.values() for r in rules))
check("every 1920-1941 rule is MEDIUM (Doane alone)",
      all(r.confidence == ht.MEDIUM for rules in ht.EARLY_RULES.values() for r in rules))

print("\n6. left alone")
expect("New York, summer 1960", NEW_YORK, (1960, 7, 15), EDT, "iana", False)
expect("New York, summer 1943: national War Time", NEW_YORK, (1943, 7, 15), EDT, "iana", False)
expect("Spokane, summer 1943: national War Time", SPOKANE, (1943, 7, 15), PDT, "iana", False)
expect("Spokane, summer 1975", SPOKANE, (1975, 7, 15), PDT, "iana", False)
expect("Dallas, summer 1967: Uniform Time Act", DALLAS, (1967, 7, 15), CDT, "iana", False)
expect("London, summer 1955", LONDON, (1955, 7, 15), 60, "iana", False)

print("\n7. the UT moment")
spokane = resolved(SPOKANE, 1955, 7, 15)
check("Spokane noon PST is 20:00 UT", (spokane.utc.hour, spokane.utc.day) == (20, 15), spokane.utc)
late = ht.resolve_birth_time(datetime(1955, 7, 15, 23, 30), *SPOKANE)
check("Spokane 23:30 PST is 07:30 UT next day", (late.utc.day, late.utc.hour, late.utc.minute) == (16, 7, 30), late.utc)

print("\n8. the chart service")
try:
    import server
    from fastapi.testclient import TestClient
except ImportError as missing:
    print(f"  SKIPPED outside the image ({missing}); scripts/image.sh build runs it")
else:
    client = TestClient(server.app)
    lat, lon, _zone = SPOKANE
    body = dict(year=1955, month=7, day=15, hour=12, min=0, lat=lat, lon=lon)
    answer = client.post("/api/chart", json=body)
    check("/api/chart answers 200", answer.status_code == 200, answer.status_code)
    birth_time = answer.json().get("birth_time") or {}
    check("/api/chart reports the rule it used",
          (birth_time.get("utc_offset_minutes"), birth_time.get("source"), birth_time.get("check"))
          == (PST, "state-rule", False), birth_time)
    check("/api/chart names the zone", birth_time.get("time_zone") == "America/Los_Angeles", birth_time)
    summer = server.calculate_julian_day(1955, 7, 15, 12, 0, lat, lon)
    utc = server.swe.julday(1955, 7, 15, 20.0, server.swe.GREG_CAL)
    check("every endpoint's Julian Day uses the rule", abs(summer - utc) < 1e-9, summer - utc)
    flagged = client.post("/api/chart", json=dict(body, year=1951)).json()["birth_time"]
    check("/api/chart flags a town-by-town year", flagged["check"] is True and flagged["reason"], flagged)
    lat, lon, _zone = OMAHA
    omaha_body = dict(year=1930, month=8, day=29, hour=15, min=0, lat=lat, lon=lon)
    omaha_time = client.post("/api/chart", json=omaha_body).json()["birth_time"]
    check("/api/chart: Omaha 1930 on Central standard time, flagged",
          (omaha_time["utc_offset_minutes"], omaha_time["source"], omaha_time["check"])
          == (CST, "state-rule", True), omaha_time)
    omaha_jd = server.calculate_julian_day(1930, 8, 29, 15, 0, lat, lon)
    check("Omaha 1930 Julian Day is 21:00 UT",
          abs(omaha_jd - server.swe.julday(1930, 8, 29, 21.0, server.swe.GREG_CAL)) < 1e-9)
    lat, lon, _zone = ATCHISON
    early = client.post("/api/chart", json=dict(year=1897, month=7, day=15, hour=22, min=45,
                                                 lat=lat, lon=lon)).json()
    check("/api/chart: Atchison 1897 on Central standard time",
          (early["birth_time"]["utc_offset_minutes"], early["birth_time"]["source"])
          == (CST, "standard-time"), early["birth_time"])
    early_jd = server.calculate_julian_day(1897, 7, 15, 22, 45, lat, lon)
    check("Atchison 1897 Julian Day is 04:45 UT",
          abs(early_jd - server.swe.julday(1897, 7, 16, 4.75, server.swe.GREG_CAL)) < 1e-9)
    _cusps, angles = server.swe.houses(server.swe.julday(1897, 7, 16, 4.75, server.swe.GREG_CAL),
                                       lat, lon, b"P")
    check("Atchison 1897 Ascendant is the one cast at 04:45 UT",
          abs(early["houses"]["ascendant"]["longitude"] - angles[0]) < 1e-6
          if isinstance(early.get("houses", {}).get("ascendant"), dict) else False,
          early.get("houses", {}).get("ascendant"))
    ocean = client.post("/api/chart", json=dict(body, lat=0.0, lon=-30.0))
    check("/api/chart still answers where there is no zone", ocean.status_code == 200, ocean.status_code)

print(f"\n{passes} passed, {failures} failed")
sys.exit(1 if failures else 0)
