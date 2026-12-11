"""Sample measurement: specular + background XRR scans and online processing."""


# Processing parameters (xrr_processor, ewoksbm32 Preprocess). The processor normalises
# detc by mon4 - dark_current * itime, divides by direct_beam_amp and corrects the footprint
# with beam_size / sample_length.
XRR_DEFAULT_LENGTH_MM = 4.0       # sample length along the beam (also the sheet default)
XRR_MON4_DARK_CPS = 2000          # mon4 dark counts per second (ihma802, shutter closed: 2015-2020)
XRR_DIRECT_BEAM_AMP = 64351       # detc / (mon4 - dark) at psi = 0, beam through the aligned sample;
                                  # ihma726: 58-80 k (median 65 k)
XRR_BEAM_SIZE_MM = 0.042          # vertical beam size on the sample (beam_size_from_vzpi_scan)
XRR_PROCESSOR_ZRANGE = 100        # inverse FT: z range
XRR_PROCESSOR_QMAX = 1.0          # clean signal: maximum q (1/A)
XRR_PROCESSOR_PEAK_DISTANCE = 60  # inverse FT: minimum peak distance
# energy, tthmin and the dataset paths (det_path, mon_path) are not set here: they are kept
# by xrr_processor in the session and printed by measure.

# Counters of the XRR scans and of the direct beam scan, by name in the session: detc (the
# processor's det_path, detcor; its inputs det and attfact are counted with it), mon4 (the
# processor's mon_path), det (raw counts) and attn (attenuator). mon3, in the measurement
# group, is no longer recorded: xrr_set(XRR_MEASURE_COUNTERS=(..., "mon3")) to add it.
XRR_MEASURE_COUNTERS = ("detc", "det", "mon4", "attn")

# Values used by measure when dark_current / direct_beam_amp are not given: the constants
# above until measure_dark_current / measure_direct_beam_amp replace them. A dict, so the
# update is seen by every function whatever namespace the session calls them from.
XRR_CALIBRATION = {"dark_current": XRR_MON4_DARK_CPS, "direct_beam_amp": XRR_DIRECT_BEAM_AMP}

XRR_DARK_COUNT_TIME = 10.0        # s, sct(mon4) with the shutters closed
XRR_DARK_SHUTTERS = (2,)          # shutter 2 alone stops the beam before mon4 (go() reopens 1 and 2)
XRR_DARK_MAX_CPS = 10000          # above this, beam reaches mon4: the dark current is not updated


def measure_counters():
    """The counters of XRR_MEASURE_COUNTERS (NameError if one is not in the session)."""
    return [_session_object(name) for name in XRR_MEASURE_COUNTERS]


def xrr_scan_ewoks(psi_start, psi_stop, npts, count_time,
                    bg_psi_start, bg_psi_stop, bg_npts, bg_offset, bg_count_time, *counter_args):
    """
    Specular and background a2scan of psi and bg1, then online processing. counter_args:
    the counters of both scans; none given: XRR_MEASURE_COUNTERS.
    """
    counter_args = counter_args or measure_counters()
    xrr_plot.yscale = "log"

    from esrf_ontologies import technique
    technique_metadata = technique.get_technique_metadata("XRR")

    # For ICAT:
    technique_metadata.fill_dataset_metadata(current_session.scan_saving.dataset)

    # For HDF5:
    scan_info = technique_metadata.get_scan_info()

    #Acq scan
    scan = a2scan(psi, psi_start, psi_stop, bg1, psi_start/2, psi_stop/2, npts, count_time, *counter_args, scan_info=scan_info)

    #Background scan
    background = a2scan(psi, bg_psi_start, bg_psi_stop, bg1, bg_psi_start/2+bg_offset, bg_psi_stop/2+bg_offset, bg_npts, bg_count_time, *counter_args, scan_info=scan_info)

    # run_processing takes the scan numbers from the scans (xrr_processor.scan_nb and
    # bg_scan_nb are not parameters, and recent blissoda refuses unknown attributes)

    xrr_processor.run_processing(scan, background)


def measure(psi_start=-.2, psi_stop=4.2, npts=440, count_time=1,
            bg_psi_start=None, bg_psi_stop=None, bg_npts=None, bg_offset=.05, bg_count_time=None,
            sample_length=None, direct_beam_amp=None, dark_current=None, beam_size=None,
            zrange=None, qmax=None, peak_distance=None, direct_beam=False, open_beamline=True):
    """
    XRR measurement: specular scan (psi, bg1 = psi/2), background scan with bg1 offset by
    bg_offset, then online processing. The defaults reproduce the previous measure().

    Background scan: bg_psi_start, bg_psi_stop, bg_npts and bg_count_time default to the
    specular scan values.
    These xrr_processor parameters are set here, so they are not inherited from a previous
    measurement: sample_length (mm), direct_beam_amp, dark_current (mon4 counts/s),
    beam_size (mm), zrange, qmax, peak_distance; itime is the count time. None: the XRR_*
    constants above, read at each call (XRR_DEFAULT_LENGTH_MM, XRR_BEAM_SIZE_MM,
    XRR_PROCESSOR_*), so that xrr_set changes them. energy, tthmin and the dataset paths stay as in the session; they are printed.
    dark_current None: XRR_CALIBRATION (XRR_MON4_DARK_CPS or the last measure_dark_current).
    direct_beam_amp (detc / (mon4 - dark) at psi = 0, the beam through the aligned sample):
        None     XRR_CALIBRATION (XRR_DIRECT_BEAM_AMP or the last measure_direct_beam_amp)
        "fit"    measured now on this sample: transmission_direct_beam(count_time) and its fit
                 (measure_direct_beam_amp); the direct_beam scan is then not repeated
        "scan"   left to the processor: the point nearest psi = 0 of the specular scan
        a number that value
    direct_beam: run transmission_direct_beam(count_time) before the XRR scans.
    """
    bg_psi_start = psi_start if bg_psi_start is None else bg_psi_start
    bg_psi_stop = psi_stop if bg_psi_stop is None else bg_psi_stop
    bg_npts = npts if bg_npts is None else bg_npts
    bg_count_time = count_time if bg_count_time is None else bg_count_time
    if bg_count_time != count_time:
        # ewoksbm32 uses itime for both scans (itime_bg = itime)
        print(ORANGE(f"bg_count_time {bg_count_time} differs from count_time {count_time}: the "
                     f"on-line processing corrects the background dark current with {count_time} s"))
    sample_length = XRR_DEFAULT_LENGTH_MM if sample_length is None else sample_length
    beam_size = XRR_BEAM_SIZE_MM if beam_size is None else beam_size
    zrange = XRR_PROCESSOR_ZRANGE if zrange is None else zrange
    qmax = XRR_PROCESSOR_QMAX if qmax is None else qmax
    peak_distance = XRR_PROCESSOR_PEAK_DISTANCE if peak_distance is None else peak_distance

    if open_beamline:
        open_bl()
    dark_current = XRR_CALIBRATION["dark_current"] if dark_current is None else dark_current
    if isinstance(direct_beam_amp, str):
        if direct_beam_amp == "fit":
            direct_beam_amp = measure_direct_beam_amp(dark_current=dark_current, update=False,
                                                      count_time=count_time)
            direct_beam = False
        elif direct_beam_amp == "scan":
            direct_beam_amp = None  # the processor estimates it from the scan
        else:
            raise ValueError('direct_beam_amp: None, "fit", "scan" or a number')
    elif direct_beam_amp is None:
        direct_beam_amp = XRR_CALIBRATION["direct_beam_amp"]
    if direct_beam:
        transmission_direct_beam(count_time=count_time)
    plotselect(detc)
    xrr_processor.sample_length = sample_length
    xrr_processor.direct_beam_amp = direct_beam_amp
    xrr_processor.dark_current = dark_current
    xrr_processor.itime = count_time
    xrr_processor.beam_size = beam_size
    xrr_processor.zrange = zrange
    xrr_processor.qmax = qmax
    xrr_processor.peak_distance = peak_distance
    _print_processor_settings()
    xrr_scan_ewoks(psi_start=psi_start, psi_stop=psi_stop, npts=npts, count_time=count_time,
                    bg_psi_start=bg_psi_start, bg_psi_stop=bg_psi_stop, bg_npts=bg_npts,
                    bg_offset=bg_offset, bg_count_time=bg_count_time)


def _reopen_beam(tries=3):
    """go() (attenuators, shutters 1 and 2), retried: its mv(fil) fails at random."""
    for attempt in range(1, tries + 1):
        print(GREEN("reopening the beam (go)"))
        try:
            go()
            return
        except Exception as e:
            print(RED(f"go() failed ({type(e).__name__}: {e}), try {attempt} of {tries}"))
    raise RuntimeError("could not reopen the beam: the shutters may be closed, run go()")


def measure_dark_current(count_time=None, update=True, shutters=None):
    """
    mon4 dark current (counts/s): close the shutters, new sample "dark_current" with a dataset
    named after the date, sct(count_time, mon4), then reopen with go() (also on error or
    Ctrl-C). update: store it in XRR_CALIBRATION (used by measure) and in
    xrr_processor.dark_current. Not updated if the rate is above XRR_DARK_MAX_CPS (beam on
    mon4: shutter not closed?). Returns the dark current (counts/s).
    The scans that follow are saved in the dark_current sample until the next newsample.
    """
    import time as _time
    count_time = XRR_DARK_COUNT_TIME if count_time is None else count_time
    shutters = XRR_DARK_SHUTTERS if shutters is None else shutters
    try:
        for shutter in shutters:
            shcl(shutter)
        newsample("dark_current")
        newdataset(_time.strftime("%Y%m%d_%H%M%S"))
        scan = sct(count_time, mon4)
        counts = float(_np.sum(_scan_values(scan, mon4)))
    finally:
        _reopen_beam()
    dark = counts / count_time
    if dark > XRR_DARK_MAX_CPS:
        print(RED(f"mon4 dark current {dark:.0f} counts/s above {XRR_DARK_MAX_CPS}: beam on mon4? "
                  f"not updated (still {XRR_CALIBRATION['dark_current']:.0f})"))
        return dark
    print(CYAN(f"mon4 dark current {dark:.1f} counts/s ({counts:.0f} counts in {count_time} s)"))
    if update:
        previous = XRR_CALIBRATION["dark_current"]
        XRR_CALIBRATION["dark_current"] = dark
        xrr_processor.dark_current = dark
        print(GREEN(f"dark_current updated: {previous:.0f} -> {dark:.1f}"))
    print(YELLOW("now in sample dark_current: call newsample/newdataset before measuring"))
    return dark


def measure_direct_beam_amp(scan=None, dark_current=None, update=True, count_time=1):
    """
    direct_beam_amp from the direct beam scan: detc / (mon4 - dark_current * count time),
    fitted over psi with fit_flat_top_xy (the beam seen through the vg4 slit has a flat top);
    the amplitude is the top of the fit (height + background). scan None: run transmission_direct_beam() first (sample in place at
    bg1 = 0, vg4 XRR_VG4_FINE_MM, as the psi = 0 point of the XRR scan); otherwise use that
    scan. count_time: of the direct beam scan run here (as the XRR scan to be normalised).
    update: store it in XRR_CALIBRATION (used by measure). Returns the amplitude.
    Raises XrrSampleFailed if no peak is found.
    """
    dark_current = XRR_CALIBRATION["dark_current"] if dark_current is None else dark_current
    if scan is None:
        transmission_direct_beam(count_time=count_time)
        scan = _last_scan()
    psi_values = _scan_values(scan, psi)
    det_values = _scan_values(scan, detc)
    mon_values = _scan_values(scan, mon4)
    count_time = scan.scan_info.get("count_time", count_time)
    n = min(len(psi_values), len(det_values), len(mon_values))
    monitor = mon_values[:n] - dark_current * count_time
    keep = _np.isfinite(psi_values[:n]) & _np.isfinite(det_values[:n]) & (monitor > 0)
    order = _np.argsort(psi_values[:n][keep])
    x = psi_values[:n][keep][order]
    y = det_values[:n][keep][order] / monitor[keep][order]
    fit = fit_flat_top_xy(x, y, axis_name="psi (detc/mon4)", label="direct beam")
    amp = fit["height"] + fit["background"]
    at_zero = float(_np.interp(0.0, x, y))
    print(CYAN(f"direct beam: top {amp:.0f}, at psi = 0 {at_zero:.0f}, max {y.max():.0f}"))
    if abs(at_zero / amp - 1) > 0.1:
        print(ORANGE("the value at psi = 0 differs from the top by more than 10%: "
                     "check the direct beam scan (psi zero, slit)"))
    if update:
        previous = XRR_CALIBRATION["direct_beam_amp"]
        XRR_CALIBRATION["direct_beam_amp"] = amp
        print(GREEN(f"direct_beam_amp updated: {previous:.0f} -> {amp:.0f}"))
    return amp


def _print_processor_settings():
    """Print the xrr_processor parameters that measure does not set (kept in the session)."""
    values = []
    for name in ("energy", "tthmin", "det_path", "mon_path"):
        try:
            values.append(f"{name} {getattr(xrr_processor, name)}")
        except Exception as e:
            values.append(f"{name} ? ({e})")
    print(CYAN("xrr_processor (from the session): " + ", ".join(values)))

