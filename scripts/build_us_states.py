"""Build data/us_states.json from the US Census cartographic boundary file.

Source (public domain): https://www2.census.gov/geo/tiger/GENZ2023/kml/cb_2023_us_state_5m.zip
Usage:  python -I scripts/build_us_states.py <path to cb_2023_us_state_5m.kml> data/us_states.json

The output maps each state's postal code to its outer boundary rings as
[lon, lat] pairs rounded to four decimals (about 11 m). historical_time.py
reads it to tell which state a birthplace is in, because the IANA zone name
alone (America/Los_Angeles) does not say.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET

KML = "{http://www.opengis.net/kml/2.2}"
COORD_DECIMALS = 4


def placemark_code(placemark):
    """The state's postal code from the placemark's STUSPS data field."""
    for data in placemark.iter(f"{KML}SimpleData"):
        if data.get("name") == "STUSPS":
            return data.text.strip()
    description = placemark.findtext(f"{KML}description") or ""
    match = re.search(r"STUSPS</th>\s*<td>([A-Z]{2})</td>", description)
    if not match:
        raise ValueError("placemark without a STUSPS code")
    return match.group(1)


def ring_points(coordinates_text):
    """[[lon, lat], ...] from a KML coordinates string, repeats dropped."""
    points = []
    for triple in coordinates_text.split():
        lon, lat = triple.split(",")[:2]
        point = [round(float(lon), COORD_DECIMALS), round(float(lat), COORD_DECIMALS)]
        if not points or points[-1] != point:
            points.append(point)
    return points


def outer_rings(placemark):
    rings = []
    for boundary in placemark.iter(f"{KML}outerBoundaryIs"):
        text = boundary.find(f"{KML}LinearRing/{KML}coordinates").text
        rings.append(ring_points(text))
    return rings


def build(kml_path):
    states = {}
    for placemark in ET.parse(kml_path).getroot().iter(f"{KML}Placemark"):
        states[placemark_code(placemark)] = outer_rings(placemark)
    return dict(sorted(states.items()))


if __name__ == "__main__":
    source, target = sys.argv[1], sys.argv[2]
    result = build(source)
    with open(target, "w") as handle:
        json.dump(result, handle, separators=(",", ":"))
    print(f"{len(result)} states, {sum(len(r) for rings in result.values() for r in rings)} points")
