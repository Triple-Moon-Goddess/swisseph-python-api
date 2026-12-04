"""
test_requirements_pinned.py — every Python package in the image is pinned in requirements.txt.

A rebuild exists to pick up Debian fixes (scripts/image.sh builds with the cache off). It must not also
change the Python packages: on 2026-12-04 a rebuild for OpenSSL 3.5.10 pulled opentelemetry-api 1.46.0,
which fastapi 0.150.0 does not pin, and every request failed. So every line of requirements.txt is an
exact pin, and, inside the built image, every package installed in the image's own site-packages (the
test layer's tools live elsewhere) is listed there at the version installed.
Run from the repo root:  python test_requirements_pinned.py
"""
import importlib.metadata as md
import os
import re
import sys

failures = 0


def ok(cond, msg):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + msg)
    if not cond:
        failures += 1


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def read_pins(path):
    pins, bad = {}, []
    for raw in open(path, encoding="utf-8"):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)(\[[A-Za-z0-9,._-]+\])?==([A-Za-z0-9.+!-]+)", line)
        if m:
            pins[norm(m.group(1))] = m.group(3)
        else:
            bad.append(line)
    return pins, bad


def unpinned(installed, pins):
    """installed: {name: version}. Returns the packages not listed in pins or at another version."""
    return sorted(f"{n} {v} (pinned: {pins.get(n, 'not listed')})" for n, v in installed.items() if pins.get(n) != v)


here = os.path.dirname(os.path.abspath(__file__))
pins, bad = read_pins(os.path.join(here, "requirements.txt"))
ok(not bad, f"every requirements.txt line is an exact == pin (not: {bad})")
ok("opentelemetry-api" in pins, "opentelemetry-api is pinned (the 2026-12-04 break)")

# The checker itself: a matching set passes; a drifted package and an unlisted one are both caught.
ok(unpinned({"fastapi": "0.150.0"}, {"fastapi": "0.150.0"}) == [], "a package at its pinned version passes")
ok(len(unpinned({"opentelemetry-api": "1.46.0"}, {"opentelemetry-api": "1.45.3"})) == 1, "a package at another version is caught")
ok(len(unpinned({"newdep": "1.0"}, {})) == 1, "a package not listed is caught")

SITE = "/usr/local/lib/python3.11/site-packages"
if not os.path.exists(os.path.join(here, "Dockerfile")) and os.path.isdir(SITE):
    # Inside the image. pip, setuptools and wheel are removed by the Dockerfile (test_no_pip_in_image.py).
    installed = {norm(d.metadata["Name"]): d.version for d in md.distributions(path=[SITE])}
    ok(len(installed) == len(pins), f"the image's site-packages holds {len(installed)} packages, requirements.txt pins {len(pins)}")
    drift = unpinned(installed, pins)
    ok(not drift, f"every installed package is pinned at its installed version (not: {drift})")

print("FAILED" if failures else "All requirements-pin checks passed.")
sys.exit(1 if failures else 0)
