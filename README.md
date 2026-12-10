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
| `xrr/runner.py` | Sample-sheet runner (`run_sheet`): checks a spreadsheet of samples, then aligns, saves and measures each one with the recipes it names; default recipes `default_align`, `default_measure` |
| `xrr/column_check.py` | `check_column_height`: measures each loader's column height with two direct-beam vzpi scans (one at each end) and compares it with the sum of the thicknesses in the sheet; also gives the slot 1 interface vzpi |
| `xrr/macros.py` | Complete macros over sample series (optics checks + alignment + measurement) |
| `archive/ch7886_runs.py` | Dated, experiment-specific run scripts and non-XRR scans from ch7886 — reference only, not loaded |
| `legacy/ch7886.py` | Original macro file, unchanged |
| `examples/` | Example sample sheet and loader file for `run_sheet` |

## Running a sample sheet

```python
run_sheet("/path/samples.xlsx", "/path/loaders.yml", dry_run=True)  # check the sheet, print the plan
run_sheet("/path/samples.xlsx", "/path/loaders.yml")                # run it
run_sheet("/path/samples.xlsx", "/path/loaders.yml", only=["P0825"]) # rerun some samples
```

- **Sample sheet** (`.xlsx` or `.csv`, one row per sample): `loader`, `slot` (1, 2, ... in each loader, no gap),
  `name`, `thickness_mm`, and optionally `length_mm` (default 4), `align` and `measure` (recipe names,
  default `default_align` / `default_measure`, `none` to skip). Other columns reach the recipes in `sample.extra`.
- **Loader file**: one mempositions entry per loader with motors `[vypi, vzpi, vxpi]`
  (vzpi of the slot 1 interface). The same file can be opened in samplescope.
- **Recipes** are functions `recipe(sample)` written in any macro file loaded in the session, built from the
  elementary steps (`align_bg1_coarse2`, `align_vzpi_fine2`, `align_bg1_fine2`, `align_vxpi_converge`, ...).
  `sample.first_in_loader` and `sample.previous` let a recipe use narrower scans within a stack.
  Raise `XrrSampleFailed` (or any exception) to mark the sample failed: the run goes on with the next one.
- Before a run, `check_column_height(sheet, loader_file)` scans both ends of each loader's column in the
  direct beam and compares the measured height with the sheet (and slot 1's vzpi with the loader table).
- Each aligned position is saved as `<name>_dial`. A CSV log (dials, vzpi step, vxpi and bg1 changes,
  status, durations) is written next to the sheet.
