"""
Entry point for the BM32 XRR macros.

Load in the BLISS session with:
    user_script_load("/data/bm32/inhouse/STAFF/SAM/GitHub/XRR/xrr_macros.py", export_global=True)

All parts are executed in this script's namespace, in the order below, so they
can call each other exactly as when everything lived in a single file.

BLISS 2.x runs this script as a module of its own, starting from the session objects of
the setup, then copies its public names into the session. The macros therefore keep using
their own names: change an XRR_* constant with xrr_set(...), not by assigning it at the
prompt, and load your recipe files with load_recipes(path), not user_script_load.
Reloading resets the constants and XRR_CALIBRATION; load the recipe files again after it.
"""
import os as _os

_HERE = _os.path.dirname(_os.path.abspath(__file__))
_PARTS = (
    "common",
    "fitting",
    "optics_alignment",
    "sample_alignment",
    "sample_measurement",
    "recipes",
    "macros",
    "runner",
    "column_check",
    "loader_survey",
)

for _name in _PARTS:
    _path = _os.path.join(_HERE, "xrr", _name + ".py")
    with open(_path) as _f:
        exec(compile(_f.read(), _path, "exec"), globals())
