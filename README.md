# XRR

BLISS macros for X-ray reflectivity (XRR) measurements on beamline BM32 at the ESRF.

## Loading in BLISS

```python
user_script_load("/data/bm32/inhouse/STAFF/SAM/GitHub/XRR/xrr_macros.py", export_global=True)
```

`xrr_macros.py` executes the files below in order, in one shared namespace.

BLISS 2.x runs it as a module of its own, starting from the session objects of the setup, and
copies its public names into the session. The macros keep using their own names, so:

- change a constant with `xrr_set(XRR_VXPI_TOLERANCE_MM=0.3)` (`xrr_set()` lists them), not by
  assigning it at the prompt, which only changes the session's copy;
- load a file of your own recipes with `load_recipes("/path/my_recipes.py")`, not
  `user_script_load` (a user script does not see the macros: `NameError` when the recipe runs);
- reloading resets the constants and the measured calibration (`XRR_CALIBRATION`); load the
  recipe files again afterwards.

Loading replaces the session's `align_bg1_fine`, `align_vzpi_fine`, `align_vxpi` and `godb`
(defined in the gmt setup, `scripts/gmt.py`) by the XRR versions, which have other defaults.
The names are kept on purpose: the XRR versions are meant to become the standard ones.

## Layout

| File | Role |
|---|---|
| `xrr/common.py` | Shared helpers: Flint plot handle, attenuators (`try_to_move_filters`, `godb`), stored sample positions |
| `xrr/fitting.py` | Checked fits for the alignment scans: `fit_peak` (Gaussian: bg1 and vzpi scans) and `fit_edge` (error-function step, e.g. vypi); result rejected if outside the scan or implausible, half-height estimate as fallback, `XrrSampleFailed` if nothing usable; scan channel helpers |
| `xrr/optics_alignment.py` | Optics/beam: mirror (`tunemir`), monochromator check, direct beam, beam size |
| `xrr/sample_alignment.py` | Sample alignment: `bg1` (θ), `vzpi` (height), `vxpi` (along beam), `vypi` (transverse), the sequence `align` |
| `xrr/sample_measurement.py` | XRR specular + background scans with online processing (`xrr_scan_ewoks`, `measure`), dark current and direct beam calibration |
| `xrr/recipes.py` | Recipes named in the sheets: defaults `default_align`, `default_measure`, shortcuts `fast_align`, `alignAM`, `measureAM`, and commented templates `custom_align` / `custom_measure` with every parameter written out, to copy and edit |
| `xrr/runner.py` | Sample-sheet runner (`run_sheet`): checks a spreadsheet of samples, then aligns, saves and measures each one with the recipes it names |
| `xrr/column_check.py` | `check_column_height`: measures each loader's column height with two direct-beam vzpi scans (one at each end) and compares it with the sum of the thicknesses in the sheet; also gives the slot 1 interface vzpi |
| `xrr/loader_survey.py` | `survey_loaders`: one vypi scan in the direct beam to find every mounted loader; `set_loader_vypi` writes the result to the loader file |
| `loaders/loaders_gmt.yaml` | Default loader file: vypi, column bottom and far end of each kinematic mount (km table values until measured) |
| `xrr/macros.py` | Complete macros over sample series (optics checks + alignment + measurement) |
| `archive/ch7886_runs.py` | Dated, experiment-specific run scripts and non-XRR scans from ch7886 — reference only, not loaded |
| `legacy/ch7886.py` | Original macro file, unchanged |
| `examples/` | `stacks_template.xlsx` (one sheet per stack, generic names: copy it for a new experiment), `samples_example.csv`, mounting file for `run_sheet` |
| `tests/beamline/` | Tests to run by hand on the beamline (`README.md`), with short recipes (`test_recipes.py`, 50-interval measurements) and a recipe sheet for the anonymized stack4 (`stack4_recipes.csv`) |
| `doc/` | User manual: `xrr_manual.tex` (source) and `xrr_manual.pdf`; `make_figures.py` draws the figures (data figures from the ihma726 run), `build_manual.py` renders the PDF from the .tex without LaTeX (weasyprint) |

## Running mounted stacks

Users prepare one sheet per stack (several sheets in one Excel file, or one file per stack) without
knowing where it will be mounted. The loader of each stack is given at mounting time:

```python
stacks = {1: "/path/FR_20261211.xlsx:SiSi", 2: "/path/FR_20261211.xlsx:SipSiC", 3: "/path/other.xlsx"}
run_sheet(stacks, dry_run=True)                  # check everything, print the plan per loader
run_sheet(stacks)                                # run
run_sheet(stacks, only=["L02_SipSiC_18_25"])     # rerun some samples
run_sheet("/path/mounting.yml")                  # same, with the assignment saved in a file
run_sheet(stacks, "/path/loaders.yaml")          # with another loader file
check_column_height(stacks)                      # column heights against the sheets
```

- **Sheet** (one per stack, column names in the first row): `slot` (1 = bottom-most, no gap), `name`
  (unique in the sheet), `thickness_mm`, and optionally `length_mm` (default 4), `align` and `measure`
  (function names, default `default_align` / `default_measure`, `none` to skip). The row under the
  column names may describe them (skipped if its `slot` is not a number). Other columns reach the
  recipes in `sample.extra`.
- **Names in BLISS** are prefixed with the loader: `SiSi_17_1000` in loader 1 is `L01_SiSi_17_1000`
  (sample, saved position `L01_SiSi_17_1000_dial`, run log).
- **Mounting** (`examples/mounting_example.yml`): `loader: file` or `loader: file:sheet`; a file with
  several sheets needs the sheet name.
- **Loader number = kinematic mount** (1-6 first row, 7-13 second row, as `km()` in the gmt setup).
- **Loader file** (default `loaders/loaders_gmt.yaml`): one mempositions entry per loader, in user
  positions (vypi and vzpi user positions differ from their dials on gmt), independent of the
  samples: vypi of the loader, vzpi of the bottom of the column, vxpi of the far end of the samples
  (+10 mm for km 1-6, -10 mm for km 7-13, loaders head to head). A sample of length L is centred at
  ±(10 - L/2); slot 1's interface is at the bottom + half its thickness, the next ones follow from
  the thicknesses. A loader missing from the file uses the km table. The same file can be opened
  in samplescope.
- **Measuring vypi** (needed when many loaders are mounted: the window where the beam crosses a
  single loader is narrow): `survey_loaders()` scans vypi across all loaders in the direct beam and
  suggests the centre of each loader's blocked zone; `set_loader_vypi({km: vypi, ...})` writes it
  to the loader file once and for all.
- **Recipes** (`xrr/recipes.py`): functions named in the sheet; write your own in a file loaded
  with `load_recipes(path)`, starting from the commented `custom_align` / `custom_measure` templates. A
  function with one required argument gets the sample (`recipe(sample)`, with `sample.first_in_loader`
  and `sample.previous` for narrower scans within a stack); a function whose arguments all have
  defaults (`align`, `alignAM`, `measure`, `measureAM`) is called without any. Raise `XrrSampleFailed`
  (or any exception) to mark the sample failed: the run goes on with the next one.
- `check_column_height` scans both ends of each column in the direct beam and compares the measured
  height with the sheet (and slot 1's vzpi with the estimate).
- Each aligned position is saved as `<name>_dial` (overwritten without asking). A CSV log (source,
  user and dial positions, vzpi step, vxpi and bg1 changes, status, durations) is written next to
  the mounting file.
- **Aligned samples in samplescope:** the user vypi, vzpi, vxpi of each aligned sample also go to a
  database named after the position object (`pos_aligned` for `pos`, `tpos_aligned` for `tpos`):
  "Select Database" in samplescope. `update_aligned_positions(pos)` rewrites it from the saved
  dials (earlier alignments, changed offsets). Do not open `gmt` itself in samplescope: its
  positions are dials.
