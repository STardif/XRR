"""
Sample-sheet runner: align and measure every sample listed in a spreadsheet.

    run_sheet("/path/samples.xlsx", "/path/loaders.yml")              # check, then run
    run_sheet("/path/samples.xlsx", "/path/loaders.yml", dry_run=True)  # check and print the plan only
    run_sheet(..., only=["P0823", "P0824"])                            # rerun some samples

Sample sheet (.xlsx, or .csv), one row per sample, first sheet, columns:
    loader        loader number, as in the loader file (L01 -> 1)
    slot          position in the stack, 1, 2, 3, ... with no gap within a loader
    name          sample name (used for newsample and the saved position)
    thickness_mm  thickness of the assembly (e.g. 1.55 for 2 x 775 um)
    length_mm     optional, sample length along the beam, default 4
    align         optional, alignment recipe name, default "default_align"; "none" = no alignment
    measure       optional, measurement recipe name, default "default_measure"; "none" = no measurement
Any other column is passed to the recipes in sample.extra (e.g. a count time).

Loader file: mempositions YAML (same format as mpos.py writetoyaml and samplescope),
one position per loader, motors [vypi, vzpi, vxpi] (user = dial, offsets are 0):
    _profile:
      loader: [vypi, vzpi, vxpi]
    _mposbase:
      L01:
        profile: loader
        motlist: [vypi, vzpi, vxpi]
        motpos: [-150.0, 74.06, 8.496]   # vypi of the loader, vzpi of the slot 1 interface, vxpi
        date: 10/12/2026 10:50:00
    vzpi_direction: -1                   # optional: sign of the vzpi step from slot n to n+1

Recipes are plain functions taking one argument, the sample (see XrrSample). They are
looked up by name in the BLISS session, so they can be written in any user macro file
loaded in the session. They may return a dict, which is written to the run log.
A recipe signals a failed sample by raising an exception (e.g. XrrSampleFailed):
the sample is marked failed in the log and the run goes on with the next one.
Ctrl-C stops the run.
"""

import csv as _csv
import datetime as _datetime
import os as _os
import re as _re
import time as _time
import traceback as _traceback


XRR_DEFAULT_LENGTH_MM = 4.0
XRR_DEFAULT_ALIGN = "default_align"
XRR_DEFAULT_MEASURE = "default_measure"
XRR_NO_RECIPE = "none"
XRR_SHEET_COLUMNS = ("loader", "slot", "name", "thickness_mm", "length_mm", "align", "measure")
XRR_REQUIRED_COLUMNS = ("loader", "slot", "name", "thickness_mm")
XRR_THICKNESS_RANGE_MM = (0.2, 5.0)    # outside this range the sheet is refused
XRR_POSITION_PROFILE = "xyz_bg1_the"   # mempositions profile used by save_xrr_position


class XrrSample:
    """
    One row of the sample sheet, as given to the recipes.

    name, loader, slot, thickness_mm, length_mm, align, measure: from the sheet
    extra:            other columns of the sheet, as a dict
    first_in_loader:  True if no sample of this loader was aligned before in this run
    previous:         last sample of the same loader aligned in this run (dict: name, slot,
                      thickness_mm, estimated_vzpi and dials vxpi, vypi, vzpi, bg1), or None
    results:          dict filled during the run (written to the log)
    """

    def __init__(self, row_number, loader, slot, name, thickness_mm, length_mm, align, measure, extra):
        self.row_number = row_number
        self.loader = loader
        self.slot = slot
        self.name = name
        self.thickness_mm = thickness_mm
        self.length_mm = length_mm
        self.align = align
        self.measure = measure
        self.extra = extra
        self.first_in_loader = True
        self.previous = None
        self.results = {}

    def __repr__(self):
        return (f"XrrSample({self.name}, loader {self.loader}, slot {self.slot}, "
                f"{self.thickness_mm} mm, length {self.length_mm} mm, {self.align}, {self.measure})")


# ---------------------------------------------------------------------------
# Reading and checking the inputs
# ---------------------------------------------------------------------------

def _is_empty(value):
    if value is None:
        return True
    if isinstance(value, float) and value != value:  # NaN from pandas
        return True
    return isinstance(value, str) and value.strip() == ""


def _as_int(value):
    number = float(value)
    if number != int(number):
        raise ValueError(f"{value} is not an integer")
    return int(number)


def _loader_number(key):
    """L01, L1, loader1, 1 -> 1"""
    match = _re.search(r"(\d+)\s*$", str(key))
    if match is None:
        raise ValueError(f"loader name {key!r} does not end with a number")
    return int(match.group(1))


def read_loader_file(path):
    """
    Read the loader positions (mempositions YAML format).
    Returns ({loader number: {"vypi": .., "vzpi": .., "vxpi": ..}}, vzpi_direction).
    Values are matched to motors by the names in motlist, not by order.
    """
    import yaml
    with open(path) as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict) or not isinstance(data.get("_mposbase"), dict):
        raise ValueError(f"{path}: no _mposbase section (mempositions YAML format expected)")
    loaders = {}
    for key, entry in data["_mposbase"].items():
        number = _loader_number(key)
        if number in loaders:
            raise ValueError(f"{path}: loader {number} defined twice")
        motors = dict(zip(entry["motlist"], entry["motpos"]))
        missing = [m for m in ("vypi", "vzpi", "vxpi") if m not in motors]
        if missing:
            raise ValueError(f"{path}: loader {key} has no position for {missing} "
                             f"(motlist is {entry['motlist']})")
        loaders[number] = {m: float(motors[m]) for m in ("vypi", "vzpi", "vxpi")}
    direction = data.get("vzpi_direction", -1)
    if direction not in (-1, 1):
        raise ValueError(f"{path}: vzpi_direction must be -1 or 1, not {direction!r}")
    return loaders, direction


def read_sample_sheet(path):
    """Read the sample sheet (.xlsx/.xls with pandas, or .csv). Returns a list of XrrSample."""
    import pandas as pd
    if path.lower().endswith(".csv"):
        table = pd.read_csv(path, dtype=object)
    else:
        table = pd.read_excel(path, sheet_name=0, dtype=object)
    table.columns = [str(c).strip() for c in table.columns]
    missing = [c for c in XRR_REQUIRED_COLUMNS if c not in table.columns]
    if missing:
        raise ValueError(f"{path}: missing column(s) {missing}; columns found: {list(table.columns)}")

    samples = []
    errors = []
    for index, row in table.iterrows():
        row_number = index + 2  # spreadsheet row, after the header
        if all(_is_empty(row[c]) for c in XRR_REQUIRED_COLUMNS):
            continue  # blank line
        try:
            name = str(row["name"]).strip()
            length = row["length_mm"] if "length_mm" in table.columns else None
            align = row["align"] if "align" in table.columns else None
            measure = row["measure"] if "measure" in table.columns else None
            extra = {c: row[c] for c in table.columns
                     if c not in XRR_SHEET_COLUMNS and not _is_empty(row[c])}
            samples.append(XrrSample(
                row_number=row_number,
                loader=_as_int(row["loader"]),
                slot=_as_int(row["slot"]),
                name=name,
                thickness_mm=float(row["thickness_mm"]),
                length_mm=XRR_DEFAULT_LENGTH_MM if _is_empty(length) else float(length),
                align=XRR_DEFAULT_ALIGN if _is_empty(align) else str(align).strip(),
                measure=XRR_DEFAULT_MEASURE if _is_empty(measure) else str(measure).strip(),
                extra=extra,
            ))
        except Exception as e:
            errors.append(f"row {row_number}: {e}")
    if errors:
        raise ValueError(f"{path}:\n  " + "\n  ".join(errors))
    return samples


def _find_recipe(name):
    """Recipe function by name: in the BLISS session first, then in these macros."""
    if name == XRR_NO_RECIPE:
        return None
    try:
        from bliss import current_session
        env = current_session.env_dict
    except Exception:
        env = {}
    recipe = env.get(name, globals().get(name))
    if recipe is None:
        raise ValueError(f"recipe {name!r} is not defined in the session")
    if not callable(recipe):
        raise ValueError(f"recipe {name!r} is not a function")
    return recipe


def check_sheet(samples, loaders, positions=None):
    """
    Check the whole sheet before anything moves. Raises ValueError listing every problem.
    """
    errors = []
    names = {}
    for s in samples:
        where = f"row {s.row_number} ({s.name})"
        if not _re.fullmatch(r"[A-Za-z0-9_\-]+", s.name):
            errors.append(f"{where}: name may only contain letters, digits, _ and -")
        if s.name in names:
            errors.append(f"{where}: name already used in row {names[s.name]}")
        names.setdefault(s.name, s.row_number)
        if s.loader not in loaders:
            errors.append(f"{where}: loader {s.loader} is not in the loader file "
                          f"(known: {sorted(loaders)})")
        if s.slot < 1:
            errors.append(f"{where}: slot must be 1 or more")
        low, high = XRR_THICKNESS_RANGE_MM
        if not low <= s.thickness_mm <= high:
            errors.append(f"{where}: thickness {s.thickness_mm} mm outside {low}-{high} mm")
        if s.length_mm <= 0:
            errors.append(f"{where}: length {s.length_mm} mm must be positive")
        for recipe_name in (s.align, s.measure):
            try:
                _find_recipe(recipe_name)
            except ValueError as e:
                errors.append(f"{where}: {e}")

    # slots: 1, 2, 3, ... with no gap and no repeat within each loader, so the vzpi
    # of each sample can be estimated from the thicknesses of the samples below it
    for loader in sorted({s.loader for s in samples}):
        slots = sorted(s.slot for s in samples if s.loader == loader)
        if slots != list(range(1, len(slots) + 1)):
            errors.append(f"loader {loader}: slots must be 1 to {len(slots)} with no gap "
                          f"or repeat, found {slots} (keep a row with align and measure "
                          f"'none' for a sample not to measure)")

    if positions is not None:
        profiles = getattr(positions, "_profile", None)
        if isinstance(profiles, dict) and XRR_POSITION_PROFILE not in profiles:
            errors.append(f"position database has no profile {XRR_POSITION_PROFILE!r} "
                          f"(define it with pdef)")

    if errors:
        raise ValueError("sample sheet refused:\n  " + "\n  ".join(errors))


def _sort_samples(samples):
    return sorted(samples, key=lambda s: (s.loader, s.slot))


def _estimated_vzpi(sample, samples, loaders, direction):
    """vzpi of the sample interface from the loader table and the thicknesses below it."""
    below = sorted((s for s in samples if s.loader == sample.loader and s.slot <= sample.slot),
                   key=lambda s: s.slot)
    vzpi = loaders[sample.loader]["vzpi"]
    for lower, upper in zip(below[:-1], below[1:]):
        vzpi += direction * (lower.thickness_mm + upper.thickness_mm) / 2
    return vzpi


def _print_plan(samples, loaders, direction):
    print(GREEN(f"{len(samples)} sample(s) in {len({s.loader for s in samples})} loader(s):"))
    print(f"{'loader':>6} {'slot':>4}  {'name':<20} {'thick':>6} {'length':>6} "
          f"{'vypi':>9} {'vzpi est':>9}  align / measure")
    for s in samples:
        print(f"{s.loader:>6} {s.slot:>4}  {s.name:<20} {s.thickness_mm:>6.3f} {s.length_mm:>6.2f} "
              f"{loaders[s.loader]['vypi']:>9.3f} {_estimated_vzpi(s, samples, loaders, direction):>9.3f}"
              f"  {s.align} / {s.measure}")


# ---------------------------------------------------------------------------
# Default recipes
# ---------------------------------------------------------------------------

def default_align(sample):
    """
    Default alignment, as align() without the direct beam scan (now in default_measure),
    with the vxpi alignment repeated until it converges. After the first sample of a
    loader, bg1 starts from the previous sample (small offsets within a stack), so the
    coarse bg1 scan is narrower.
    """
    open_bl()
    if sample.first_in_loader:
        align_bg1_coarse2(extent=1, npts=200, fast=True)
    else:
        align_bg1_coarse2(extent=.5, npts=100, fast=True)
    align_vzpi_fine2(bg1_position=.3, extent=.3, npts=100, ct=.1)
    align_bg1_fine2()
    tries, vxpi_offset = align_vxpi_converge()
    align_bg1_fine2()
    return {"vxpi_tries": tries, "vxpi_last_offset": vxpi_offset}


def default_measure(sample):
    """
    Default measurement: direct beam scan through the sample (at the interface), then
    measure() with the sample length from the sheet.
    """
    transmission_direct_beam()
    xrr_processor.sample_length = sample.length_mm
    measure()


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------

def _dials():
    return {"vxpi": vxpi.dial, "vypi": vypi.dial, "vzpi": vzpi.dial, "bg1": bg1.dial}


def _dataset_folder():
    try:
        from bliss import current_session
        return current_session.scan_saving.root_path
    except Exception:
        return ""


_XRR_LOG_FIELDS = ("name", "loader", "slot", "status", "error", "start", "align_s", "measure_s",
                   "vxpi", "vypi", "vzpi", "bg1", "vzpi_step", "vzpi_step_expected",
                   "vxpi_change", "bg1_change", "position_name", "dataset", "recipe_results")


def _write_log_row(log_path, row):
    new_file = not _os.path.exists(log_path)
    with open(log_path, "a", newline="") as f:
        writer = _csv.DictWriter(f, fieldnames=_XRR_LOG_FIELDS, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in _XRR_LOG_FIELDS})


def _go_to_start(sample, samples, loaders, direction, current_vypi):
    """Move to the best estimate of the sample interface. Returns the vypi target."""
    target_vypi = loaders[sample.loader]["vypi"]
    estimated_vzpi = _estimated_vzpi(sample, samples, loaders, direction)
    if sample.previous is not None:
        # last sample of this loader aligned in this run (not always the slot just
        # below, if one failed): start from it, stepping by the thicknesses in between
        target_vzpi = sample.previous["vzpi"] + estimated_vzpi - sample.previous["estimated_vzpi"]
        target_vxpi = sample.previous["vxpi"]
    else:
        target_vzpi = estimated_vzpi
        target_vxpi = loaders[sample.loader]["vxpi"]
    if current_vypi is None or abs(current_vypi - target_vypi) > 1e-3:
        print(GREEN(f"going to loader {sample.loader}: vypi {target_vypi:.3f}"))
    # user = dial for vxpi, vypi, vzpi (offsets are 0); bg1 user 0 = horizontal of the
    # previous sample, the best starting point within a stack
    umv(vypi, target_vypi, vzpi, target_vzpi, vxpi, target_vxpi, bg1, 0)
    return target_vypi


def run_sheet(sheet, loader_file, positions=None, dry_run=False, only=None, log=None):
    """
    Align and measure every sample of the sheet, in loader then slot order.

    sheet:        sample sheet (.xlsx or .csv), see the module docstring
    loader_file:  loader positions (mempositions YAML)
    positions:    mempositions object where the aligned positions are saved as <name>_dial
                  (default: the session's `pos`)
    dry_run:      check the sheet and print the plan, move nothing
    only:         list of sample names to run (the others are skipped), e.g. to rerun failures
    log:          run log (CSV), default: next to the sheet, <sheet>_run_<date>.csv
    """
    if positions is None:
        positions = globals().get("pos")
        if positions is None:
            from bliss import current_session
            positions = current_session.env_dict.get("pos")
        if positions is None:
            raise ValueError("no position database: pass positions=<mempositions object>")

    loaders, direction = read_loader_file(loader_file)
    samples = _sort_samples(read_sample_sheet(sheet))
    check_sheet(samples, loaders, positions)
    if only is not None:
        unknown = [n for n in only if n not in {s.name for s in samples}]
        if unknown:
            raise ValueError(f"only: unknown sample name(s) {unknown}")
    _print_plan(samples, loaders, direction)
    if dry_run:
        print(GREEN("dry run: sheet accepted, nothing moved"))
        return

    if log is None:
        stamp = _datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        log = f"{_os.path.splitext(sheet)[0]}_run_{stamp}.csv"
    print(GREEN(f"run log: {log}"))

    previous_by_loader = {}  # loader -> last aligned sample of this loader (see XrrSample)
    current_vypi = None
    summary = {"ok": [], "failed": [], "skipped": []}

    for sample in samples:
        if only is not None and sample.name not in only:
            summary["skipped"].append(sample.name)
            continue

        sample.previous = previous_by_loader.get(sample.loader)
        sample.first_in_loader = sample.previous is None
        row = {"name": sample.name, "loader": sample.loader, "slot": sample.slot,
               "start": _datetime.datetime.now().isoformat(timespec="seconds")}
        print(GREEN(f"\n=== {sample.name}: loader {sample.loader}, slot {sample.slot} ==="))

        try:
            current_vypi = _go_to_start(sample, samples, loaders, direction, current_vypi)
            newsample(sample.name)

            align_recipe = _find_recipe(sample.align)
            if align_recipe is not None:
                newdataset("alignment")
                t0 = _time.time()
                result = align_recipe(sample)
                row["align_s"] = round(_time.time() - t0)
                if isinstance(result, dict):
                    sample.results.update(result)

                save_xrr_position(positions, sample.name)  # moves bg1 to 0, saves dials
                row["position_name"] = _dial_position_name(sample.name)
                dials = _dials()
                row.update({k: round(v, 5) for k, v in dials.items()})
                if sample.previous is not None:
                    # sanity checks within a stack: logged, and printed if suspicious
                    row["vzpi_step"] = round(dials["vzpi"] - sample.previous["vzpi"], 4)
                    row["vzpi_step_expected"] = round(
                        _estimated_vzpi(sample, samples, loaders, direction)
                        - sample.previous["estimated_vzpi"], 4)
                    row["vxpi_change"] = round(dials["vxpi"] - sample.previous["vxpi"], 4)
                    row["bg1_change"] = round(dials["bg1"] - sample.previous["bg1"], 4)
                    if abs(row["vzpi_step"] - row["vzpi_step_expected"]) > 0.2 * sample.thickness_mm:
                        print(ORANGE(f"vzpi step {row['vzpi_step']} mm, expected about "
                                     f"{row['vzpi_step_expected']} mm"))
                previous_by_loader[sample.loader] = dict(
                    dials, name=sample.name, slot=sample.slot, thickness_mm=sample.thickness_mm,
                    estimated_vzpi=_estimated_vzpi(sample, samples, loaders, direction))

            measure_recipe = _find_recipe(sample.measure)
            if measure_recipe is not None:
                newdataset("measurement")
                row["dataset"] = _dataset_folder()
                t0 = _time.time()
                result = measure_recipe(sample)
                row["measure_s"] = round(_time.time() - t0)
                if isinstance(result, dict):
                    sample.results.update(result)

            row["status"] = "ok"
            summary["ok"].append(sample.name)

        except Exception as e:
            _traceback.print_exc()
            row["status"] = "failed"
            row["error"] = f"{type(e).__name__}: {e}"
            summary["failed"].append(sample.name)
            print(RED(f"{sample.name} FAILED ({row['error']}): going on with the next sample"))
            try:
                elog_print(f"XRR run: {sample.name} failed: {row['error']}")
            except Exception:
                pass
            try:
                filters.auto()
            except Exception:
                pass

        row["recipe_results"] = repr(sample.results) if sample.results else ""
        _write_log_row(log, row)

    print(GREEN(f"\nrun finished: {len(summary['ok'])} ok, {len(summary['failed'])} failed, "
                f"{len(summary['skipped'])} skipped (log: {log})"))
    if summary["failed"]:
        print(RED(f"failed: {summary['failed']}"))
        print(f"rerun them with: run_sheet({sheet!r}, {loader_file!r}, only={summary['failed']!r})")
    return summary
