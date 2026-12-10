"""
Peak and edge fits for the alignment scans.

fit_peak(axis, counter)            Gaussian + constant, e.g. the vzpi scan at bg1 = +/-0.3
fit_edge(axis, counter, "up")      error-function step + constant, e.g. the vypi scans on the
                                   sides of a loader ("up": intensity rises with the axis)
fit_flat_top_xy(x, y)              flat top with error-function sides + constant, e.g. the
                                   direct beam seen through the vg4 slit (psi scan)

Both read the last scan of the session (or the scan given), fit with weights from counting
statistics, check the result and return a dict:

    position, position_error, fwhm, height, background, method, message

The result is checked before anything moves: the position must lie inside the scanned range,
the width between one step and the scanned range, the height must be positive (a peak that
stands out of the noise, an edge with a clear contrast) and, for a peak, the maximum must not
sit on the first or last points. If the fit fails these checks, a model-free estimate is used
instead (midpoint of the points above half height for a peak, half-level crossing for an
edge, method "half-max"). If that fails too, XrrSampleFailed is raised: in run_sheet the
sample is marked failed and the run goes on.

On the archived runs (ihma726, ihma802) the Gaussian gave the most consistent vxpi
corrections (rms 0.07 mm in 2025, against 0.11 mm for the half-height midpoint that cen()
returns); the slit model of the session fit macros did as well but can diverge on bad scans.
Plotting the fit in Flint is optional and never changes the result: a plotting error is only
printed.
"""

import numpy as _np


XRR_FIT_MIN_POINTS = 7          # fewer points than this: no fit
XRR_FIT_PEAK_EDGE_POINTS = 2    # a maximum on the first/last points means the peak is cut
XRR_FIT_MIN_SNR = 5.0           # peak height / noise of the background (or edge contrast)

_FWHM_PER_SIGMA = _np.sqrt(8 * _np.log(2))


def _last_scan():
    """Last scan of the session (fdscan does not return its scan)."""
    from bliss import current_session
    return current_session.scans[-1]


def _scan_channel(scan, item):
    """
    (channel name, values) of an axis or counter in a finished scan. Several channel names
    are tried, then any channel whose name ends with the item's name (a continuous scan may
    name the motor channel after its encoder or its master).
    """
    data = scan.get_data()
    keys = [item]
    name = getattr(item, "name", None)
    for attr in ("fullname", "name"):
        value = getattr(item, attr, None)
        if value:
            keys += [value, f"axis:{value}"]
    for key in keys:
        try:
            return str(key), _np.asarray(data[key], dtype=float)
        except Exception:
            pass
    if name:
        matches = [k for k in data.keys() if str(k).split(":")[-1] == name]
        if len(matches) == 1:
            return str(matches[0]), _np.asarray(data[matches[0]], dtype=float)
    raise KeyError(f"no single channel for {name or item} in the scan "
                   f"(channels: {list(data.keys())})")


def _scan_values(scan, item):
    """Values of an axis or counter in a finished scan (see _scan_channel)."""
    return _scan_channel(scan, item)[1]


def _scan_xy(axis, counter, scan):
    """Sorted, finite (x, y) of a scan, and the name of the counter channel."""
    _, x = _scan_channel(scan, axis)
    y_name, y = _scan_channel(scan, counter)
    n = min(len(x), len(y))
    x, y = x[:n], y[:n]
    keep = _np.isfinite(x) & _np.isfinite(y)
    x, y = x[keep], y[keep]
    order = _np.argsort(x)
    return x[order], y[order], y_name


def _gauss(x, height, position, fwhm, background):
    return height * _np.exp(-0.5 * ((x - position) * _FWHM_PER_SIGMA / fwhm) ** 2) + background


def _edge(x, height, position, fwhm, background):
    """Error-function step of FWHM-equivalent width fwhm; height < 0 for a falling edge."""
    from scipy.special import erf
    return height * 0.5 * (1 + erf((x - position) * _FWHM_PER_SIGMA / fwhm / _np.sqrt(2))) + background


def _flat_top(x, height, position, width, edge, background):
    """Flat top of full width `width` (between the half-height points), erf sides of width `edge`."""
    from scipy.special import erf
    s = abs(edge) / _FWHM_PER_SIGMA * _np.sqrt(2)
    return height * 0.5 * (erf((x - position + width / 2) / s) - erf((x - position - width / 2) / s)) + background


def _weights(y):
    """
    Counting-statistics sigma. For dead-time/attenuation corrected counters the true errors
    are larger, but only the relative weights matter here (the covariance is rescaled by
    the fit quality).
    """
    return _np.sqrt(_np.clip(_np.abs(y), 1.0, None))


def _noise(y):
    """Robust noise estimate from point-to-point differences."""
    if len(y) < 3:
        return 0.0
    return 1.4826 * _np.median(_np.abs(_np.diff(y))) / _np.sqrt(2)


def _plot_fit(label, y_name, y_fit):
    try:
        flint().get_live_plot("default-curve").update_user_data(label, y_name, y_fit)
    except Exception as e:
        print(ORANGE(f"(fit not plotted: {e})"))


def _report(kind, axis, result):
    name = getattr(axis, "name", str(axis))
    colour = CYAN if result["method"] != "half-max" else ORANGE
    error = result["position_error"]
    error = f" +/- {error:.4f}" if error is not None and _np.isfinite(error) else ""
    print(colour(f"{kind} {name}: {result['position']:.4f}{error} ({result['method']}, "
                 f"FWHM {result['fwhm']:.4f}){' - ' + result['message'] if result['message'] else ''}"))


def _half_max_peak(x, y, background):
    """Midpoint of the points above half height (what cen() does), or None."""
    level = background + (y.max() - background) / 2
    above = _np.where(y > level)[0]
    if len(above) == 0:
        return None
    return (x[above[0]] + x[above[-1]]) / 2, x[above[-1]] - x[above[0]]


def fit_peak(axis, counter, scan=None, plot=True, label="peak fit"):
    """
    Fit a peak in the last scan (or `scan`) with a Gaussian on a constant background and
    return a dict (position, position_error, fwhm, height, background, method, message).
    Raises XrrSampleFailed when no usable peak is found. See the module docstring.
    """
    scan = _last_scan() if scan is None else scan
    x, y, y_name = _scan_xy(axis, counter, scan)
    return fit_peak_xy(x, y, y_name=y_name, axis_name=getattr(axis, "name", str(axis)),
                       plot=plot, label=label)


def fit_peak_xy(x, y, y_name=None, axis_name="x", plot=False, label="peak fit"):
    """
    fit_peak on arrays (x sorted, finite), e.g. a ratio of two counters.
    plot needs y_name, the name of the plotted channel.
    """
    x, y = _np.asarray(x, dtype=float), _np.asarray(y, dtype=float)
    if len(x) < XRR_FIT_MIN_POINTS:
        raise XrrSampleFailed(f"peak fit: only {len(x)} points")
    span = x[-1] - x[0]
    step = span / (len(x) - 1)
    n_end = max(3, len(y) // 10)
    background = float(_np.median(_np.r_[y[:n_end], y[-n_end:]]))
    noise = max(_noise(y), _np.sqrt(max(background, 1.0)))
    i_max = int(_np.argmax(y))
    height = y[i_max] - background

    problems = []
    if height < XRR_FIT_MIN_SNR * noise:
        problems.append(f"no peak above the noise (height {height:.3g}, noise {noise:.3g})")
    if i_max < XRR_FIT_PEAK_EDGE_POINTS or i_max >= len(y) - XRR_FIT_PEAK_EDGE_POINTS:
        problems.append("maximum at the end of the scan (peak cut)")
    if problems:
        raise XrrSampleFailed("peak fit: " + "; ".join(problems))

    half = _half_max_peak(x, y, background)
    centre0, width0 = half if half else (x[i_max], 5 * step)
    width0 = max(width0, 2 * step)

    result = None
    message = ""
    try:
        from scipy.optimize import curve_fit
        p, cov = curve_fit(_gauss, x, y, p0=[height, centre0, width0, background],
                           sigma=_weights(y), maxfev=5000)
        errors = _np.sqrt(_np.diag(cov)) if _np.all(_np.isfinite(cov)) else _np.full(4, _np.inf)
        fit_height, position, fwhm, fit_background = p
        fwhm = abs(fwhm)
        checks = [
            (fit_height > 0, "negative height"),
            (x[0] <= position <= x[-1], f"position {position:.4f} outside the scan"),
            (step <= fwhm <= span, f"FWHM {fwhm:.4g} outside [{step:.3g}, {span:.3g}]"),
            (_np.isfinite(errors[1]) and errors[1] < fwhm, "position not determined"),
        ]
        failed = [text for ok, text in checks if not ok]
        if failed:
            message = "Gaussian fit rejected: " + "; ".join(failed)
        else:
            result = {"position": float(position), "position_error": float(errors[1]),
                      "fwhm": float(fwhm), "height": float(fit_height),
                      "background": float(fit_background), "method": "gauss", "message": ""}
            if plot and y_name:
                _plot_fit(label, y_name, _gauss(x, *p))
    except Exception as e:
        message = f"Gaussian fit failed: {e}"

    if result is None:
        if half is None:
            raise XrrSampleFailed(f"peak fit: {message}; no half-height estimate either")
        result = {"position": float(half[0]), "position_error": None, "fwhm": float(half[1]),
                  "height": float(height), "background": background, "method": "half-max",
                  "message": message}
    _report("peak", axis_name, result)
    return result


def fit_flat_top_xy(x, y, axis_name="x", label="flat top"):
    """
    Fit a flat-topped peak (x sorted, finite) and return a dict like fit_peak: position
    (centre), fwhm (width between the half-height points), height (of the top above the
    background), background, method ("flat top" or "half-max"), message.
    Fallback "half-max": centre and width from the half-height points, height from the
    mean of the points in the middle half. Raises XrrSampleFailed when no peak is found.
    """
    x, y = _np.asarray(x, dtype=float), _np.asarray(y, dtype=float)
    if len(x) < XRR_FIT_MIN_POINTS:
        raise XrrSampleFailed(f"flat top fit: only {len(x)} points")
    span = x[-1] - x[0]
    step = span / (len(x) - 1)
    n_end = max(3, len(y) // 10)
    background = float(_np.median(_np.r_[y[:n_end], y[-n_end:]]))
    noise = max(_noise(y), 1e-12)
    height = y.max() - background
    half = _half_max_peak(x, y, background)
    if height < XRR_FIT_MIN_SNR * noise or half is None:
        raise XrrSampleFailed(f"flat top fit: no peak above the noise (height {height:.3g}, noise {noise:.3g})")
    centre0, width0 = half
    width0 = max(width0, 2 * step)
    middle = _np.abs(x - centre0) <= width0 / 4
    top0 = float(y[middle].mean()) if middle.any() else float(y.max())

    result = None
    message = ""
    try:
        from scipy.optimize import curve_fit
        p, cov = curve_fit(_flat_top, x, y, p0=[top0 - background, centre0, width0, 2 * step, background],
                           maxfev=10000)
        errors = _np.sqrt(_np.diag(cov)) if _np.all(_np.isfinite(cov)) else _np.full(5, _np.inf)
        fit_height, position, width, edge, fit_background = p
        width = abs(width)
        checks = [
            (fit_height > 0, "negative height"),
            (x[0] <= position - width / 2 and position + width / 2 <= x[-1], "sides outside the scan"),
            (step <= width <= span, f"width {width:.4g} outside [{step:.3g}, {span:.3g}]"),
            (_np.isfinite(errors[0]) and errors[0] < 0.1 * fit_height, "height not determined"),
        ]
        failed = [text for ok, text in checks if not ok]
        if failed:
            message = "flat top fit rejected: " + "; ".join(failed)
        else:
            result = {"position": float(position), "position_error": float(errors[1]),
                      "fwhm": float(width), "height": float(fit_height),
                      "background": float(fit_background), "method": "flat top", "message": ""}
    except Exception as e:
        message = f"flat top fit failed: {e}"
    if result is None:
        result = {"position": float(centre0), "position_error": None, "fwhm": float(width0),
                  "height": top0 - background, "background": background, "method": "half-max",
                  "message": message}
    _report(label, axis_name, result)
    return result


def fit_edge(axis, counter, direction, scan=None, plot=True, label="edge fit"):
    """
    Fit an edge in the last scan (or `scan`) with an error-function step on a constant.
    direction: "up" if the intensity rises with the axis, "down" if it falls.
    Returns a dict like fit_peak (fwhm: width of the edge). Raises XrrSampleFailed when no
    clear edge is found.
    """
    if direction not in ("up", "down"):
        raise ValueError('direction must be "up" or "down"')
    scan = _last_scan() if scan is None else scan
    x, y, y_name = _scan_xy(axis, counter, scan)
    if len(x) < XRR_FIT_MIN_POINTS:
        raise XrrSampleFailed(f"edge fit: only {len(x)} points")
    span = x[-1] - x[0]
    step = span / (len(x) - 1)
    n_end = max(3, len(y) // 10)
    low_side, high_side = float(_np.median(y[:n_end])), float(_np.median(y[-n_end:]))
    contrast = high_side - low_side if direction == "up" else low_side - high_side
    noise = max(_noise(y), 1.0)
    if contrast < XRR_FIT_MIN_SNR * noise:
        raise XrrSampleFailed(f"edge fit: no clear {direction} edge (contrast {contrast:.3g}, "
                              f"noise {noise:.3g})")

    # model-free estimate: half-level crossing, smoothed over 5 points
    smooth = y.copy()
    if len(y) >= 5:
        smooth[2:-2] = _np.convolve(y, _np.ones(5) / 5, mode="valid")
    level = (low_side + high_side) / 2
    sign = 1 if direction == "up" else -1
    crossings = _np.where(_np.diff(_np.sign(sign * (smooth - level))) > 0)[0]
    half = None
    if len(crossings):
        i = crossings[0]
        x0, x1, y0, y1 = x[i], x[i + 1], smooth[i], smooth[i + 1]
        half = x0 if y1 == y0 else x0 + (level - y0) * (x1 - x0) / (y1 - y0)

    result = None
    message = ""
    try:
        from scipy.optimize import curve_fit
        p, cov = curve_fit(_edge, x, y,
                           p0=[high_side - low_side, half if half is not None else x[len(x) // 2],
                               5 * step, low_side],
                           sigma=_weights(y), maxfev=5000)
        errors = _np.sqrt(_np.diag(cov)) if _np.all(_np.isfinite(cov)) else _np.full(4, _np.inf)
        fit_height, position, fwhm, fit_background = p
        fwhm = abs(fwhm)
        checks = [
            (sign * fit_height > 0, "edge in the wrong direction"),
            (x[0] <= position <= x[-1], f"position {position:.4f} outside the scan"),
            (fwhm <= span, f"width {fwhm:.4g} larger than the scan"),
            (_np.isfinite(errors[1]) and errors[1] < max(fwhm, step), "position not determined"),
        ]
        failed = [text for ok, text in checks if not ok]
        if failed:
            message = "edge fit rejected: " + "; ".join(failed)
        else:
            result = {"position": float(position), "position_error": float(errors[1]),
                      "fwhm": float(fwhm), "height": float(fit_height),
                      "background": float(fit_background), "method": "erf", "message": ""}
            if plot:
                _plot_fit(label, y_name, _edge(x, *p))
    except Exception as e:
        message = f"edge fit failed: {e}"

    if result is None:
        if half is None:
            raise XrrSampleFailed(f"edge fit: {message}; no half-level crossing either")
        result = {"position": float(half), "position_error": None, "fwhm": float("nan"),
                  "height": float(sign * contrast), "background": low_side,
                  "method": "half-max", "message": message}
    _report("edge", axis, result)
    return result
