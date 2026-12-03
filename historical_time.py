"""Birth time to UT for United States births before the 1967 Uniform Time Act.

The IANA time zone database is built to be right from 1970. Before that it
keeps one reference city's daylight-time history per zone (Los Angeles,
Denver, Chicago, New York) and applies it to every place in the zone. From
1920 to 1966 each state, county or city chose for itself, so a summer birth
can come out one hour off: Spokane on 2 Aug 1955 gets Los Angeles's daylight
time although Washington had banned it (Initiative 181, 1953-1960).

resolve_birth_time() keeps the IANA answer everywhere it is reliable and
replaces it where a state's own rule is known. It also says when the answer
should be checked by a person: the town chose for itself, the evidence is
thin, or nobody has researched the year.

Sources for the rules: state statutes and ballot measures (Washington
Initiatives 181 and 210, Oregon's 1952 and 1962 measures, Wis. Stat. 175.09 and
1957 ch. 6, Minn. Laws 1959 Ex. Sess. ch. 46, Tenn. Acts 1949 ch. 5), the
Committee for Time Uniformity surveys for 1963-1965 printed in the US House
"Uniform Time" hearings of 1964 and 1966, Associated Press roundups, and
Doris Chase Doane, "Time Changes in the U.S.A." (1966). HIGH rules rest on the
first two; MEDIUM rules on the last two.

No birth data is logged here (test_no_birth_data_in_logs.py).
"""
import json
import os
from datetime import date, datetime, timedelta
from typing import Callable, NamedTuple, Optional

import pytz

STATES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "us_states.json")

# Kinds of rule.
STANDARD = "standard"   # standard time all year
DATES = "dates"         # daylight time between two known dates
LOCAL = "local"         # each town chose, or not researched: keep IANA, ask for a check

# How far a rule's evidence goes.
HIGH = "high"           # statute, ballot record or congressional survey
MEDIUM = "medium"       # one secondary compilation or newspaper roundup

FIRST_LOCAL_OPTION_YEAR = 1920      # national daylight time ended in 1919
UNIFORM_TIME_ACT_YEAR = 1967        # federal dates everywhere from April 1967
STANDARD_TIME_START = date(1883, 11, 18)   # US railroads adopted standard time
WAR_TIME_START = date(1942, 2, 9)   # national "War Time", all year
WAR_TIME_END = date(1945, 9, 30)
# Months in which some US place used daylight time in a local-option year.
DST_SEASON_FIRST_MONTH = 4
DST_SEASON_LAST_MONTH = 10
ONE_HOUR = timedelta(hours=1)
CHANGEOVER_HOUR = 2

REASON_LOCAL = "Towns in this state chose daylight time for themselves in this year."
REASON_THIN = "This state's rule for the year rests on limited evidence."
REASON_NOT_RESEARCHED = "Local daylight time before 1946 has not been researched."
REASON_BEFORE_STANDARD_TIME = "Before standard time (1883) each town kept its own local time."


class Rule(NamedTuple):
    first_year: int
    last_year: int
    kind: str
    confidence: str = HIGH
    start: Optional[Callable[[int], date]] = None
    end: Optional[Callable[[int], date]] = None


class BirthTime(NamedTuple):
    utc: datetime
    time_zone: str
    utc_offset_minutes: int
    source: str             # "iana" or "state-rule"
    check: bool
    reason: Optional[str]

    def as_dict(self):
        return {
            "time_zone": self.time_zone,
            "utc_offset_minutes": self.utc_offset_minutes,
            "source": self.source,
            "check": self.check,
            "reason": self.reason,
        }


# ── Dates ─────────────────────────────────────────────────────────────────────

def last_sunday(year: int, month: int) -> date:
    first_of_next = date(year + (month == 12), month % 12 + 1, 1)
    last_day = first_of_next - timedelta(days=1)
    return last_day - timedelta(days=(last_day.weekday() + 1) % 7)


def nth_sunday(year: int, month: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def labor_day(year: int) -> date:
    first = date(year, 9, 1)
    return first + timedelta(days=(0 - first.weekday()) % 7)


def last_sunday_april(year): return last_sunday(year, 4)
def last_sunday_september(year): return last_sunday(year, 9)
def last_sunday_october(year): return last_sunday(year, 10)
def fourth_sunday_may(year): return nth_sunday(year, 5, 4)
def tuesday_after_labor_day(year): return labor_day(year) + timedelta(days=1)


def fixed(month: int, day: int) -> Callable[[int], date]:
    return lambda year: date(year, month, day)


# ── Rules, 1946-1966 ──────────────────────────────────────────────────────────
# A state-year with no rule keeps the IANA answer with no check: research found
# no difference from the zone's reference city.

def _standard(first, last, confidence=HIGH):
    return Rule(first, last, STANDARD, confidence)


def _local(first, last):
    return Rule(first, last, LOCAL, MEDIUM)


def _dates(first, last, start, end, confidence=HIGH):
    return Rule(first, last, DATES, confidence, start, end)


# No daylight time 1946-1965 (medium before the 1963-65 congressional surveys),
# and no direct evidence for 1966.
def _no_daylight_time_until_1965(first=1946):
    return [_standard(first, 1962, MEDIUM), _standard(1963, 1965), _local(1966, 1966)]


STATE_RULES = {
    # Pacific zone (reference city Los Angeles)
    "WA": [_local(1948, 1952), _standard(1953, 1960),
           _dates(1962, 1962, last_sunday_april, last_sunday_september)],
    "OR": [_local(1948, 1952), _standard(1953, 1960, MEDIUM), _local(1961, 1962)],
    "NV": [_local(1949, 1949)],
    "ID": [_local(1946, 1966)],
    # Mountain zone (reference city Denver)
    "MT": [_local(1946, 1964), _standard(1965, 1965), _local(1966, 1966)],
    "WY": [_standard(1965, 1965), _local(1966, 1966)],
    "UT": [_standard(1965, 1965), _local(1966, 1966)],
    "NM": [_local(1946, 1964), _standard(1965, 1965), _local(1966, 1966)],
    # Central zone (reference city Chicago)
    "IL": [_local(1946, 1958)],
    "WI": [_standard(1946, 1956), _dates(1957, 1964, last_sunday_april, last_sunday_september)],
    "MN": [_local(1946, 1946), _standard(1947, 1956, MEDIUM), _local(1957, 1957),
           _dates(1958, 1958, fixed(4, 27), fixed(9, 2), MEDIUM),
           _dates(1959, 1965, fourth_sunday_may, tuesday_after_labor_day, MEDIUM)],
    "IA": [_local(1946, 1964), _dates(1965, 1965, fixed(5, 30), fixed(9, 6), MEDIUM)],
    "MO": [_local(1946, 1966)],
    "KS": [_standard(1946, 1966, MEDIUM)],
    "NE": _no_daylight_time_until_1965(),
    "SD": _no_daylight_time_until_1965(),
    "ND": [_standard(1946, 1965, MEDIUM), _local(1966, 1966)],
    "OK": _no_daylight_time_until_1965(),
    "TX": _no_daylight_time_until_1965(),
    "AR": _no_daylight_time_until_1965(),
    "LA": [_local(1946, 1946)] + _no_daylight_time_until_1965(1947),
    "MS": _no_daylight_time_until_1965(),
    "AL": [_standard(1946, 1966, MEDIUM)],
    "TN": [_local(1946, 1948), _standard(1949, 1966)],
    "KY": [_local(1946, 1967)],
    "IN": [_local(1946, 1969)],
    # Eastern zone (reference city New York)
    "ME": [_dates(1954, 1954, last_sunday_april, last_sunday_october, MEDIUM)],
    "NH": [_dates(1954, 1954, last_sunday_april, last_sunday_october, MEDIUM)],
    "MA": [_dates(1954, 1954, last_sunday_april, last_sunday_october, MEDIUM)],
    "RI": [_dates(1954, 1954, last_sunday_april, last_sunday_october, MEDIUM)],
    "VT": [_local(1946, 1954)],
    "NY": [_local(1946, 1954)],
    "PA": [_local(1946, 1964)],
    "DE": [_local(1946, 1959)],
    "MD": [_local(1946, 1965)],
    "DC": [_standard(1946, 1946),
           _dates(1947, 1947, fixed(5, 11), fixed(9, 21), MEDIUM),
           _dates(1948, 1948, fixed(5, 2), fixed(9, 26), MEDIUM),
           _dates(1955, 1955, last_sunday_april, last_sunday_september)],
    "WV": [_local(1946, 1962), _dates(1963, 1965, last_sunday_april, last_sunday_september, MEDIUM)],
    "VA": [_standard(1946, 1946), _local(1947, 1966)],
    "OH": [_local(1946, 1966)],
    "NC": _no_daylight_time_until_1965(),
    "SC": _no_daylight_time_until_1965(),
    "GA": _no_daylight_time_until_1965(),
    "FL": [_local(1946, 1946)] + _no_daylight_time_until_1965(1947),
}


# ── Which state a birthplace is in ────────────────────────────────────────────

class _StateBoundaries:
    """US state outlines from data/us_states.json, loaded once on first use."""

    def __init__(self):
        self._states = None

    def _load(self):
        with open(STATES_PATH) as handle:
            raw = json.load(handle)
        self._states = [
            (code, _bounding_box(ring), ring) for code, rings in raw.items() for ring in rings
        ]

    def state_at(self, lat: float, lon: float) -> Optional[str]:
        if self._states is None:
            self._load()
        for code, box, ring in self._states:
            if _in_box(box, lat, lon) and _in_ring(ring, lat, lon):
                return code
        return None


def _bounding_box(ring):
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    return (min(lons), min(lats), max(lons), max(lats))


def _in_box(box, lat, lon):
    return box[0] <= lon <= box[2] and box[1] <= lat <= box[3]


def _in_ring(ring, lat, lon):
    """Ray casting: does the point fall inside the closed ring of [lon, lat] pairs?"""
    inside = False
    previous = ring[-1]
    for point in ring:
        (x1, y1), (x2, y2) = previous, point
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
        previous = point
    return inside


_BOUNDARIES = _StateBoundaries()


def state_at(lat: float, lon: float) -> Optional[str]:
    """Postal code of the US state at a point, or None outside every state."""
    return _BOUNDARIES.state_at(lat, lon)


# ── The decision ──────────────────────────────────────────────────────────────

US_ZONES = frozenset(pytz.country_timezones["us"])


def rule_for(state: Optional[str], year: int) -> Optional[Rule]:
    for rule in STATE_RULES.get(state, ()):
        if rule.first_year <= year <= rule.last_year:
            return rule
    return None


def in_daylight_season(local: datetime) -> bool:
    return DST_SEASON_FIRST_MONTH <= local.month <= DST_SEASON_LAST_MONTH


def within_dates(rule: Rule, local: datetime) -> bool:
    """Is the wall-clock time inside the rule's daylight-time period?"""
    start = datetime.combine(rule.start(local.year), datetime.min.time()).replace(hour=CHANGEOVER_HOUR)
    end = datetime.combine(rule.end(local.year), datetime.min.time()).replace(hour=CHANGEOVER_HOUR)
    return start <= local < end


def _iana(aware: datetime, time_zone: str, check: bool = False, reason: Optional[str] = None) -> BirthTime:
    return BirthTime(aware.astimezone(pytz.utc), time_zone,
                     int(aware.utcoffset().total_seconds() // 60), "iana", check, reason if check else None)


def _state_rule(aware: datetime, time_zone: str, daylight: bool, check: bool) -> BirthTime:
    standard_offset = aware.utcoffset() - (aware.dst() or timedelta(0))
    offset = standard_offset + (ONE_HOUR if daylight else timedelta(0))
    utc = (aware.replace(tzinfo=None) - offset).replace(tzinfo=pytz.utc)
    return BirthTime(utc, time_zone, int(offset.total_seconds() // 60), "state-rule",
                     check, REASON_THIN if check else None)


def _iana_applies_daylight(aware: datetime) -> bool:
    return bool(aware.dst())


def _could_differ(aware: datetime, local: datetime) -> bool:
    """Only a time when daylight time was possible can be an hour off."""
    return in_daylight_season(local) or _iana_applies_daylight(aware)


def resolve_birth_time(local: datetime, lat: float, lon: float, time_zone: str) -> BirthTime:
    """The UT moment for a local wall-clock birth time at a place, and whether to check it."""
    aware = pytz.timezone(time_zone).localize(local)
    if time_zone not in US_ZONES or local.year >= 1970:
        return _iana(aware, time_zone)
    day = local.date()
    if day < STANDARD_TIME_START:
        return _iana(aware, time_zone, True, REASON_BEFORE_STANDARD_TIME)
    if local.year < FIRST_LOCAL_OPTION_YEAR or WAR_TIME_START <= day <= WAR_TIME_END:
        return _iana(aware, time_zone)
    if local.year < 1946:
        return _iana(aware, time_zone, _could_differ(aware, local), REASON_NOT_RESEARCHED)
    return _apply_state_rule(aware, local, lat, lon, time_zone)


def _apply_state_rule(aware, local, lat, lon, time_zone) -> BirthTime:
    rule = rule_for(state_at(lat, lon), local.year)
    if rule is None:
        return _iana(aware, time_zone)
    could_differ = _could_differ(aware, local)
    if rule.kind == LOCAL:
        return _iana(aware, time_zone, could_differ, REASON_LOCAL)
    check = could_differ and rule.confidence != HIGH
    daylight = rule.kind == DATES and within_dates(rule, local)
    return _state_rule(aware, time_zone, daylight, check)
