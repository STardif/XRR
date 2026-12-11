"""Shared helpers: plot handle, attenuators, stored sample positions."""


from bliss.common.utils import modify_annotations, DARKCYAN, RED, ORANGE, CYAN, BLUE, PURPLE, YELLOW, GREEN


# Named xrr_plot, not p: the gmt session setup already uses the global `p`
# for the attenuator chain preset (see usepm() in gmt_setup.py), and loading
# these macros with export_global=True would overwrite it.
f = flint()
xrr_plot = f.get_live_plot("curve")


# Slit and attenuator settings shared by the alignment, the direct beam scans and the checks
XRR_VG4_FINE_MM = 0.05      # vg4 for the height, fine bg1, vxpi, vypi and direct beam scans
XRR_VG4_COARSE_MM = 0.6     # vg4 for the coarse bg1 scan
XRR_FIL_DIRECT_BEAM = 15    # attenuators put in (manual) before psi goes to the direct beam (godb)


class XrrSampleFailed(Exception):
    """
    Raised when a sample cannot be aligned or measured. In run_sheet the sample is then
    marked failed in the log and the run goes on with the next one.
    """


# ---------------------------------------------------------------------------
# Name space. With BLISS 2.x, user_script_load runs xrr_macros.py as a module of its own: it
# starts from the session objects as they were at the end of the setup (bliss.setup_globals),
# and its public names are then copied into the session. Hence:
#   - an XRR_* constant assigned at the prompt changes only the session's copy: use xrr_set;
#   - an object created at the prompt after the setup is not seen here: _session_object;
#   - a recipe file loaded with user_script_load does not see these macros: load_recipes.
# ---------------------------------------------------------------------------

def _session_env():
    try:
        from bliss import current_session
        return current_session.env_dict
    except Exception:
        return {}


def _session_object(name):
    """
    An object of the session by name: these macros' name space first (objects of the setup),
    then the session (objects created at the prompt after the setup).
    """
    if name in globals():
        return globals()[name]
    try:
        return _session_env()[name]
    except KeyError:
        raise NameError(f"{name} is not defined in the session") from None


def xrr_set(**values):
    """
    Change XRR_* constants for the macros, e.g. xrr_set(XRR_VXPI_TOLERANCE_MM=.3).
    XRR_VXPI_TOLERANCE_MM = .3 typed at the prompt only changes the session's copy, not the
    value the macros use. The change lasts until the macros are reloaded.
    Without arguments: print the constants and their values.
    """
    namespace = globals()
    constants = sorted(k for k in namespace if k.startswith("XRR_") and not callable(namespace[k]))
    if not values:
        for k in constants:
            print(f"{k} = {namespace[k]!r}")
        return
    unknown = [k for k in values if k not in constants]
    if unknown:
        raise KeyError(f"unknown constant(s) {unknown}; xrr_set() lists them")
    env = _session_env()
    for k, v in values.items():
        print(f"{k}: {namespace[k]!r} -> {v!r}")
        namespace[k] = v
        if k in env:
            env[k] = v


def display_position(motor):
    print(YELLOW(f"{motor.name} position is {motor.position:.3f}"))


def _dial_position_name(position_name):
    """
    mempositions stores dial values only when the name contains "_dial";
    otherwise it stores user values. goto_xrr_position resets the bg1 user
    value to 0 after the move, which is only correct if the stored position
    is a dial position. Append "_dial" when it is missing.
    """
    if "_dial" in position_name:
        return position_name
    dial_name = f"{position_name}_dial"
    print(ORANGE(f"position name {position_name} has no '_dial': using {dial_name}"))
    return dial_name


def save_xrr_position(memposition_obj, position_name, ask=True):
    """
    Save [vxpi, vypi, vzpi, bg1=0, the] as dial values under <position_name>_dial.
    ask=False overwrites an existing position without asking (mpos would otherwise wait
    for an answer at the keyboard, which blocks an unattended run).
    """
    position_name = _dial_position_name(position_name)
    umv(bg1, 0)
    print(GREEN(f"saving [vxpi, vypi, vzpi, bg1=0, the] dial positions for {position_name}"))
    memposition_obj.mpos(position_name, "xyz_bg1_the", ask=ask)


def goto_xrr_position(memposition_obj, position_name):
    position_name = _dial_position_name(position_name)
    if position_name in memposition_obj.postodict().keys():
        # repeat gpos in case motors do not reach position on first attempt
        memposition_obj.gpos(position_name)
        sleep(.1)
        memposition_obj.gpos(position_name)
        sleep(.1)
        memposition_obj.gpos(position_name)
        sleep(.1)
        prev_bg1 = bg1.position
        bg1.position = 0
        print(GREEN(f"now at {position_name}"))
        print(YELLOW(f"bg1 has been reset from {prev_bg1} to 0"))
    else:
        # stop here: the callers would otherwise align and measure wherever the stage is
        raise XrrSampleFailed(f"position {position_name} not found in memposition {memposition_obj.name}")


def godb():
    """psi to the direct beam (0) behind XRR_FIL_DIRECT_BEAM attenuators, then automatic attenuators."""
    filters.manu()
    try_to_move_filters(XRR_FIL_DIRECT_BEAM)
    umv(psi,0)
    filters.auto()


def try_to_move_filters(manual_attenuators, max_tries=5):
    """
    Switch the attenuators to manual mode and move them to `manual_attenuators`.
    mv(fil, XX) fails randomly, so retry up to `max_tries` times, then raise
    rather than scan with the wrong attenuation.
    """
    filters.manu()
    sleep(.1)
    for tries in range(1, max_tries + 1):
        try:
            mv(fil, manual_attenuators)
            return
        except Exception as e:
            print(RED(f"EXCEPTION on try {tries}/{max_tries} : {e}"))
            sleep(.1)
    raise RuntimeError(f"could not move fil to {manual_attenuators} after {max_tries} tries")


# Fast scans: the fdscan of the gmt setup (fscan_gmt) has no counter argument; it counts the
# enabled counters of its own measurement group. With MG_gmt_fscan empty, the fast scans
# recorded no det and their fits failed: check_fast_scan_counters runs before each of them.
XRR_FAST_SCAN_MG = "MG_gmt_fscan"   # measurement group of fdscan
XRR_FAST_SCAN_COUNTERS = ("det",)   # counters it must have enabled


def _measurement_group(name):
    """A measurement group by name: in the session, else from the beamline configuration."""
    try:
        return _session_object(name)
    except NameError:
        pass
    try:
        from bliss.config.static import get_config
        return get_config().get(name)
    except Exception as e:
        raise RuntimeError(f"measurement group {name} not found ({type(e).__name__}: {e}); "
                           f"xrr_set(XRR_FAST_SCAN_MG=...) if the fast scans use another one") from None


def check_fast_scan_counters():
    """
    Before a fast scan: the measurement group of fdscan (XRR_FAST_SCAN_MG, MG_gmt_fscan) must
    have the counters of XRR_FAST_SCAN_COUNTERS (det) enabled, since fdscan takes no counter
    argument. RuntimeError naming what is missing and how to add it; returns the full names
    of the enabled counters.
    """
    group = _measurement_group(XRR_FAST_SCAN_MG)
    enabled, available = list(group.enabled), list(group.available)

    def listed(names, counter):  # full names "controller:counter"
        return any(name == counter or name.endswith(":" + counter) for name in names)

    missing = [c for c in XRR_FAST_SCAN_COUNTERS if not listed(enabled, c)]
    if missing:
        fixes = [f"{XRR_FAST_SCAN_MG}.enable({c!r})" if listed(available, c)
                 else f"{XRR_FAST_SCAN_MG}.add({c})" for c in missing]
        raise RuntimeError(f"{XRR_FAST_SCAN_MG} has no {', '.join(missing)} enabled "
                           f"(enabled: {enabled or 'none'}): the fast scans would not record it. "
                           f"Fix with {', '.join(fixes)}, or use fast=False")
    return enabled


# Detector protection. With few attenuators (align_bg1_coarse: 0) the detector can get too
# much flux and switch itself off: it then counts 0 until it is restarted with restartNaI.
# The peak scans of the alignment (_peak_scan) check their counts for it.
XRR_DETECTOR_RESTART = "restartNaI"     # session command that restarts the detector
XRR_DETECTOR_OFF_POINTS = 3             # 0 counts at the end of a scan, at least this many...
XRR_DETECTOR_OFF_MIN_COUNTS = 100       # ...right after a count of at least this (and half the maximum)
XRR_DETECTOR_OFF_EXTRA_ATTENUATORS = 2  # fast scan after a restart: this many more attenuators
                                        # (x 2.66 each: 2 -> x 7)
XRR_MAX_ATTENUATORS = 15                # highest fil position


def detector_switched_off(counts):
    """
    Why the counts of a scan show a detector that switched itself off, or None. Switched off:
    the counts are 0 at every point, or the scan ends with XRR_DETECTOR_OFF_POINTS or more 0
    counts right after (within 2 points) a count of at least XRR_DETECTOR_OFF_MIN_COUNTS and
    half the maximum: a peak cut off. A tail that goes down to 0, or a few 0 counts in a weak
    scan, is not.
    """
    y = [float(v) for v in counts]
    nonzero = [i for i, v in enumerate(y) if v != 0]  # NaN counts as non-zero
    if not nonzero:
        return f"0 counts at all {len(y)} points" if y else None
    first_zero = nonzero[-1] + 1
    zeros = len(y) - first_zero
    if zeros < XRR_DETECTOR_OFF_POINTS:
        return None
    top = max(v for v in y if v == v)
    before = max(v for v in y[max(0, first_zero - 2):first_zero] if v == v) if first_zero else 0
    if before >= max(0.5 * top, XRR_DETECTOR_OFF_MIN_COUNTS):
        return f"{before:.0f} counts, then 0 for the last {zeros} points"
    return None


def restart_detector(reason):
    """Restart the detector after it switched itself off: XRR_DETECTOR_RESTART (restartNaI)."""
    restart = _session_object(XRR_DETECTOR_RESTART)
    print(RED(f"detector switched off ({reason}): too much flux? restarting it with "
              f"{XRR_DETECTOR_RESTART}()"))
    restart()
    try:
        elog_print(f"XRR: detector switched off ({reason}), restarted with {XRR_DETECTOR_RESTART}()")
    except Exception:
        pass  # the logbook is not needed to go on
