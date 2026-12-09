# XRR

BLISS macros for X-ray reflectivity (XRR) measurements on beamline BM32 at the ESRF.

## Loading in BLISS

```python
user_script_load("/data/bm32/inhouse/STAFF/SAM/GitHub/XRR/xrr_macros.py", export_global=True)
```

`xrr_macros.py` executes the files below in order, in one shared namespace.

## Layout

| File | Role |
|---|---|
| `xrr/common.py` | Shared helpers: Flint plot handle, attenuators (`try_to_move_filters`, `godb`), stored sample positions |
| `xrr/optics_alignment.py` | Optics/beam: mirror (`tunemir`), monochromator check, direct beam, beam size |
| `xrr/sample_alignment.py` | Sample alignment: `bg1` (θ), `vzpi` (height), `vxpi` (along beam), `vypi` (transverse), full sequences (`align`, `fast_align`, `alignAM`) |
| `xrr/sample_measurement.py` | XRR specular + background scans with online processing (`xrr_scan_ewoks2`, `measure`, `measureAM`) |
| `xrr/macros.py` | Complete macros over sample series (optics checks + alignment + measurement) |
| `archive/ch7886_runs.py` | Dated, experiment-specific run scripts and non-XRR scans from ch7886 — reference only, not loaded |
| `legacy/ch7886.py` | Original macro file, unchanged |
