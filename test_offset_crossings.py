"""/api/offset-crossings: the exact instants two bodies, or a body and a fixed point, stand a given distance apart.

Run inside the built image (README, Tests). Fixture birth data is synthetic (no real
person): 1990-01-01 12:00, New York, which is 17:00 UT.
"""
import contextlib
import io
import logging
import os
from datetime import datetime, timedelta

os.environ.setdefault("AUTH_MODE", "cloud-run-iam")
import server  # noqa: E402  (the server refuses to start with no auth mode)
from fastapi import HTTPException  # noqa: E402
from pydantic import ValidationError  # noqa: E402

BIRTH = dict(birth_year=1990, birth_month=1, birth_day=1, birth_hour=12, birth_min=0,
             lat=40.7128, lon=-74.0060, house_type="placidus")
BIRTH_UT = datetime(1990, 1, 1, 17)
YEAR_DAYS = 365.24219
SEXTILE, SQUARE, TRINE = [60, 300], [90, 270], [120, 240]


def run(pairs, days=90, **birth):
    return server.get_offset_crossings(
        server.OffsetCrossingsRequest(**{**BIRTH, **birth}, days=days, pairs=pairs), api_key="local")


def life_date(out, jd):
    return BIRTH_UT + timedelta(days=(jd - out["birth_jd"]) * YEAR_DAYS)


def refused(**request):
    try:
        server.OffsetCrossingsRequest(**{**BIRTH, "days": 90, "pairs": [], **request})
        return False
    except ValidationError:
        return True


def main():
    failures = []

    def check(name, cond, detail=""):
        print(f"  [{'PASS' if cond else 'FAIL'}] {name} {detail}")
        if not cond:
            failures.append(name)

    def near(name, out, key, expected, days):
        dates = [life_date(out, c["jd"]) for c in out["crossings"][key]]
        check(name, any(abs((d - expected).days) <= days for d in dates), str([str(d.date()) for d in dates]))

    chart = server.get_chart(server.ChartRequest(year=1990, month=1, day=1, hour=12, min=0, lat=40.7128, lon=-74.0060),
                             api_key="local")
    natal = {name: body["longitude"] for name, body in chart["planets"].items()}
    ascendant = chart["houses"]["ascendant"]["longitude"]
    pairs = [
        dict(key="phase", body="moon", from_body="sun", offsets=[0, 45, 90, 135, 180, 225, 270, 315]),
        dict(key="saturn-asc", body="saturn", from_longitude=ascendant, offsets=SQUARE),
        dict(key="moon-uranus", body="moon", from_body="uranus", offsets=SEXTILE),
        dict(key="moon-natal-uranus", body="moon", from_longitude=natal["uranus"], offsets=SEXTILE),
        dict(key="moon-natal-jupiter", body="moon", from_longitude=natal["jupiter"], offsets=TRINE),
        dict(key="moon-jupiter", body="moon", from_body="jupiter", offsets=TRINE),
        dict(key="venus-retrograde", body="venus", from_longitude=(natal["venus"] - 1) % 360, offsets=[0]),
        dict(key="never", body="pluto", from_longitude=(natal["pluto"] + 100) % 360, offsets=[0]),
    ]
    out = run(pairs)

    print("== the birth instant ==")
    check("birth_ut is 17:00:00 UT", out["birth_ut"] == "1990-01-01T17:00:00", out["birth_ut"])
    check("birth_jd is that instant", abs(out["birth_jd"] - server.swe.julday(1990, 1, 1, 17.0)) < 1e-5)

    check("birthplace time zone returned", out["time_zone"] == "America/New_York", out["time_zone"])

    print("== the expected progressions, as life dates ==")
    near("Saturn square natal Ascendant about July 2033", out, "saturn-asc", datetime(2033, 7, 15), 16)
    near("Moon sextile Uranus, both moving, about May 2035", out, "moon-uranus", datetime(2035, 5, 15), 16)
    near("Moon sextile natal Uranus about February 2035", out, "moon-natal-uranus", datetime(2035, 2, 15), 16)
    near("Moon trine natal Jupiter about January 2035", out, "moon-natal-jupiter", datetime(2035, 1, 15), 23)
    near("Moon trine Jupiter, both moving, about September 2034", out, "moon-jupiter", datetime(2034, 9, 15), 16)

    print("== the progressed Ascendant and Midheaven (Naibod) ==")
    opposition = [180]
    angles = run([dict(key="asc-mars", body="ascendant", from_longitude=natal["mars"], offsets=opposition),
                  dict(key="mc-pluto", body="midheaven", from_longitude=natal["pluto"], offsets=SQUARE)])
    near("Ascendant opposite natal Mars, about 25 August 2026", angles, "asc-mars", datetime(2026, 8, 25), 14)
    near("Midheaven square natal Pluto, about 7 January 2028", angles, "mc-pluto", datetime(2028, 1, 7), 14)
    sky = server.birth_sky(server.swe.julday(1990, 1, 1, 17.0), BIRTH["lat"], BIRTH["lon"])
    for angle in ("ascendant", "midheaven"):
        at_birth = server.progressed_angle_lon(sky.jd, angle, sky)
        check(f"the {angle} at birth is the natal one",
              abs(server.wrap180(at_birth - chart["houses"][angle]["longitude"])) < 2e-6, f"{at_birth:.6f}")
    crossing = angles["crossings"]["asc-mars"][0]["jd"]
    check("the crossing is exact to a second of arc",
          abs(server.wrap180(server.progressed_angle_lon(crossing, "ascendant", sky) - natal["mars"] - 180)) < 1 / 3600)
    year = server.progressed_angle_lon(sky.jd + 1, "midheaven", sky)
    armc_moved = (server.swe.cotrans((year, 0.0, 1.0), -sky.obliquity)[0] - sky.armc) % 360
    check("one day is 0.98564733 degrees of ARMC", abs(armc_moved - 0.98564733) < 1e-6, f"{armc_moved:.8f}")

    print("== every instant really is exact ==")
    worst = 0.0
    for pair in pairs:
        for c in out["crossings"][pair["key"]]:
            lon = server.get_transit_lon(c["jd"], server.INGRESS_PLANET_IDS[pair["body"]])
            ref = (server.get_transit_lon(c["jd"], server.INGRESS_PLANET_IDS[pair["from_body"]])
                   if "from_body" in pair else pair["from_longitude"])
            worst = max(worst, abs(server.wrap180(lon - ref - c["offset"])))
    check("within 1 second of arc", worst < 1 / 3600, f"worst {worst * 3600:.3f} arcsec")

    phases = [c["offset"] for c in out["crossings"]["phase"]]
    check("the lunar phases come in order, none skipped",
          all((b - a) % 360 == 45 for a, b in zip(phases, phases[1:])) and len(phases) >= 23, str(len(phases)))
    lunations = server.find_next_lunations(out["birth_jd"])
    for name, degrees in (("new_moon", 0), ("full_moon", 180)):
        first = next(c["jd"] for c in out["crossings"]["phase"] if c["offset"] == degrees)
        check(f"the first {name} is the one the lunation search finds", abs(first - lunations[name]["jd"]) < 1e-3)
    check("a retrograde planet's second pass is found", len(out["crossings"]["venus-retrograde"]) == 2,
          str(len(out["crossings"]["venus-retrograde"])))
    check("an offset never reached is an empty list", out["crossings"]["never"] == [])
    check("nothing is outside the search", all(out["birth_jd"] <= c["jd"] <= out["birth_jd"] + 90
                                                for found in out["crossings"].values() for c in found))

    print("== refusals ==")
    pair = dict(key="a", body="moon", from_body="sun", offsets=[0])
    check("a valid request is not refused", not refused(pairs=[pair]))
    for name, bad in [
        ("no pairs", dict(pairs=[])),
        ("too many pairs", dict(pairs=[{**pair, "key": str(i)} for i in range(201)])),
        ("a repeated key", dict(pairs=[pair, pair])),
        ("neither reference", dict(pairs=[dict(key="a", body="moon", offsets=[0])])),
        ("both references", dict(pairs=[{**pair, "from_longitude": 1}])),
        ("a body measured from itself", dict(pairs=[{**pair, "from_body": "moon"}])),
        ("an unknown body", dict(pairs=[{**pair, "body": "vulcan"}])),
        ("a progressed angle from a moving body", dict(pairs=[dict(key="a", body="ascendant", from_body="sun", offsets=[0])])),
        ("a body measured from a progressed angle", dict(pairs=[{**pair, "from_body": "midheaven"}])),
        ("an offset of 360", dict(pairs=[{**pair, "offsets": [360]}])),
        ("nine offsets", dict(pairs=[{**pair, "offsets": list(range(9))}])),
        ("a longitude over 360", dict(pairs=[dict(key="a", body="moon", from_longitude=361, offsets=[0])])),
        ("zero days", dict(pairs=[pair], days=0)),
        ("401 days", dict(pairs=[pair], days=401)),
        ("a latitude over 90", dict(pairs=[pair], lat=91)),
    ]:
        check(f"{name} is refused", refused(**bad))
    real_lookup = server.birth_time_at
    server.birth_time_at = lambda *args: None
    try:
        run([pair])
        check("a place with no time zone is refused", False)
    except HTTPException as e:
        check("a place with no time zone is refused", e.status_code == 422)
    finally:
        server.birth_time_at = real_lookup

    print("== logs ==")
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    logging.getLogger().addHandler(handler)
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        run([pair])
    logging.getLogger().removeHandler(handler)
    check("no birth data is logged", not any(s in buf.getvalue() for s in ("1990", "40.7128", "74.006")))
    check("the request is logged", "Offset crossings requested" in buf.getvalue())

    print(f"\n{'ALL PASS' if not failures else f'{len(failures)} FAILED: {failures}'}")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
