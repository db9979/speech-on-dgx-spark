"""Schwachstellen, what this computer really has installed (Dominik 2026-11-13 „1“, Paket 3): the one place that reads it.

- venvs: the Python packages of every environment PREFIX/venv-* (the stand-ins' venvs are not locked: what pip took on
  the day of the install is what runs). Read from the folder names NAME-VERSION.dist-info only: no file is opened,
  nothing is imported or run.
What is kept: package names and versions in a fixed character set (NAME, VER), counts. Never a path.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PREFIX  # noqa: E402

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\-]{0,63}")
VER = re.compile(r"[0-9][0-9A-Za-z.+!\-]{0,39}")
VENV = re.compile(r"venv-([a-z0-9\-]{1,20})")
MAX_VENVS = 12
MAX_PAKETE = 1500          # per venv


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def _sauber(pak):
    """{name: version} with only names and versions in the fixed character set, at most MAX_PAKETE."""
    out = {}
    for n, v in (pak or {}).items() if isinstance(pak, dict) else ():
        if isinstance(n, str) and isinstance(v, str) and NAME.fullmatch(n) and VER.fullmatch(v):
            out[norm(n)] = v
        if len(out) >= MAX_PAKETE:
            break
    return out


def venv_pakete(venv):
    """{name: version} of one environment, from the folder names *.dist-info in its site-packages."""
    out = {}
    for d in glob.glob(os.path.join(venv, "lib", "python3*", "site-packages", "*.dist-info")):
        base = os.path.basename(d)[:-len(".dist-info")]
        name, _, ver = base.partition("-")
        if name and ver:
            out[name] = ver
    return _sauber(out)


def venvs(prefix=PREFIX):
    """{venv name: {name: version}} of PREFIX/venv-* (the old copies venv-*.alt are left out)."""
    out = {}
    for v in sorted(glob.glob(os.path.join(prefix, "venv-*"))):
        m = VENV.fullmatch(os.path.basename(v))
        if m and os.path.isdir(v):
            out[m.group(1)] = venv_pakete(v)
        if len(out) >= MAX_VENVS:
            break
    return out


if __name__ == "__main__":
    print(json.dumps({k: len(v) for k, v in venvs().items()}))
