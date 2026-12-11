"""Sample alignment: bg1 (theta), vzpi (height), vxpi (along beam), vypi (transverse), and the sequence align (recipes: recipes.py)."""

import numpy as _np


def _peak_scan(motor, extent, npts, ct, fast, manual_attenuators=None):
    """
    Scan motor over +/- extent (npts intervals, ct s per point) for a peak; returns the counter
    to fit. fast: fdscan with manual_attenuators, counter det; otherwise dscan with detc and
    automatic attenuators. The attenuators are automatic again afterwards.
    If the detector switched itself off during the scan (detector_switched_off: too much flux,
    0 counts), it is restarted (restart_detector, restartNaI) and the scan run once more, a
    fast scan with XRR_DETECTOR_OFF_EXTRA_ATTENUATORS more attenuators; XrrSampleFailed if it
    switches off again.
    """
    counter = det if fast else detc
    plotselect(counter)
    attenuators = manual_attenuators
    for attempt in (1, 2):
        try:
            if fast:
                try_to_move_filters(attenuators)
                fdscan(motor, -extent, extent, npts, ct)  # no counter argument: XRR_FAST_SCAN_MG
            else:
                dscan(motor, -extent, extent, npts, ct, counter)
        finally:
            filters.auto()
        off = detector_switched_off(_scan_values(_last_scan(), counter))
        if not off:
            return counter
        restart_detector(f"{motor.name} scan: {off}")
        if fast:
            attenuators = min(attenuators + XRR_DETECTOR_OFF_EXTRA_ATTENUATORS, XRR_MAX_ATTENUATORS)
            print(ORANGE(f"{motor.name} scan again with {attenuators} attenuators"))
        else:
            print(ORANGE(f"{motor.name} scan again"))
    raise XrrSampleFailed(f"{motor.name} scan: the detector switched off again ({off}) and was "
                          f"restarted; the sample is not aligned")


def align_bg1_coarse(bg1_position = .1, extent = .6, npts = 200, fast = True,  manual_attenuators = 0,
                     ct = .2):
    """
    coarse tune of bg1 with large slits (vg4 XRR_VG4_COARSE_MM): scan +/- extent, npts
    intervals, ct s per point; fast: manual_attenuators (0 by default: if the detector switches
    off, it is restarted and the scan repeated with more, see _peak_scan). The peak is fitted
    with fit_peak (Gaussian, checked; half-height midpoint if the fit is rejected);
    XrrSampleFailed if no usable peak, and bg1 is then not moved. bg1 goes to the peak, whose user position is set to bg1_position.
    Returns the peak position (before the user position is redefined).
    """
    print(f"Entering: align_bg1_coarse")
    if fast:
        check_fast_scan_counters()  # before anything moves
    xrr_plot.yscale = "linear"
    umv(vg4, XRR_VG4_COARSE_MM, bg1, bg1_position, psi, 2*bg1_position)
    counter = _peak_scan(bg1, extent, npts, ct, fast, manual_attenuators)
    position = fit_peak(bg1, counter, label="bg1 fit")["position"]
    umv(bg1, position)
    bg1.position = bg1_position
    print(f"Exiting: align_bg1_coarse")
    return position


def align_bg1_fine(bg1_position = .3, extent = .05, npts = 50, ct = .2):
    """
    fine tune of bg1 at bg1_position: step scan +/- extent, npts intervals (0.002 deg by
    default), ct s per point, with detc. The peak is fitted with fit_peak, as in
    align_bg1_coarse (XrrSampleFailed if no usable peak, bg1 not moved); bg1 goes to the
    peak, whose user position is set to bg1_position. Returns the peak position.
    """
    print(f"Entering: align_bg1_fine")
    xrr_plot.yscale = "linear"
    umv(vg4, XRR_VG4_FINE_MM, bg1, bg1_position, psi, 2*bg1_position)
    counter = _peak_scan(bg1, extent, npts, ct, fast=False)
    position = fit_peak(bg1, counter, label="bg1 fit")["position"]
    umv(bg1, position)
    bg1.position = bg1_position
    print(f"Exiting: align_bg1_fine")
    return position


def align_vzpi_fine(bg1_position = .3, extent = .050, npts = 50, ct = .2, fast = True, manual_attenuators = 2,
                     return_fit = False):
    """
    tune vzpi at bg1 = bg1_position, psi = 2 bg1_position: scan +/- extent, npts intervals
    (0.002 mm by default), ct s per point. The peak is fitted with fit_peak (Gaussian, checked; half-height midpoint if the fit is
    rejected); XrrSampleFailed if no usable peak, and vzpi is then not moved.
    return_fit: return the fit_peak dict instead of the position.
    """
    print(f"Entering: align_vzpi_fine")
    if fast:
        check_fast_scan_counters()  # before anything moves
    xrr_plot.yscale = "linear"
    umv(vg4, XRR_VG4_FINE_MM)
    umv(bg1, bg1_position, psi, 2*bg1_position)
    counter = _peak_scan(vzpi, extent, npts, ct, fast, manual_attenuators)
    fit = fit_peak(vzpi, counter, label="vzpi fit")
    position = fit["position"]
    umv(vzpi, position)
    print(f"Exiting: align_vzpi_fine")
    return fit if return_fit else position


def align_vxpi(bg1_low=-.3, bg1_high=.3, ct_low=.2, ct_high=.2, extent = .075, npts = 150, fast = True, 
                manual_attenuators_low = 4, manual_attenuators_high = 4):
    """
    Put the bg1 rotation axis at the centre of the sample along the beam (vxpi).
    The height found by vzpi depends on bg1 as
        vzpi(bg1) = h + c tan(bg1)
    with c the vxpi correction (distance between the rotation axis and the sample centre)
    and h the height at bg1 = 0. vzpi scans (align_vzpi_fine, fit_peak) at bg1 = bg1_low and
    bg1_high (may be on the same side of 0, but must differ) give c and h. Then, in one move:
        vxpi  by c         the rotation axis at the centre of the sample
        vzpi  to h         the height extrapolated to bg1 = 0, which no longer depends on
                           bg1 once vxpi is corrected ((low + high) / 2 for +/- angles)
        bg1   to 0
    The moves are printed, relative to the position after the bg1_high scan: once the
    alignment has converged, the vxpi correction and the vzpi move (-c tan(bg1_high)) are
    small.
    Returns (delta vzpi = vzpi(bg1_high) - vzpi(bg1_low), vxpi correction c).
    """
    if bg1_low == bg1_high:
        raise ValueError("bg1_low and bg1_high must differ")
    print(f"Entering: align_vxpi")
    xrr_plot.yscale = "linear"
    umv(vg4, XRR_VG4_FINE_MM)
    # low angle
    fit_low = align_vzpi_fine(bg1_position = bg1_low, extent = extent, npts = npts, ct = ct_low, fast = fast, manual_attenuators = manual_attenuators_low, return_fit = True)
    # high angle
    fit_high = align_vzpi_fine(bg1_position = bg1_high, extent = extent, npts = npts, ct = ct_high, fast = fast, manual_attenuators = manual_attenuators_high, return_fit = True)
    # vzpi(bg1) = h + c tan(bg1): correction c and height h at bg1 = 0
    t_low, t_high = _np.tan(_np.deg2rad(bg1_low)), _np.tan(_np.deg2rad(bg1_high))
    v_low, v_high = fit_low["position"], fit_high["position"]
    delta_vzpi = v_high - v_low
    vxpi_offset = delta_vzpi / (t_high - t_low)
    vzpi_zero = (v_low * t_high - v_high * t_low) / (t_high - t_low)
    errors = (fit_low["position_error"], fit_high["position_error"])
    vxpi_error = zero_error = ""
    if None not in errors:
        vxpi_error = f" +/- {_np.hypot(*errors) / abs(t_high - t_low):.3f}"
        zero_error = f" +/- {_np.hypot(errors[0] * t_high, errors[1] * t_low) / abs(t_high - t_low):.4f}"
    print(CYAN(f"vxpi alignment: vzpi {v_low:.4f} at bg1 {bg1_low:+.3f}, {v_high:.4f} at bg1 "
               f"{bg1_high:+.3f} (delta vzpi {delta_vzpi:+.4f} mm); moves (errors: fits only):"))
    print(CYAN(f"  vxpi {vxpi_offset:+.3f} mm{vxpi_error}  estimated correction, to {vxpi.position + vxpi_offset:.3f}"))
    print(CYAN(f"  vzpi {vzpi_zero - vzpi.position:+.4f} mm  to {vzpi_zero:.4f}{zero_error}, the height at bg1 = 0"))
    print(CYAN(f"  bg1  {-bg1.position:+.3f} deg  to 0"))
    umv(vxpi, vxpi.position + vxpi_offset, vzpi, vzpi_zero, bg1, 0)
    print(f"Exiting: align_vxpi")
    return delta_vzpi, vxpi_offset


XRR_VXPI_TOLERANCE_MM = 0.25  # |vxpi_offset| (mm) below which vxpi is aligned; 0.1 mm is about the noise (archive ihma726)
XRR_VXPI_MAX_TRIES = 3


def align_vxpi_converge(tolerance=None, max_tries=None, **align_vxpi_args):
    """
    Repeat align_vxpi until the vxpi correction it applies is below `tolerance` (mm),
    at most `max_tries` times (the vxpi alignment is the step that fails most often).
    Returns (number of tries, last vxpi offset). Raises XrrSampleFailed if it does not converge.
    """
    tolerance = XRR_VXPI_TOLERANCE_MM if tolerance is None else tolerance
    max_tries = XRR_VXPI_MAX_TRIES if max_tries is None else max_tries
    for tries in range(1, max_tries + 1):
        delta_vzpi, vxpi_offset = align_vxpi(**align_vxpi_args)
        if abs(vxpi_offset) < tolerance:
            print(GREEN(f"vxpi converged after {tries} tries (last offset {vxpi_offset:.3f} mm)"))
            return tries, vxpi_offset
    raise XrrSampleFailed(f"vxpi did not converge in {max_tries} tries "
                          f"(last offset {vxpi_offset:.3f} mm, tolerance {tolerance} mm)")


XRR_VYPI_EDGE_WINDOW_MM = (7.0, 13.0)  # |relative vypi| range scanned on each side of the loader
XRR_LOADER_WIDTH_MM = 20.0             # distance between the two edges seen by align_vypi
XRR_LOADER_WIDTH_TOLERANCE_MM = 2.0    # |width - XRR_LOADER_WIDTH_MM| above which the edges are refused


def align_vypi(fast = True, manual_attenuators=14):
    """
    Centre vypi on the loader: direct beam scans over both sides (XRR_VYPI_EDGE_WINDOW_MM,
    -13..-7 and +7..+13 mm relative), edges fitted with fit_edge (falling then rising
    intensity). If an edge is not found or the width differs from XRR_LOADER_WIDTH_MM (20)
    by more than XRR_LOADER_WIDTH_TOLERANCE_MM (2), vypi stays where it was.
    Returns (centre, width), or (vypi position, None) when vypi was not moved.
    """
    edge_near, edge_far = XRR_VYPI_EDGE_WINDOW_MM
    if fast:
        check_fast_scan_counters()  # before anything moves
    umv(bg1,0)
    godb()
    if fast == True:
        try_to_move_filters(manual_attenuators)
        counter = det
    else :
        counter = detc

    def edge_scan(start, stop):
        if fast:
            fdscan(vypi, start, stop, 120, .1)  # no counter argument: XRR_FAST_SCAN_MG
        else:
            dscan(vypi, start, stop, 120, .1, counter)

    plotselect(counter)
    vypi1 = vypi2 = None
    try:
        edge_scan(-edge_far, -edge_near)
        vypi1 = fit_edge(vypi, counter, "down", label="vypi edge")["position"]
        edge_scan(edge_near, edge_far)
        vypi2 = fit_edge(vypi, counter, "up", label="vypi edge")["position"]
    except XrrSampleFailed as e:
        print(RED(f"vypi edge not found: {e}"))
    finally:
        if fast:
            filters.auto()
    if vypi1 is None or vypi2 is None:
        elog_print("ERROR vypi edge not found, using estimated vypi position")
        return vypi.position, None

    center = (vypi2+vypi1)/2
    width = (vypi2-vypi1)
    if abs(width - XRR_LOADER_WIDTH_MM) > XRR_LOADER_WIDTH_TOLERANCE_MM:
        print(RED(f"ERROR the width {width:.3f} is too different from {XRR_LOADER_WIDTH_MM}"))
        elog_print("ERROR the width is too different from the expected one, using estimated vypi position")
        return vypi.position, None
    print(CYAN(f"center is at vypi {center:.3f}, width is {width:.3f}"))
    umv(vypi, center)
    return center, width


def align(coarse_extent=1, coarse_npts=200, coarse_bg1=.1, bg1_position=.3,
          vzpi_extent=.3, vzpi_npts=100, vzpi_ct=.1, vxpi_bg1_low=-.3, vxpi_bg1_high=.3,
          vxpi_repeats=1, vxpi_converge=False, direct_beam=True, fast=True, open_beamline=True):
    """
    Sample alignment sequence. The defaults reproduce the previous align().

        coarse bg1 scan  +/- coarse_extent, coarse_npts intervals, at bg1 = coarse_bg1
        vzpi scan        +/- vzpi_extent, vzpi_npts intervals, vzpi_ct s, at bg1 = bg1_position
        fine bg1 scan    at bg1 = bg1_position
        vxpi             from vzpi scans at bg1 = vxpi_bg1_low and vxpi_bg1_high (may be
                         on the same side of 0, but different), then vzpi to the height
                         extrapolated to bg1 = 0 and bg1 to 0 (align_vxpi):
                         vxpi_repeats times (0: no vxpi alignment), or until it converges
                         if vxpi_converge
                         (tolerance XRR_VXPI_TOLERANCE_MM, at most XRR_VXPI_MAX_TRIES tries)
        fine bg1 scan    at bg1 = bg1_position
        direct beam      transmission_direct_beam() if direct_beam
    fast: continuous scans with manual attenuators and det, else step scans with detc
    (the fine bg1 scan is always a step scan). Every scan is fitted with fit_peak: a scan
    without a usable peak raises XrrSampleFailed (in run_sheet, the sample fails).
    Returns a dict (vxpi tries, last vxpi offset), as written in the run_sheet log.
    """
    if vxpi_bg1_low == vxpi_bg1_high:
        raise ValueError("vxpi_bg1_low and vxpi_bg1_high must differ")
    if open_beamline:
        open_bl()
    align_bg1_coarse(bg1_position=coarse_bg1, extent=coarse_extent, npts=coarse_npts, fast=fast)
    align_vzpi_fine(bg1_position=bg1_position, extent=vzpi_extent, npts=vzpi_npts, ct=vzpi_ct, fast=fast)
    align_bg1_fine(bg1_position=bg1_position)
    vxpi_tries, vxpi_offset = 0, None
    if vxpi_converge:
        vxpi_tries, vxpi_offset = align_vxpi_converge(bg1_low=vxpi_bg1_low, bg1_high=vxpi_bg1_high, fast=fast)
    else:
        for vxpi_tries in range(1, vxpi_repeats + 1):
            delta_vzpi, vxpi_offset = align_vxpi(bg1_low=vxpi_bg1_low, bg1_high=vxpi_bg1_high, fast=fast)
    align_bg1_fine(bg1_position=bg1_position)
    if direct_beam:
        transmission_direct_beam()
    return {"vxpi_tries": vxpi_tries,
            "vxpi_last_offset": None if vxpi_offset is None else round(vxpi_offset, 4)}

