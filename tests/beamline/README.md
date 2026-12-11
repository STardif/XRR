# Beamline tests of the XRR macros

Tests to run by hand in the BLISS session on gmt, after the December 2026 changes
(commit dc47b8e). They move motors and close shutters: only a person at the beamline
should run them, not an agent. Sections 1 and 2 move nothing and need no beam.

- **Sample names.** The tests use the anonymized sheets of `examples/stacks_template.xlsx`,
  which have the same layout as the real loaders. The real names are never used: in BLISS the
  samples are `L01_sampleA`, `L01_sampleB`, ... (loader prefix + sheet name).

  | Sheet | Samples | Thickness |
  |---|---|---|
  | stack1 | 18 | 1.3 mm |
  | stack2 | 18 | 1.15 mm |
  | stack3 | 18 | 1.0 mm |
  | stack4 | 4 | 1.55 mm |
- **Short measurements.** `test_recipes.py` measures the default psi range in 50 intervals
  instead of 440, about 4 min per sample instead of about 30. The alignment is the real one:
  it is what is being tested.
- **Nothing written in the real records.** Positions go to a separate position database
  (`tpos`). The run logs and check results go to `/tmp`.

| Section | What | Moves | Time |
|---|---|---|---|
| 0 | set-up at the prompt | nothing | 2 min |
| 1 | loading, name space, constants, recipes | nothing | 5 min |
| 2 | sheets and plans (dry runs) | nothing | 5 min |
| 3 | dark current | shutter 2 | 5 min |
| 4 | go to a sample with the runner | sample stage | 2 min |
| 5 | alignment, function by function | sample stage, attenuators | 35 min |
| 6 | short measurements | sample stage, psi | 20 min |
| 7 | the runner: one loader, failures, Ctrl-C, samplescope | everything | 75 min |
| 8 | column height, loader survey | sample stage | 15 min |
| 9 | optional: mirror, monochromator, beam size | optics | 20 min |
| 10 | clean-up | nothing | 2 min |

Report each step as OK or with what was printed (see "What to send back" at the end). The step
numbers (5.6, ...) are there for that.

## 0. Set-up

```python
user_script_load("/data/bm32/inhouse/STAFF/SAM/GitHub/XRR/xrr_macros.py", export_global=True)
XRR = "/data/bm32/inhouse/STAFF/SAM/GitHub/XRR"
T = XRR + "/examples/stacks_template.xlsx"
# key = kinematic mount (loader number) where each anonymized stack is mounted;
# leave out the stacks that are not mounted
MOUNT = {1: T + ":stack1", 2: T + ":stack2", 3: T + ":stack3", 4: T + ":stack4"}
LOG = "/tmp/xrr_test_run.csv"            # run log: any file the session can write
tpos = mempositions(dbname="xrr_test")   # test positions, kept out of pos
```

In the commands below, loader 1 holds stack1 and loader 4 holds stack4. Replace 1, 4,
`L01_` and `L04_` by the km numbers actually used.

**Always give `positions=tpos` and `log=LOG` to `run_sheet` in these tests.** Without them it
saves the positions in `pos` and writes the log next to the sheet.

## 1. Loading and name space (no motion)

- [ ] **1.1 Loading.** The `user_script_load` of section 0 runs without error, and BLISS
  prints `Replace [...] in session env`. The list should hold at least the names shared with
  the gmt setup: `align_bg1_fine`, `align_vzpi_fine`, `align_vxpi`, `godb`. Write down the
  exact list.
- [ ] **1.2 The XRR versions are at the prompt.**
  - `help(align_vxpi)` starts with "Put the bg1 rotation axis at the centre of the sample
    along the beam (vxpi)".
  - `go` is not in the "Replace" list: it stays the session's.
- [ ] **1.3** `xrr_set()` lists the constants with their values, among them
  `XRR_VXPI_TOLERANCE_MM = 0.25`, `XRR_DEFAULT_ALIGN = 'default_align'`,
  `XRR_DEFAULT_MEASURE = 'default_measure'` and
  `XRR_MEASURE_COUNTERS = ('detc', 'det', 'mon4', 'attn')`. `measure_counters()` returns
  these four counters, with no NameError.
- [ ] **1.4** `xrr_set(XRR_VXPI_TOLERANCE_MM=0.3)` prints `XRR_VXPI_TOLERANCE_MM: 0.25 -> 0.3`,
  and `XRR_VXPI_TOLERANCE_MM` typed at the prompt gives 0.3. Put it back with
  `xrr_set(XRR_VXPI_TOLERANCE_MM=0.25)`.
- [ ] **1.5** `xrr_set(XRR_NOT_THERE=1)` raises
  `KeyError: "unknown constant(s) ['XRR_NOT_THERE']; xrr_set() lists them"`.
- [ ] **1.6** `load_recipes(XRR + "/tests/beamline/test_recipes.py")` prints
  `loaded .../tests/beamline/test_recipes.py: measure_short, test_fail, test_measure, test_measure_fit, test_measure_scan, test_show`,
  with no orange message.
- [ ] **1.7** `XRR_CALIBRATION` gives `{'dark_current': 2000, 'direct_beam_amp': 64351}`.
- [ ] **1.8 Measurement group of the fast scans.** `MG_gmt_fscan` at the prompt lists `det`
  as enabled, and `check_fast_scan_counters()` returns the enabled counters, with the full
  name of `det` among them (for example `p201_gmt:det`). If it raises "MG_gmt_fscan has no det
  enabled", the fast scans would record nothing (every fit of sections 5 and 8 would fail):
  run the fix it prints, for example `MG_gmt_fscan.add(det)`, then 1.8 again.
- [ ] **1.9 (optional) Detector restart.** `XRR_DETECTOR_RESTART` is `'restartNaI'`. If
  restarting the detector while it works is harmless, `restart_detector("test")` prints a red
  "detector switched off (test): ... restarting it with restartNaI()" line, restarts the
  detector and writes a line in the logbook; `sct(1, det)` counts again afterwards.

## 2. Sheets and plans (no motion)

- [ ] **2.1 Dry run of the anonymized stacks.**
  `run_sheet(MOUNT, positions=tpos, log=LOG, dry_run=True)`.
  - The .xlsx is read without openpyxl (standard library; pandas only builds the table).
    Before the dry run, `read_excel_sheet(T, "stack1")[1]` shows the sheet: 19 rows (the
    description row, then slots 18 to 1, `sampleR` to `sampleA`, thickness 1.3).
    Any error here: write it down and go on with section 3; the runner tests need the sheets.
  - For each loader, the plan prints the line "loader 1 <- .../stacks_template.xlsx:stack1:
    18 samples, column 23.400 mm, vypi ... (loader file)", then one row per sample, from
    `L01_sampleA` (slot 1) to `L01_sampleR` (slot 18), each with
    `default_align / default_measure`.
  - `vzpi est` of slot 1 is 74.7 − t/2, where t is the thickness of slot 1:

    | Stack | Slot 1 vzpi est | Step from slot to slot |
    |---|---|---|
    | stack1 | 74.050 | −1.3 |
    | stack2 | 74.125 | −1.15 |
    | stack3 | 74.200 | −1.0 |
    | stack4 | 73.925 | −1.55 |
  - `vxpi est` is 8.000 for km 1-6 and −8.000 for km 7-13 (4 mm samples).
  - An orange "loader file: loader(s) [...] not mounted, ignored" line is normal: the loader
    file lists all 13 km.
  - The run ends with "dry run: stacks accepted, nothing moved".
- [ ] **2.2 Log folder warning.** `run_sheet(MOUNT, positions=tpos, dry_run=True)`, without
  `log`. If the session cannot write in `examples/`, an orange line says
  "the run log cannot be written in .../examples: give log=<writable file>". Write down
  whether it appears.
- [ ] **2.3 Test recipes as defaults.** `xrr_set(XRR_DEFAULT_MEASURE="test_measure")`, then
  the dry run of 2.1 again: the samples now show `default_align / test_measure`.
- [ ] **2.4 Recipes named in the sheet.**
  `run_sheet({4: XRR + "/tests/beamline/stack4_recipes.csv"}, positions=tpos, log=LOG, dry_run=True)`
  gives:

  | Sample | Recipes |
  |---|---|
  | `L04_sampleA` | `default_align / test_measure` |
  | `L04_sampleB` | `test_fail / none` |
  | `L04_sampleC` | `default_align / test_measure_fit` |
  | `L04_sampleD` | `test_show / none` |
- [ ] **2.5 Refused and YAML mountings.**
  - `run_sheet({4: T + ":stack4", 5: T + ":stack4"}, positions=tpos, dry_run=True)` raises
    `ValueError` "mounting: ... given for loaders 4 and 5".
  - `run_sheet(XRR + "/examples/mounting_example.yml", positions=tpos, log=LOG, dry_run=True)`
    reads a YAML mounting with relative paths: loaders 1-4 from the template, loader 5 from
    `samples_example.csv` (with `alignAM / measureAM` and `none / none`).

## 3. Dark current (shutter 2)

- [ ] **3.1 Measure without storing.** `measure_dark_current(update=False)`.
  - It closes shutter 2, makes the sample `dark_current` with a dataset named after the date,
    and counts `sct(10, mon4)`.
  - It prints "reopening the beam (go)", and the beam is back.
  - Expect "mon4 dark current about 2000 counts/s" (2015-2020 in February 2026).
  - If `go()` fails three times, it raises "could not reopen the beam ...": run `go()` by
    hand and write it down.
- [ ] **3.2 Store it** if the value is plausible: `measure_dark_current()`. This is a real
  calibration: it prints "dark_current updated: 2000 -> ...". The current sample is then
  `dark_current`; section 4 changes it.
- [ ] **3.3 (optional) Ctrl-C.** Start `measure_dark_current(count_time=30, update=False)` and
  press Ctrl-C during the count. `go()` must still run and reopen the beam.

## 4. Go to the first sample with the runner

- [ ] **4.1 Start position only.** Run:
  ```python
  xrr_set(XRR_DEFAULT_ALIGN="none", XRR_DEFAULT_MEASURE="none")
  run_sheet(MOUNT, positions=tpos, log=LOG, only=["L01_sampleA"])
  ```
  - It prints "going to loader 1: vypi ...".
  - It moves vypi, vzpi and vxpi to the plan values of `L01_sampleA` and bg1 to 0, then
    calls `newsample("L01_sampleA")`. There is no alignment and no measurement.
  - It ends with "run finished: 1 ok, 0 failed, ... skipped".
  - `wm(vypi, vzpi, vxpi, bg1)` shows the plan values.
- [ ] **4.2 Restore the defaults for the next sections.**
  `xrr_set(XRR_DEFAULT_ALIGN="default_align", XRR_DEFAULT_MEASURE="test_measure")`

## 5. Alignment, function by function (on L01_sampleA)

`newdataset("test_alignment")` first. Each fit prints a cyan line such as
`peak bg1: 0.1234 +/- 0.0004 (gauss, FWHM 0.0400)`, and draws its curve ("bg1 fit" or
"vzpi fit") in the Flint curve plot. Write down the following when they appear:
- an orange "(fit not plotted: ...)" line;
- a `half-max` method instead of `gauss`, in orange, with the reason;
- `XrrSampleFailed: peak fit: ...`: the reason tells which check failed, and the motor was not
  moved.

- [ ] **5.1 Coarse bg1, continuous scan.**
  `p = align_bg1_coarse(bg1_position=.1, extent=1, npts=200)`
  - The fdscan of ±1° uses `det` with no attenuator (`manual_attenuators=0`, the new
    default), then the attenuators go back to automatic.
  - If the detector switches itself off (0 counts from some point on, or everywhere): a red
    line "detector switched off (bg1 scan: ...)", `restartNaI` runs, an orange line "bg1 scan
    again with 2 attenuators", and the second scan is fitted. Write down the red line. If it
    happens every time, 0 is too few attenuators for this sample.
  - Check the peak line and the fit curve in Flint.
  - Afterwards, `bg1.position` is 0.1.
  - Optional comparison: `cen(det)` should be within about 0.03° of `p`. `cen` may raise an
    error after a continuous scan, which no longer matters.
- [ ] **5.2 Coarse bg1, step scan.**
  `align_bg1_coarse(bg1_position=.1, extent=1, npts=200, fast=False)` (about 2.5 min, with
  `detc`). Since bg1 was set in 5.1, the peak should now be within about 0.01° of 0.1.
  - **Counters.** The step scans now name their counter (`dscan(..., detc)`) instead of
    counting the whole measurement group. The scan columns should be bg1, `det`, `attfact`,
    `detcor` and the timers, without `mon3`, `mon4` or `attn`.
  - **The automatic attenuators still work** with these counters: `attfact` changes near
    the peak, and `detcor` has no step where it changes. If not, stop and report: the step
    scans would then need `attn` too.
- [ ] **5.3 Height.**
  `align_vzpi_fine(bg1_position=.3, extent=.3, npts=100, ct=.1)`: the vzpi peak line and its
  fit curve appear, and vzpi moves to the peak. Then the same with `fast=False`: the new peak
  should be within about 2 µm of the first.
- [ ] **5.4 Fine bg1.** `align_bg1_fine(bg1_position=.3)`: the peak is close to 0.3 (within
  the accuracy of the coarse scan, a few hundredths of a degree at most), and `bg1.position`
  is 0.3 afterwards.
- [ ] **5.5 vxpi, first pass.** `align_vxpi()` runs two vzpi scans, at bg1 −0.3 and +0.3,
  then prints:
  ```
  vxpi alignment: vzpi A at bg1 -0.300, B at bg1 +0.300 (delta vzpi D mm); moves (errors: fits only):
    vxpi +c mm +/- e  estimated correction, to X
    vzpi m mm  to H +/- e, the height at bg1 = 0
    bg1  -0.300 deg  to 0
  ```
  - Check the numbers: H = (A + B)/2, m = H − B, and X = the vxpi before + c.
  - Afterwards, `wm(vxpi, vzpi, bg1)` shows vxpi X, vzpi H and bg1 0.
  - Write down c.
- [ ] **5.6 vxpi, second pass: the key check of the new vzpi move.** Run `align_vxpi()` again.
  - |c| is below 0.25 mm (`XRR_VXPI_TOLERANCE_MM`; this was true for 20 of 21 samples in
    2025).
  - A and B are both within a few µm of the H of 5.5, so the vzpi move is a few µm. Once vxpi
    is right, the height no longer depends on bg1.
  - **Stop and report, without running section 7**, if either of these happens:
    - the second c has the same sign as the first and a similar or larger size: the sign of
      the vxpi correction is wrong;
    - A and B agree with each other but differ from the H of 5.5 by much more than the fit
      errors: H is not the height at bg1 = 0.
- [ ] **5.7 (optional) Angles on the same side.** `align_vxpi(bg1_low=.2, bg1_high=.6)`: c is
  small (noisier than at ±0.3), and H is within a few µm of 5.6. Skip it if the vzpi peak at
  bg1 0.6 is too weak with the default attenuation (`manual_attenuators_high=4`).
- [ ] **5.8 Convergence loop.** `align_vxpi_converge()` prints
  "vxpi converged after 1 tries (last offset ...)" and returns `(1, offset)`.
- [ ] **5.9 The whole sequence.** `align(direct_beam=False)`, about 4 min.
  - It opens the beamline (`open_bl`), then runs in this order: coarse bg1, height, fine
    bg1, one vxpi pass, fine bg1.
  - It returns `{'vxpi_tries': 1, 'vxpi_last_offset': ...}`.
- [ ] **5.10 Save and come back.**
  - `save_xrr_position(tpos, "L01_sampleA")`: an orange line says the name becomes
    `L01_sampleA_dial`, bg1 moves to 0, and the position is saved.
  - Move away with `umvr(vzpi, -.5, vxpi, .5)`.
  - `goto_xrr_position(tpos, "L01_sampleA")` prints "now at L01_sampleA_dial" and
    "bg1 has been reset from ... to 0".
  - `wm(vxpi, vypi, vzpi)` shows the values from before the `umvr`.
- [ ] **5.11 Missing position.** `goto_xrr_position(tpos, "no_such_sample")` raises
  `XrrSampleFailed: position no_such_sample_dial not found in memposition ...`.
- [ ] **5.12 (optional) vypi.** `align_vypi()` scans vypi from −13 to −7 and from 7 to 13 mm
  in the direct beam.
  - Expect "center is at vypi ..., width is about 20", and vypi moves to the centre.
  - Otherwise, an edge not found or a refused width leaves vypi unchanged.
  - Write down the centre and the width. Section 7 moves vypi back to the loader value.

## 6. Short measurements (on L01_sampleA, aligned)

`goto_xrr_position(tpos, "L01_sampleA")` if the sample was moved, then
`newdataset("test_measurement")`.

- [ ] **6.1 Direct beam amplitude.** `measure_direct_beam_amp(update=False)` runs the direct
  beam scan through the sample (godb, bg1 0, psi ±0.02 in 50 intervals).
  - Its columns are psi, `detcor`, `det`, `attfact`, `mon4`, `attn` and the timers
    (`XRR_MEASURE_COUNTERS`).
  - It prints a "direct beam" fit line with method `flat top`, then
    "direct beam: top T, at psi = 0 Z, max M".
  - There is no orange "differs from the top by more than 10%" line.
  - For comparison: T was 58-80 k in 2025, and the default is 64351. Write down T.
- [ ] **6.2 Short measurement.** `measure_short()`, 4 to 5 min.
  - It runs the direct beam scan, then prints a cyan line
    `xrr_processor (from the session): energy ..., tthmin ..., det_path ..., mon_path ...`.
    Write down these four values.
  - It then runs a specular a2scan of 51 points (psi −0.2 to 4.2, bg1 = psi/2) and a
    background scan of 51 points (bg1 + 0.05), with the columns of 6.1.
  - The online processing runs and gives its result, as after a usual `measure`. It reads
    `det_path` and `mon_path` from these scans: if it fails because one of them is missing
    (for example `mon3`), add that counter with
    `xrr_set(XRR_MEASURE_COUNTERS=("detc", "det", "mon4", "attn", "mon3"))` and run 6.2 again.
- [ ] **6.3 Amplitude fitted on the sample.** `measure_short(direct_beam_amp="fit")`.
  - The direct beam scan is fitted (printed), and no second direct beam scan is made.
  - The processing uses that amplitude, so the reflectivity plateau before the critical angle
    should be close to 1. Compare with 6.2.
- [ ] **6.4 Amplitude from the scan.** `measure_short(direct_beam_amp="scan")`: the processor
  takes the point at psi = 0. Compare with 6.2 and 6.3.

## 7. The runner on one loader (test recipes)

Check that `xrr_set()` shows `XRR_DEFAULT_ALIGN = 'default_align'` and
`XRR_DEFAULT_MEASURE = 'test_measure'` (step 4.2).

- [ ] **7.1 Three samples of loader 1.**
  `run_sheet(MOUNT, positions=tpos, log=LOG, only=["L01_sampleA", "L01_sampleB", "L01_sampleC"])`,
  about 25 min.
  - For each sample, the run prints `=== L01_sampleB: loader 1, slot 2 ===`, then:
    1. the move to the start position and `newsample`;
    2. the dataset `alignment` with `default_align`. The coarse bg1 scan is ±1 in 200
       intervals for sampleA, ±0.5 in 100 for the next ones. Each vxpi pass prints its block,
       then "vxpi converged after n tries".
    3. the position saved in `tpos`;
    4. the dataset `measurement` with `test_measure`.
  - The run ends with "run finished: 3 ok, 0 failed, 15 skipped" (more skipped if other
    loaders are in `MOUNT`).
  - In `LOG` (CSV), for the sampleB and sampleC rows:
    - `vzpi_step` is close to `vzpi_step_expected` (−1.3). In 2025 it was −1.552 ± 0.003
      for 1.55 mm. An orange "vzpi step ... expected about ..." line appears only if they
      differ by more than 20% of the thickness.
    - `bg1_change` is usually below 0.07° (2025; once 0.35°). `vxpi_change` was up to about
      0.6 mm in 2025.
    - `recipe_results` holds `vxpi_tries`, `vxpi_last_offset` (below 0.25) and
      `test_npts` 50.
  - sampleB and sampleC start with bg1 at the saved bg1 dial of the sample below, set as user
    0. Their coarse bg1 peak is then close to 0.1, not at the edge of the ±0.5 scan.
  - `tpos.spos()` lists `L01_sampleA_dial`, `L01_sampleB_dial` and `L01_sampleC_dial`.
  - The plan ends with "aligned positions: dials in tpos (<name>_dial), user vypi, vzpi, vxpi
    in tpos_aligned (samplescope)", and the run with "aligned positions in samplescope: Select
    Database > tpos_aligned".
- [ ] **7.2 Recipes from the sheet, a failure, the recipe interface.**
  `run_sheet({4: XRR + "/tests/beamline/stack4_recipes.csv"}, positions=tpos, log=LOG)`,
  about 20 min.
  - **L04_sampleA:** aligned, measured with `test_measure`, status ok.
  - **L04_sampleB:**
    - The run prints the traceback, then in red "L04_sampleB FAILED (XrrSampleFailed: test
      failure of L04_sampleB (test_fail recipe)): going on with the next sample".
    - The failure goes to the elog.
    - The attenuators are back in automatic mode.
  - **L04_sampleC:** it starts from sampleA, at a vzpi 3.1 mm lower (two thicknesses; vzpi
    decreases up the stack). It is aligned and measured with `test_measure_fit`: the direct
    beam fit is printed and no second direct beam scan is made.
  - **L04_sampleD:** no alignment. It prints
    "test_show L04_sampleD: loader 4, slot 4, 1.55 mm, length 4.0 mm, first_in_loader False,
    previous L04_sampleC, extra {'comment': '...'}". The position is saved as found, and there
    is no measurement.
  - The run ends with "run finished: 3 ok, 1 failed, 0 skipped", "failed: ['L04_sampleB']"
    and a "rerun them with: run_sheet(...)" line.
  - In `LOG`: the sampleB row has status failed and the error; the sampleC row has
    `vzpi_step` close to `vzpi_step_expected` (−3.1).
- [ ] **7.3 Rerun.** Run the printed rerun command, **adding `positions=tpos, log=LOG`** (the
  printed line has neither).
  - sampleB fails again, and the other samples are skipped.
  - The new datasets get a suffix (`alignment_0002`): BLISS does not overwrite.
- [ ] **7.4 Ctrl-C.** Start `run_sheet(MOUNT, positions=tpos, log=LOG, only=["L01_sampleD"])`
  and press Ctrl-C during the coarse bg1 scan.
  - The scan and the run stop: there is no "run finished" line, and `LOG` gets no row for
    sampleD.
  - The attenuators are back in automatic mode.
- [ ] **7.5 Unwritable log.**
  `run_sheet(MOUNT, positions=tpos, log="/no_such_dir/run.csv", only=["L01_sampleD"])` raises
  `OSError: cannot write the run log /no_such_dir/run.csv (...): give log=<writable file>`
  **before any motor moves**.
- [ ] **7.6 (optional, unattended) A whole stack.** For example
  `run_sheet({4: T + ":stack4"}, positions=tpos, log=LOG)` (4 samples, about 35 min), or
  stack1 (18 samples, about 2.5 h) at the end of a day. Every sample should be ok.
- [ ] **7.7 Aligned samples in samplescope** (after 7.1), samplescope open with the camera.
  - "Select Database" lists `tpos_aligned`. Select it: `L01_sampleA`, `L01_sampleB` and
    `L01_sampleC` appear, with no question about "other motors".
  - The stage is still at `L01_sampleC` after 7.1: its marker is at the current position. The
    markers are about 1.3 mm apart in vzpi (one thickness) and at the same vypi.
  - Double-click `L01_sampleB`: vypi and vzpi go to the vypi and vzpi of its row in `LOG`
    (vxpi does not move with `--z None`). Then `goto_xrr_position(tpos, "L01_sampleB")`
    should barely move vypi and vzpi.
  - `update_aligned_positions(tpos)` prints "... aligned position(s) written to tpos_aligned"
    (all the L01 and L04 samples aligned so far). Reload the database in samplescope: the
    markers do not move, and the dates are those of the alignments.

## 8. Loader geometry

- [ ] **8.1 Column height.**
  `check_column_height(MOUNT, loaders=[1], log="/tmp/xrr_test_column.csv")` runs one vzpi
  scan in the direct beam at each end of the column.
  - The bottom end is near the vzpi limit (75.2), so expect an orange
    "column end near the vzpi limits ..., scanning vzpi ... to ..." line.
  - It then prints "loader 1: measured M mm, expected 23.400 mm, difference ...", in green
    if within 0.1 mm.
  - It also prints "slot 1 interface at vzpi ... (estimate 74.0500, offset ...)". The offset
    corrects the column bottom of that loader (74.7 in the loader file; measured bottoms were
    74.88-74.98 in 2025 and February 2026).
- [ ] **8.2 Loader survey.**
  `r = survey_loaders(kms=list(MOUNT), log="/tmp/xrr_test_survey.csv")` runs one continuous
  vypi scan over the whole range, about 2000 points and 4 min, 0.5 mm above the column bottom.
  - The table gives one blocked zone per mounted km, with a "suggested" centre and its offset
    from the expected value.
  - Then write the result to a test file, not the repository's:
    `set_loader_vypi(r["suggested"], path="/tmp/xrr_test_loaders.yaml")`.
  - `run_sheet(MOUNT, "/tmp/xrr_test_loaders.yaml", positions=tpos, log=LOG, dry_run=True)`
    shows the new vypi, with source "loader file".
  - Report any suggested vypi more than about 1 mm from the expected value: the conversion of
    the km table to user positions would then be off.

## 9. Optional

- [ ] **9.1** `tunemir()`: an ma2 scan with mon4, "correcting ma2 by ...", then ma2 moves to
  the centre.
- [ ] **9.2** `monochromator_check()`: press Ctrl-C during the x2p scan; the feedback must be on
  again afterwards.
- [ ] **9.3** `beam_size_from_vzpi_scan()` on an aligned test sample: 10 vzpi scans at bg1
  0.1-1.0, with datasets `run3_bg1_0.1`, ... in the current sample.
  - It returns `{bg1: size}`, with sizes close to 0.042 mm (`XRR_BEAM_SIZE_MM`).
  - A failed fit prints one red line. The fit uses the session's `fitslit_nobg`.

## 10. Clean-up

- Back to the real defaults: either reload the macros with the `user_script_load` of
  section 0, which resets the constants and the calibration, or run
  `xrr_set(XRR_DEFAULT_ALIGN="default_align", XRR_DEFAULT_MEASURE="default_measure")`.
  After a reload, load the real recipe files again with `load_recipes`.
- To delete the test positions: `tpos.dpos("L*", ask=False)` and
  `mempositions("tpos_aligned", "tpos_aligned").dpos("L*", ask=False)`. Otherwise keep them
  for reference.
- Call `newsample(...)` with a real sample before real measurements.

## What to send back

- Each step: OK, or what was printed.
- In particular:
  - the "Replace [...]" list (1.1);
  - what `check_fast_scan_counters()` returned (1.8);
  - every "detector switched off" line, with the step and the sample;
  - the sheet-reading error, if any (2.1);
  - the dark current (3.1);
  - the peak lines of 5.1-5.4, with `cen` if it was compared;
  - the scan columns of 5.2 and 6.2, and whether the attenuators changed in 5.2;
  - the vxpi blocks of 5.5-5.7;
  - the amplitude T (6.1) and the four `xrr_processor` values (6.2);
  - what samplescope showed in 7.7, with a screenshot;
  - every orange or red line.
- The files `/tmp/xrr_test_run.csv`, `/tmp/xrr_test_column.csv`, `/tmp/xrr_test_survey.csv`
  and `/tmp/xrr_test_loaders.yaml`, and the duration of 7.1.
