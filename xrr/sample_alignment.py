"""Sample alignment: bg1 (theta), vzpi (height), vxpi (along beam), vypi (transverse), and full alignment sequences."""


def align_bg1_coarse2(bg1_position = .1, extent = .6, npts = 200, fast = True,  manual_attenuators = 7):
    """
    coarse tune of bg1 with large slits
    """
    print(f"Entering: align_bg1_coarse2")
    xrr_plot.yscale = "linear"
    umv(vg4, XRR_VG4_COARSE_MM, bg1, bg1_position, psi, 2*bg1_position)
    
    if fast == True :
        try_to_move_filters(manual_attenuators)
        plotselect(det)
        fdscan(bg1, -extent, extent, npts, .2)
        position = cen(det)
        filters.auto()
    else:
        plotselect(detc)
        dscan(bg1, -extent, extent, npts, .2)
        position = cen(detc)
    umv(bg1, position)
    bg1.position = bg1_position
    print(f"Exiting: align_bg1_coarse2")
    return position


def align_bg1_fine(bg1_position = .3):
    """
    fine tune of bg1 at .1 with 0.002 deg resolution (500 pts/deg)
    """
    print(f"Entering: align_bg1_fine")
    xrr_plot.yscale = "linear"
    umv(vg4, XRR_VG4_FINE_MM, bg1, bg1_position, psi, 2*bg1_position)
    plotselect(detc)
    dscan(bg1, -.05, .05, 50, .2)
    position = cen(detc)
    umv(bg1, position)
    bg1.position = bg1_position
    print(f"Exiting: align_bg1_fine")
    return position


def align_vzpi_fine(bg1_position = .3, extent = .050, npts = 50, ct = .2, fast = True, manual_attenuators = 4,
                     return_fit = False):
    """
    tune vzpi with 0.002 resolution at bg1 = .1, psi = .2
    The peak is fitted with fit_peak (Gaussian, checked; half-height midpoint if the fit is
    rejected); XrrSampleFailed if no usable peak, and vzpi is then not moved.
    return_fit: return the fit_peak dict instead of the position.
    """
    print(f"Entering: align_vzpi_fine")
    xrr_plot.yscale = "linear"
    umv(vg4, XRR_VG4_FINE_MM)
    umv(bg1, bg1_position, psi, 2*bg1_position)
    if fast:
        try_to_move_filters(manual_attenuators)
        current_det = det
        current_scan = fdscan
    else :
        current_det = detc
        current_scan = dscan

    plotselect(current_det)
    current_scan(vzpi, -extent, extent, npts, ct)
    filters.auto()
    fit = fit_peak(vzpi, current_det, label="vzpi fit")
    position = fit["position"]
    umv(vzpi, position)
    print(f"Exiting: align_vzpi_fine")
    return fit if return_fit else position


def align_vxpi(bg1_low=-.3, bg1_high=.3, ct_low=.2, ct_high=.2, extent = .075, npts = 150, fast = True, 
                manual_attenuators_low = 4, manual_attenuators_high = 4):
    """
    tune vxpi (position along the beam) to get the center of rotation at the enter of the sample
    """
    print(f"Entering: align_vxpi")
    xrr_plot.yscale = "linear"
    umv(vg4, XRR_VG4_FINE_MM)
    # low angle
    fit_low = align_vzpi_fine(bg1_position = bg1_low, extent = extent, npts = npts, ct = ct_low, fast = fast, manual_attenuators = manual_attenuators_low, return_fit = True)
    # high angle
    fit_high = align_vzpi_fine(bg1_position = bg1_high, extent = extent, npts = npts, ct = ct_high, fast = fast, manual_attenuators = manual_attenuators_high, return_fit = True)
    # vxpi offset
    delta_vzpi = fit_high["position"]-fit_low["position"]
    vxpi_offset = (delta_vzpi)/np.deg2rad(bg1_high-bg1_low)
    errors = (fit_low["position_error"], fit_high["position_error"])
    error_text = ""
    if None not in errors:
        vxpi_error = np.hypot(*errors)/np.deg2rad(bg1_high-bg1_low)
        error_text = f" +/- {vxpi_error:.3f} (fit only)"
    print(CYAN(f"delta vzpi = {delta_vzpi:.4f} ; vxpi_offset = {vxpi_offset:.3f}{error_text}"))
    umvr(vxpi,vxpi_offset)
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
    """
    edge_near, edge_far = XRR_VYPI_EDGE_WINDOW_MM
    umv(bg1,0)
    godb()
    if fast == True:
        try_to_move_filters(manual_attenuators)
        counter, scan = det, fdscan
    else :
        counter, scan = detc, dscan
    plotselect(counter)
    vypi1 = vypi2 = None
    try:
        scan(vypi, -edge_far, -edge_near, 120, .1)
        vypi1 = fit_edge(vypi, counter, "down", label="vypi edge")["position"]
        scan(vypi, edge_near, edge_far, 120, .1)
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
        print(RED("ERROR the width is too different from the expected one"))
        elog_print("ERROR the width is too different from the expected one, using estimated vypi position")
        center = vypi.position
    print(CYAN(f"center is at vypi {center:.3f}, width is {width:.3f}"))
    umv(vypi, center)
    return center, width


def align(coarse_extent=1, coarse_npts=200, coarse_bg1=.1, bg1_position=.3,
          vzpi_extent=.3, vzpi_npts=100, vzpi_ct=.1, vxpi_bg1=.3,
          vxpi_repeats=1, vxpi_converge=False, direct_beam=True, fast=True, open_beamline=True):
    """
    Sample alignment sequence. The defaults reproduce the previous align().

        coarse bg1 scan  +/- coarse_extent, coarse_npts points, at bg1 = coarse_bg1
        vzpi scan        +/- vzpi_extent, vzpi_npts points, vzpi_ct s, at bg1 = bg1_position
        fine bg1 scan    at bg1 = bg1_position
        vxpi             from vzpi scans at bg1 = -vxpi_bg1 and +vxpi_bg1:
                         vxpi_repeats times, or until it converges if vxpi_converge
                         (tolerance XRR_VXPI_TOLERANCE_MM, at most XRR_VXPI_MAX_TRIES tries)
        fine bg1 scan    at bg1 = bg1_position
        direct beam      transmission_direct_beam() if direct_beam
    fast: continuous scans with manual attenuators and det, else step scans with detc
    (the fine bg1 scan is always a step scan).
    Returns a dict (vxpi tries, last vxpi offset), as written in the run_sheet log.
    """
    if open_beamline:
        open_bl()
    align_bg1_coarse2(bg1_position=coarse_bg1, extent=coarse_extent, npts=coarse_npts, fast=fast)
    align_vzpi_fine(bg1_position=bg1_position, extent=vzpi_extent, npts=vzpi_npts, ct=vzpi_ct, fast=fast)
    align_bg1_fine(bg1_position=bg1_position)
    if vxpi_converge:
        vxpi_tries, vxpi_offset = align_vxpi_converge(bg1_low=-vxpi_bg1, bg1_high=vxpi_bg1, fast=fast)
    else:
        for vxpi_tries in range(1, vxpi_repeats + 1):
            delta_vzpi, vxpi_offset = align_vxpi(bg1_low=-vxpi_bg1, bg1_high=vxpi_bg1, fast=fast)
    align_bg1_fine(bg1_position=bg1_position)
    if direct_beam:
        transmission_direct_beam()
    return {"vxpi_tries": vxpi_tries, "vxpi_last_offset": round(vxpi_offset, 4)}


def fast_align():
    """Shorter coarse bg1 scan, no direct beam scan."""
    return align(coarse_extent=.5, coarse_npts=100, direct_beam=False)


def alignAM():
    """
    AM samples: bg1 at 0.2, vxpi aligned twice at bg1 +/-0.3, no direct beam scan.
    Coarse bg1 scan +/-0.6 (same 0.008 step as before): the bg1 zero moved by up to 0.6 deg
    between neighbours in ihma802. vxpi at +/-0.2 was too noisy there (corrections up to 2 mm).
    """
    return align(coarse_extent=.6, coarse_npts=150, bg1_position=.2, vxpi_bg1=.3,
                 vxpi_repeats=2, direct_beam=False)
