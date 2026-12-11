"""Optics and beam alignment / checks: mirror, monochromator, direct beam, beam size."""


def tunemir():
    xrr_plot.yscale = "linear"
    plotselect(mon4)
    dscan(ma2,-.01, .01, 50, .2, mon4, detc)
    print(CYAN(f"correcting ma2 by {cen(mon4)-ma2.position:.4f}"))
    goto_cen(mon4)


def monochromator_check():
    # simple scan, no centering afterwards, the feedback should take care of it
    feedbackoff()
    try:
        dscan(x2p,-1,1,40,0.1,monopt1,mag)
    finally:
        feedbackon()  # also after an error or Ctrl-C
    for iii in np.arange(20, 0, -1):
        print(ORANGE(f"checking mono, sleeping {iii}s for stabilisation...   "), end="\r")
        sleep(1)


def transmission_direct_beam(count_time=1):
    """
    Direct beam through the aligned sample: vg4 XRR_VG4_FINE_MM, godb(), bg1 at 0, step scan
    of psi over +/-0.02 (50 intervals), counters XRR_MEASURE_COUNTERS (detc and mon4 for
    measure_direct_beam_amp). count_time: per point (s), as the XRR scan (measure passes its
    own) so that both are counted the same way.
    """
    counters = measure_counters()
    plotselect(detc)
    umv(vg4, XRR_VG4_FINE_MM)
    godb()
    umv(bg1,0)
    dscan(psi,-.02,.02,50,count_time, *counters)


def beam_size_from_vzpi_scan():
    """
    Beam size from the vzpi scans at bg1 = 0.1 to 1 (psi = 2 bg1), fitted with the session's
    fitslit_nobg. Returns {bg1: beam FWHM (None if the fit failed)}.
    """
    print(f"Entering: beam_size_from_vzpi_scan")
    xrr_plot.yscale = "linear"
    check_fast_scan_counters()  # fast scans only
    umv(vg4, XRR_VG4_FINE_MM)
    sizes = {}
    for bg1_pos in [.1,.2,.3,.4,.5,.6,.7,.8,.9,1.]:
        newdataset(f"run3_bg1_{bg1_pos:.1f}") 
        filters.auto()
        umv(bg1, bg1_pos, psi, 2*bg1_pos)
        manual_attenuators = fil.position
        filters.manu()
        try_to_move_filters(manual_attenuators)
        counter = det
        plotselect(counter)
        fdscan(vzpi, -.1, .1, 100, .2)  # no counter argument: XRR_FAST_SCAN_MG
        filters.auto()
        try: 
            height, position, FWHM, beamFWHM = fitslit_nobg(y=counter)
            print(CYAN(f"beam size from vzpi scan is {beamFWHM:.4f}"))
        except Exception as e:
            print(RED(f"bg1 {bg1_pos:.1f}: beam size fit failed: {type(e).__name__}: {e}"))
            beamFWHM = None
        sizes[bg1_pos] = beamFWHM
    print(f"Exiting: beam_size_from_vzpi_scan")
    return sizes
