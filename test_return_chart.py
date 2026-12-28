"""Offline verification of /api/return-chart and the first-pass return rule.

Run from the repo root:  API_KEY=test .venv/bin/python test_return_chart.py

Calls the endpoint functions directly (no HTTP) and asserts against
independently known ephemeris facts. Fixture birth data is synthetic (no real
person): 1990-01-01 12:00, New York — the chart the other report tests use.
"""
import swisseph as swe
from fastapi import HTTPException

import server

FIXTURE_BIRTH = dict(
    birth_year=1990, birth_month=1, birth_day=1, birth_hour=12, birth_min=0,
    lat=40.7128, lon=-74.0060, house_type="placidus",
)
ANGLES = dict(server.RETURN_CHART_ASPECTS_DEFAULT)


def natal_positions():
    bjd = server.calculate_julian_day(1990, 1, 1, 12, 0, 40.7128, -74.0060)
    return {body: server.get_transit_lon(bjd, pid) for body, pid in server.INGRESS_PLANET_IDS.items()}


NATAL = natal_positions()


def iso_jd(iso: str) -> float:
    y, m, d = int(iso[0:4]), int(iso[5:7]), int(iso[8:10])
    hh, mm, ss = int(iso[11:13]), int(iso[14:16]), int(iso[17:19])
    return swe.julday(y, m, d, hh + mm / 60.0 + ss / 3600.0, swe.GREG_CAL)


def run(body, mode, anchor, **options):
    request = server.ReturnChartRequest(
        **FIXTURE_BIRTH, anchor_instant=anchor, body=body, period_mode=mode, natal_positions=NATAL, **options,
    )
    return server.get_return_chart(request, "test")


def main():
    failures = []

    def check(name, cond, detail=""):
        print(f"  [{'PASS' if cond else 'FAIL'}] {name} {detail}")
        if not cond:
            failures.append(name)

    print("group_return_passes")
    events = server.group_return_passes([0.0, 10.0, 30.0, 400.0, 765.0], 365.26)
    check("passes within half a period are one return", events == [[0.0, 10.0, 30.0], [400.0], [765.0]], str(events))

    print("Mercury — retrograde triple pass")
    for anchor in ("2021-12-31T19:00:00", "2022-06-01T19:00:00", "2022-12-31T19:00:00"):
        out = run("mercury", "current", anchor)
        check(f"anchor {anchor[:10]}: return = FIRST of three passes",
              out["return"]["moment"].startswith("2021-12-30") and len(out["return"]["passes"]) == 3,
              out["return"]["moment"])
    moment_lon = server.get_transit_lon(iso_jd(out["return"]["moment"]), swe.MERCURY)
    check("Mercury sits on its natal degree at the moment",
          abs(server.angle_separation(moment_lon, NATAL["mercury"])) < 0.001)
    check("period ends at the next return's first pass", out["period"]["end"].startswith("2023-02-08"))

    print("Solar")
    out = run("sun", "current", "2026-10-11T19:00:00")
    check("solar return on the birthday", out["return"]["moment"].startswith("2026-01-01"), out["return"]["moment"])
    days = iso_jd(out["period"]["end"]) - iso_jd(out["period"]["start"])
    check("solar period is one year", 364.5 < days < 366.5, f"{days:.2f}d")
    check("birthplace time zone returned", out["time_zone"] == "America/New_York", out["time_zone"])
    check("return chart carries 12 house cusps", len(out["chart"]["houses"]) == 12)

    print("Lunar — the return in effect, like every type")
    anchor = "2026-10-11T19:00:00"
    out = run("moon", "current", anchor)
    start, end = iso_jd(out["period"]["start"]), iso_jd(out["period"]["end"])
    check("Lunar period is one sidereal month", 27.0 < end - start < 27.7, f"{end - start:.2f}d")
    check("period contains the anchor", start <= iso_jd(anchor) < end)
    check("Moon on its natal degree at the return",
          server.angle_separation(server.get_transit_lon(start, swe.MOON), NATAL["moon"]) < 0.001)
    try:
        server.ReturnChartRequest(**FIXTURE_BIRTH, anchor_instant=anchor, body="moon", period_mode="lunation", natal_positions=NATAL)
        check("the New Moon window mode is gone", False)
    except Exception:
        check("the New Moon window mode is gone", True)

    print("Self-aspect windows (the planet's relationship with itself)")
    out = run("sun", "current", "2026-10-11T19:00:00")
    wins = out["self_windows"]
    ps, pe = iso_jd(out["period"]["start"]), iso_jd(out["period"]["end"])
    exact_count = {}
    for w in wins:
        exact_count[w["aspect"]] = exact_count.get(w["aspect"], 0) + len(w["exacts"])
    check("Sun: 1 conjunction (the return), 2 sextiles, 2 squares, 2 trines, 1 opposition exact",
          exact_count == {"Conjunction": 1, "Sextile": 2, "Square": 2, "Trine": 2, "Opposition": 1}, str(exact_count))
    conj = [w for w in wins if w["aspect"] == "Conjunction"]
    check("conjunction in orb at the period start is clamped to the start, and its exact is the return",
          conj[0]["enter_clamped"] and conj[0]["enter"] == out["period"]["start"]
          and abs(iso_jd(conj[0]["exacts"][0]["date"]) - ps) < 3e-4)
    check("conjunction still in orb at the period end is clamped to the end, with no exact (next cycle)",
          conj[-1]["exit_clamped"] and conj[-1]["exit"] == out["period"]["end"] and conj[-1]["exacts"] == [])
    worst_exact, worst_edge, inside = 0.0, 0.0, True
    for w in wins:
        angle = ANGLES[w["aspect"]]
        for hit in w["exacts"]:
            jd = iso_jd(hit["date"])
            inside = inside and iso_jd(w["enter"]) - 1e-4 <= jd <= iso_jd(w["exit"]) + 1e-4
            worst_exact = max(worst_exact, abs(server.angle_separation(server.get_transit_lon(jd, swe.SUN), NATAL["sun"]) - angle))
        for edge, clamped in ((w["enter"], w["enter_clamped"]), (w["exit"], w["exit_clamped"])):
            if not clamped:
                sep = server.angle_separation(server.get_transit_lon(iso_jd(edge), swe.SUN), NATAL["sun"])
                worst_edge = max(worst_edge, abs(abs(sep - angle) - 8.0))
    check("every exact is exact", worst_exact < 0.01, f"worst {worst_exact:.5f}°")
    check("every exact sits inside its window", inside)
    check("window edges are the 8° orb", worst_edge < 0.01, f"worst {worst_edge:.5f}°")
    check("windows in date order", [w["enter"] for w in wins] == sorted(w["enter"] for w in wins))

    out = run("saturn", "current", "2026-10-11T19:00:00")
    check("a retrograde Saturn lists more than one exact in a window",
          any(len(w["exacts"]) > 1 for w in out["self_windows"]))
    out = run("moon", "current", "2026-10-11T19:00:00")
    check("Lunar windows are found on the hourly walk (8 exact aspects in a month)",
          sum(len(w["exacts"]) for w in out["self_windows"] if w["aspect"] != "Conjunction") == 7
          and sum(len(w["exacts"]) for w in out["self_windows"] if w["aspect"] == "Conjunction") == 1)

    print("Saturn — first pass, current and upcoming")
    out = run("saturn", "current", "2026-10-11T19:00:00")
    check("2019 return starts at the FIRST pass (Feb), not a later pass",
          out["return"]["moment"].startswith("2019-02-07") and len(out["return"]["passes"]) == 3,
          out["return"]["moment"])
    check("not upcoming once it has happened", out["return"]["upcoming"] is False)
    out = run("saturn", "current", "2000-06-01T19:00:00")
    check("before the first return the upcoming return is used",
          out["return"]["upcoming"] is True and out["return"]["moment"].startswith("2019-02-07"))

    print("Uranus — first true return (age ~84)")
    out = run("uranus", "first", "2026-10-11T19:00:00")
    year = int(out["return"]["moment"][:4])
    check("Uranus return in the early 2070s", 2072 <= year <= 2074, out["return"]["moment"])
    check("flagged upcoming", out["return"]["upcoming"] is True)

    print("/api/returns uses the first pass")
    request = server.ReturnsRequest(
        **FIXTURE_BIRTH, anchor_instant="2019-06-01T19:00:00", bodies=["saturn"],
        natal_positions=NATAL, current_lat=40.7128, current_lon=-74.0060,
    )
    cycle = server.get_returns(request, "test")["returns"]["saturn"]["cycle"]
    check("anchor between passes → cycle starts at the first pass",
          cycle["start"].startswith("2019-02-07") and len(cycle["start_passes"]) == 3, cycle["start"])

    print("Natal chart for the biwheel")
    out = run("sun", "current", "2026-10-11T19:00:00")
    natal_chart = out["natal"]["chart"]
    check("natal chart carries 12 bodies, angles and 12 cusps",
          len(natal_chart["planets"]) == 12 and len(natal_chart["houses"]) == 12 and "ascendant" in natal_chart["angles"])
    check("natal Sun on the wheel is the natal Sun",
          server.angle_separation(natal_chart["planets"]["sun"]["longitude"], NATAL["sun"]) < 0.001)

    print("Birthplace-local anchor")
    request = server.ReturnChartRequest(
        **FIXTURE_BIRTH, anchor_instant="2026-10-11T12:00:00", anchor_local=True, body="sun",
        period_mode="current", natal_positions=NATAL,
    )
    out = server.get_return_chart(request, "test")
    check("noon New York (EDT) is 16:00 UT",
          abs(iso_jd(out["anchor_ut"]) - swe.julday(2026, 10, 11, 16.0, swe.GREG_CAL)) < 2 / 86400.0, out["anchor_ut"])

    print("Node and place of the return chart")
    anchor = "2026-10-11T19:00:00"
    away = dict(return_lat=51.5074, return_lon=-0.1278)
    plain = run("sun", "current", anchor)
    moment = iso_jd(plain["return"]["moment"])
    check("nothing asked for: True Node, birthplace zone",
          "true_node" in plain["chart"]["planets"] and "mean_node" not in plain["chart"]["planets"]
          and plain["return_time_zone"] == plain["time_zone"] == "America/New_York")
    check("naming the defaults changes nothing",
          run("sun", "current", anchor, node="true_node", return_lat=40.7128, return_lon=-74.0060) == plain)
    mean = run("sun", "current", anchor, node="mean_node")
    planets = mean["chart"]["planets"]
    expected = swe.calc_ut(moment, swe.MEAN_NODE, swe.FLG_SWIEPH)[0][0]
    check("the mean node is Swiss Ephemeris' mean node at the return",
          server.angle_separation(planets["mean_node"]["longitude"], expected) < 0.001 and "true_node" not in planets)
    check("the mean and true nodes differ",
          server.angle_separation(planets["mean_node"]["longitude"], plain["chart"]["planets"]["true_node"]["longitude"]) > 0.01)
    check("the South Node is opposite the node asked for",
          abs(server.angle_separation(planets["south_node"]["longitude"], planets["mean_node"]["longitude"]) - 180) < 0.001)
    check("the natal chart stays on the True Node, unchanged", mean["natal"] == plain["natal"])
    check("the node moves no planet",
          all(planets[b] == plain["chart"]["planets"][b] for b in server.INGRESS_PLANET_IDS))
    for body, mode in [(b, "current") for b in ("moon", "mercury", "venus", "sun", "mars", "jupiter", "saturn")] + [("uranus", "first")]:
        home, there = run(body, mode, anchor), run(body, mode, anchor, **away)
        houses, _ = server.calculate_houses_for_jd(iso_jd(there["return"]["moment"]), 51.5074, -0.1278, "placidus")
        check(f"{body}: angles and houses cast for the other place",
              server.angle_separation(there["chart"]["angles"]["ascendant"]["longitude"], houses["ascendant"]["longitude"]) < 0.02
              and server.angle_separation(there["chart"]["houses"]["house5"]["longitude"], houses["house5"]["longitude"]) < 0.02
              and there["chart"]["angles"]["ascendant"]["longitude"] != home["chart"]["angles"]["ascendant"]["longitude"])
        check(f"{body}: same moment, period, longitudes, natal chart and aspect windows",
              all(there[k] == home[k] for k in ("return", "period", "natal", "self_windows", "time_zone"))
              and all(there["chart"]["planets"][b]["longitude"] == home["chart"]["planets"][b]["longitude"] for b in server.INGRESS_PLANET_IDS))
    check("the place's zone is returned beside the birthplace's",
          (there["return_time_zone"], there["time_zone"]) == ("Europe/London", "America/New_York"))
    local = run("sun", "current", "2026-10-11T12:00:00", anchor_local=True, **away)
    check("a local anchor is read at the return's place: noon London (BST) is 11:00 UT",
          abs(iso_jd(local["anchor_ut"]) - swe.julday(2026, 10, 11, 11.0, swe.GREG_CAL)) < 2 / 86400.0, local["anchor_ut"])
    for name, bad in {
        "an unknown node": dict(node="lilith"), "a latitude with no longitude": dict(return_lat=51.5),
        "a longitude with no latitude": dict(return_lon=1.0), "a latitude out of range": dict(return_lat=91.0, return_lon=0.0),
        "a longitude out of range": dict(return_lat=0.0, return_lon=181.0),
    }.items():
        try:
            run("sun", "current", anchor, **bad)
            check(f"{name} is refused", False)
        except ValueError:
            check(f"{name} is refused", True)

    print("Brady's rule (pass_rule natal_motion): retrograde at birth, the retrograde pass")
    RULE = dict(pass_rule="natal_motion")

    def pacific_day(iso):
        # Every date asserted is in winter: Pacific is UT - 8 h.
        y, m, d, _ = swe.revjul(iso_jd(iso) - 8 / 24.0)
        return f"{y}-{m:02d}-{d:02d}"

    # Lisa's dates, 2026-12-28 (Mercury is retrograde in this chart).
    for anchor, first, chosen in (("2022-06-01T19:00:00", "2021-12-29", "2022-01-30"),
                                  ("2029-06-01T19:00:00", "2028-12-27", "2029-01-16"),
                                  ("2036-06-01T19:00:00", "2035-12-27", "2036-01-04")):
        out = run("mercury", "current", anchor, **RULE)
        moment = out["return"]["moment"]
        check(f"Mercury: {chosen}, not {first}", pacific_day(moment) == chosen and pacific_day(out["return"]["passes"][0]) == first
              and len(out["return"]["passes"]) == 3 and out["return"]["pass_rule"] == "natal_motion", moment)
        check("the return chart is cast for that pass: Mercury on its degree and retrograde",
              out["chart"]["planets"]["mercury"]["is_retro"]
              and server.angle_separation(out["chart"]["planets"]["mercury"]["longitude"], NATAL["mercury"]) < 0.001)
        houses, _ = server.calculate_houses_for_jd(iso_jd(moment), 40.7128, -74.0060, "placidus")
        check("and so are its houses", server.angle_separation(out["chart"]["angles"]["ascendant"]["longitude"], houses["ascendant"]["longitude"]) < 0.02)
        check("the period starts at that pass", out["period"]["start"] == moment)
        before = run("mercury", "current", f"{first}T23:59:00", **RULE)
        check("between the first and the retrograde pass the return before is still in effect, and ends at the retrograde pass",
              abs(iso_jd(before["period"]["end"]) - iso_jd(moment)) < 2 / 86400.0, before["period"]["end"])
        check("the first rule is unchanged", pacific_day(run("mercury", "current", anchor)["return"]["moment"]) == first)
    check("asking for no rule is the first rule", run("mercury", "current", "2022-06-01T19:00:00") ==
          run("mercury", "current", "2022-06-01T19:00:00", pass_rule="first"))

    natal_retro = {b: server.is_retrograde(server.calculate_julian_day(1990, 1, 1, 12, 0, 40.7128, -74.0060), pid)
                   for b, pid in server.INGRESS_PLANET_IDS.items()}
    check("retrograde in this chart: Mercury, Venus, Jupiter; direct: the rest to Uranus",
          [b for b in server.LIFETIME_RETURN_BODIES if natal_retro[b]] == ["mercury", "venus", "jupiter"], str(natal_retro))
    birth_jd = server.calculate_julian_day(1990, 1, 1, 12, 0, 40.7128, -74.0060)
    several = 0
    for body in ["moon"] + server.LIFETIME_RETURN_BODIES:
        pid, years = server.INGRESS_PLANET_IDS[body], 2 if body == "moon" else 90
        period = server.RETURN_PERIOD_DAYS[body]
        crossings = server.find_return_crossings(pid, NATAL[body], birth_jd, birth_jd + years * 365.25,
                                                 server.RETURN_STEP_DAYS[body], departed=False)
        events = server.group_return_passes(crossings, period)
        several += sum(len(e) > 1 for e in events)
        wrong = []
        # The scan's last return can be cut short; the endpoint sees all of it.
        for i, passes in enumerate(events[:-1] if body != "uranus" else events):
            retro = [jd for jd in passes if server.is_retrograde(jd, pid)]
            want = retro[0] if natal_retro[body] and len(passes) > 1 else passes[0]
            mode = "first" if body == "uranus" else "current"
            got = run(body, mode, server.jd_to_iso(want + 0.01), **RULE)
            if abs(iso_jd(got["return"]["moment"]) - want) > 2 / 86400.0 or len(got["return"]["passes"]) != len(passes):
                wrong.append((server.jd_to_iso(want), got["return"]["moment"]))
        check(f"{body}: every return over {years} years is the right pass of the full set ({len(events)} returns)", not wrong, str(wrong[:3]))
    check("some of those returns had more than one pass", several > 10, str(several))
    out = run("sun", "current", "2026-10-11T19:00:00", **RULE)
    again = run("sun", "current", "2025-06-01T19:00:00", **RULE)
    check("a return reads the same to the second from another anchor", again["period"]["end"] == out["return"]["moment"])
    try:
        run("sun", "current", "2026-10-11T19:00:00", pass_rule="last")
        check("an unknown rule is refused", False)
    except ValueError:
        check("an unknown rule is refused", True)

    if failures:
        print(f"\n{len(failures)} return-chart check(s) FAILED: {failures}")
        raise SystemExit(1)
    print("\nAll return-chart checks passed.")


if __name__ == "__main__":
    main()
