"""Sample alignment: bg1 (theta), vzpi (height), vxpi (along beam), vypi (transverse), and full alignment sequences."""


def align_bg1_coarse2(bg1_position = .1, extent = .6, npts = 200, fast = True,  manual_attenuators = 7):
    """
    coarse tune of bg1 with large slits
    """
    print(f"Entering: align_bg1_coarse2")
    xrr_plot.yscale = "linear"
    umv(vg4, .6, bg1, bg1_position, psi, 2*bg1_position)
    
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


def align_bg1_fine2(bg1_position = .3):
    """
    fine tune of bg1 at .1 with 0.002 deg resolution (500 pts/deg)
    """
    print(f"Entering: align_bg1_fine2")
    xrr_plot.yscale = "linear"
    umv(vg4, .05, bg1, bg1_position, psi, 2*bg1_position)
    plotselect(detc)
    dscan(bg1, -.05, .05, 50, .2)
    position = cen(detc)
    umv(bg1, position)
    bg1.position = bg1_position
    print(f"Exiting: align_bg1_fine2")
    return position


def align_vzpi_fine2(bg1_position = .3, extent = .050, npts = 50, ct = .2, fast = True, manual_attenuators = 4):
    """
    tune vzpi with 0.002 resolution at bg1 = .1, psi = .2
    """
    print(f"Entering: align_vzpi_fine2")
    xrr_plot.yscale = "linear"
    umv(vg4, 0.05)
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
    try: 
        height, position, FWHM, beamFWHM = fitslit_nobg(y=current_det)
    except Exception as e:
        print(e)
        position = cen(current_det)
    umv(vzpi, position)
    print(f"Exiting: align_vzpi_fine2")
    return position


def align_vxpi2(bg1_low=-.3, bg1_high=.3, ct_low=.2, ct_high=.2, extent = .075, npts = 150, fast = True, 
                manual_attenuators_low = 4, manual_attenuators_high = 4):
    """
    tune vxpi (position along the beam) to get the center of rotation at the enter of the sample
    """
    print(f"Entering: align_vxpi2")
    xrr_plot.yscale = "linear"
    umv(vg4, 0.05)
    # low angle
    vzpi_low = align_vzpi_fine2(bg1_position = bg1_low, extent = extent, npts = npts, ct = ct_low, fast = fast, manual_attenuators = manual_attenuators_low)
    # high angle
    vzpi_high = align_vzpi_fine2(bg1_position = bg1_high, extent = extent, npts = npts, ct = ct_high, fast = fast, manual_attenuators = manual_attenuators_high)
    # vxpi offset
    delta_vzpi = vzpi_high-vzpi_low
    vxpi_offset = (delta_vzpi)/np.deg2rad(bg1_high-bg1_low)
    print(CYAN(f"delta vzpi = {delta_vzpi:.4f} ; vxpi_offset = {vxpi_offset:.3f}"))
    umvr(vxpi,vxpi_offset)
    print(f"Exiting: align_vxpi2")
    return delta_vzpi, vxpi_offset


XRR_VXPI_TOLERANCE_MM = 0.1   # |vxpi_offset| (mm) below which vxpi is aligned; refine from run logs
XRR_VXPI_MAX_TRIES = 3


def align_vxpi_converge(tolerance=None, max_tries=None, **align_vxpi2_args):
    """
    Repeat align_vxpi2 until the vxpi correction it applies is below `tolerance` (mm),
    at most `max_tries` times (the vxpi alignment is the step that fails most often).
    Returns (number of tries, last vxpi offset). Raises XrrSampleFailed if it does not converge.
    """
    tolerance = XRR_VXPI_TOLERANCE_MM if tolerance is None else tolerance
    max_tries = XRR_VXPI_MAX_TRIES if max_tries is None else max_tries
    for tries in range(1, max_tries + 1):
        delta_vzpi, vxpi_offset = align_vxpi2(**align_vxpi2_args)
        if abs(vxpi_offset) < tolerance:
            print(GREEN(f"vxpi converged after {tries} tries (last offset {vxpi_offset:.3f} mm)"))
            return tries, vxpi_offset
    raise XrrSampleFailed(f"vxpi did not converge in {max_tries} tries "
                          f"(last offset {vxpi_offset:.3f} mm, tolerance {tolerance} mm)")


def align_vypi(fast = True, manual_attenuators=14):
    umv(bg1,0)
    godb()
    if fast == True:
        try_to_move_filters(manual_attenuators)
        plotselect(det)
        fdscan(vypi, -13, -7, 120,.1)
        try: 
            height, vypi1, FWHM = fitstepdown(y=det)
        except Exception as e:
            # if the fit has failed
            print(e)
            vypi1 = cen(det)
        fdscan(vypi, 7, 13, 120,.1)
        try: 
            height, vypi2, FWHM = fitstepup(y=det)
        except Exception as e:
            # if the fit has failed
            print(e)
            vypi2 = cen(det)
        filters.auto()

    else :
        plotselect(detc)
        dscan(vypi, -13, -7, 120, .1)
        try: 
            height, vypi1, FWHM, beamFWHM = fitstepdown(y=detc)
        except Exception as e:
            # if the fit has failed
            print(e)
            vypi1 = cen(detc)
        dscan(vypi, 7, 13, 120, .1)
        try: 
            height, vypi2, FWHM, beamFWHM = fitstepup(y=detc)
        except Exception as e:
            # if the fit has failed
            print(e)
            vypi2 = cen(detc)
            
    center = (vypi2+vypi1)/2
    width = (vypi2-vypi1)
    if abs(width-20) > 2 :
        print(RED("ERROR the width is too different from the expected one"))
        elog_print("ERROR the width is too different from the expected one, using estimated vypi position")
        center = vypi.position
    print(CYAN(f"center is at vypi {center:.3f}, width is {width:.3f}"))
    umv(vypi, center)
    return center, width


def align():
    # alignment procedure
    open_bl()
    align_bg1_coarse2(extent = 1, npts = 200, fast=True)
    align_vzpi_fine2(bg1_position = .3, extent = .3, npts = 100, ct = .1)
    align_bg1_fine2()
    align_vxpi2()
    #align_vxpi2()
    align_bg1_fine2()
    # direct beam through sample away of interface
    # umvr(vzpi, -.725/2)
    # transmission_direct_beam()    
    # umvr(vzpi, .725/2)
    # direct beam above sample
    # umvr(vzpi, -1.5)
    # transmission_direct_beam()    
    # umvr(vzpi, 1.5)
    # direct beam at interface
    # align_vzpi_fine2(bg1_position = .3, extent = .3, npts = 100, ct = .1)
    transmission_direct_beam()


def fast_align():
    # alignment procedure
    open_bl()
    align_bg1_coarse2(extent = .5, npts = 100, fast=True)
    align_vzpi_fine2(bg1_position = .3, extent = .3, npts = 100, ct = .1)
    align_bg1_fine2()
    #align_vxpi2()
    align_vxpi2()
    align_bg1_fine2()


def alignAM():
    # alignment procedure
    open_bl()
    align_bg1_coarse2(extent = .4, npts = 100)
    align_vzpi_fine2(bg1_position = .2, extent = .3, npts = 100, ct = .1)
    align_bg1_fine2(bg1_position = .2)
    align_vxpi2(bg1_low=-.2, bg1_high=.2)
    align_vxpi2(bg1_low=-.2, bg1_high=.2)
    align_bg1_fine2(bg1_position = .2)
