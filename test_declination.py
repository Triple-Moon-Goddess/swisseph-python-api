"""
/api/chart gives each body's declination, the Ascendant's and the MC's, and the
true obliquity at birth (the out-of-bounds line).

Run from the repo root:  .venv/bin/python test_declination.py
(the image runs it with every other test_*.py: scripts/image.sh build <tag>)

Fixture birth data is synthetic (no real person): 1990-01-01 12:00, New York,
the chart the other report tests use.
"""
import math
import os
import sys

os.environ.setdefault("AUTH_MODE", "cloud-run-iam")
os.environ.pop("API_KEY", None)

import swisseph as swe

import server

passes = failures = 0


def check(name, ok, detail=""):
    global passes, failures
    if ok:
        passes += 1
        print(f"  PASS {name}")
    else:
        failures += 1
        print(f"  FAIL {name} {detail}")


def formula_declination(lon, lat, obliquity):
    """Declination from ecliptic longitude and latitude, by the textbook rotation (Meeus 13.4)."""
    lon, lat, eps = (math.radians(x) for x in (lon, lat, obliquity))
    return math.degrees(math.asin(math.sin(lat) * math.cos(eps) + math.cos(lat) * math.sin(eps) * math.sin(lon)))


def ut_jd(year, month, day, hours):
    return swe.julday(year, month, day, hours, swe.GREG_CAL)


FIXTURE = dict(year=1990, month=1, day=1, hour=12, min=0, lat=40.7128, lon=-74.0060, house_type="placidus")
TOLERANCE = 1 / 3600  # one second of arc


print("true_obliquity")
eps_1990 = server.true_obliquity(ut_jd(1990, 1, 1, 17))
check("1990 obliquity is about 23°26'", 23.43 < eps_1990 < 23.45, eps_1990)

print("body_declination: agrees with the rotation of the ecliptic position, latitude included")
jd = server.calculate_julian_day(1990, 1, 1, 12, 0, 40.7128, -74.0060)
eps = server.true_obliquity(jd)
for name, planet_id in server.PLANETS.items():
    ecliptic, _ = swe.calc_ut(jd, planet_id, swe.FLG_SWIEPH)
    expected = formula_declination(ecliptic[0], ecliptic[1], eps)
    got = server.body_declination(jd, planet_id)
    check(f"{name} declination", abs(got - expected) < TOLERANCE, f"got {got} expected {expected}")

print("body_declination: the latitude is counted (a body far off the ecliptic)")
pluto_ecliptic, _ = swe.calc_ut(jd, swe.PLUTO, swe.FLG_SWIEPH)
latitude_zero = formula_declination(pluto_ecliptic[0], 0.0, eps)
check("Pluto's latitude moves its declination by more than a degree",
      abs(server.body_declination(jd, swe.PLUTO) - latitude_zero) > 1, pluto_ecliptic[1])

print("body_declination: known Sun positions")
check("Sun at the June 1990 solstice is about +23°26'",
      abs(server.body_declination(ut_jd(1990, 6, 21, 15.55), swe.SUN) - 23.44) < 0.01)
check("Sun at the December 1990 solstice is about -23°26'",
      abs(server.body_declination(ut_jd(1990, 12, 22, 3.12), swe.SUN) + 23.44) < 0.01)
check("Sun at the March 1990 equinox is about 0°",
      abs(server.body_declination(ut_jd(1990, 3, 20, 21.32), swe.SUN)) < 0.01)

print("point_declination: points on the ecliptic")
check("0° Aries is 0°", abs(server.point_declination(0.0, eps)) < 1e-9)
check("0° Cancer is the obliquity", abs(server.point_declination(90.0, eps) - eps) < 1e-9)
check("0° Capricorn is minus the obliquity", abs(server.point_declination(270.0, eps) + eps) < 1e-9)
check("15° Taurus matches the rotation",
      abs(server.point_declination(45.0, eps) - formula_declination(45.0, 0.0, eps)) < 1e-9)

print("/api/chart carries the declinations and the obliquity")
chart = server.get_chart(server.ChartRequest(**FIXTURE), "test")
missing = [name for name, body in chart["planets"].items() if not isinstance(body.get("declination"), float)]
check("every body has a declination", not missing and len(chart["planets"]) == len(server.PLANETS), missing)
for angle in ("ascendant", "midheaven"):
    point = chart["houses"][angle]
    expected = formula_declination(point["longitude"], 0.0, chart["obliquity"])
    check(f"{angle} declination", abs(point["declination"] - expected) < TOLERANCE, point.get("declination"))
check("obliquity at birth", abs(chart["obliquity"] - eps) < 1e-12, chart.get("obliquity"))
sun = chart["planets"]["sun"]
check("Sun on 1990-01-01 is about 23° south", -23.1 < sun["declination"] < -22.9, sun["declination"])
check("longitudes are unchanged by the new field",
      abs(sun["longitude"] - swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH | swe.FLG_SPEED)[0][0]) < 1e-12)

print("angle_speeds: the Ascendant and MC move as the Earth turns")
for angle in ("ascendant", "midheaven"):
    speed = chart["houses"][angle]["speed"]
    check(f"{angle} speed is a forward diurnal rate (100°-1000° a day)", 100 < speed < 1000, speed)
    # Independent check: the angle's longitude a minute later, from swe.houses.
    minute = 1 / 1440
    index = 0 if angle == "ascendant" else 1
    before = swe.houses(jd, FIXTURE["lat"], FIXTURE["lon"], b"P")[1][index]
    after = swe.houses(jd + minute, FIXTURE["lat"], FIXTURE["lon"], b"P")[1][index]
    stepped = ((after - before + 180) % 360 - 180) / minute
    check(f"{angle} speed matches the angle a minute later", abs(stepped - speed) / speed < 0.01, f"{stepped} vs {speed}")

print(f"\n{passes} passed, {failures} failed")
sys.exit(1 if failures else 0)
