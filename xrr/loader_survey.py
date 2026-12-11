"""
Loader survey: find the vypi position of every mounted loader with one vypi scan in the
direct beam, to be written once to the loader file.

    result = survey_loaders()                    # scan, print the blocked zones per km
    set_loader_vypi(result["suggested"])         # write the suggested vypi to the loader file
    set_loader_vypi({3: 84.1, 4: 114.2})         # or values chosen by hand from the plot

With bg1 at 0, the beam is blocked wherever a loader's column is in its path. The scan goes
across the whole vypi range (XRR_SURVEY_VYPI_RANGE), at a height inside the columns (just
above the bottom). The step (0.1 mm) is well below the horizontal beam size (0.5-0.7 mm). Each blocked zone is matched to the km whose expected vypi (loader file, else km
table) falls inside it. When loaders overlap as seen by the beam (many loaders mounted),
blocked zones merge: the survey then reports the zone and suggests nothing for those km;
choose the position from the plot.

Scans follow the convention of the alignment functions (see column_check):
    fast=True   continuous scan (fdscan), attenuators in manual mode, raw counter det
    fast=False  step scan (dscan), automatic attenuators, dead-time corrected counter detc
"""

import numpy as _np


XRR_SURVEY_VYPI_RANGE = (0.0, 200.0)   # user vypi scanned (whole range, within the limits)
XRR_SURVEY_STEP_MM = 0.1               # horizontal beam size is 0.5-0.7 mm


def _blocked_zones(y_positions, y, min_contrast=0.5):
    """
    Zones where the intensity is below half way between its blocked and free levels.
    Returns ([(start, end)], contrast), positions sorted.
    """
    order = _np.argsort(y_positions)
    z, v = y_positions[order], y[order]
    if len(v) >= 5:
        v = _np.convolve(v, _np.ones(5) / 5, mode="same")
        z, v = z[2:-2], v[2:-2]
    low, high = _np.percentile(v, 5), _np.percentile(v, 95)
    contrast = (high - low) / high if high > 0 else 0.0
    if contrast < min_contrast:
        return [], contrast
    blocked = v < (low + high) / 2
    zones = []
    start = None
    for i, b in enumerate(blocked):
        if b and start is None:
            start = z[i]
        if not b and start is not None:
            zones.append((start, z[i - 1]))
            start = None
    if start is not None:
        zones.append((start, z[-1]))
    return zones, contrast


def survey_loaders(loader_file=None, kms=None, vzpi_position=None, step=None, ct=0.1, fast=True,
                   manual_attenuators=14, vg4_gap=None, vypi_range=None, log=None):
    """
    Scan vypi across the loaders in the direct beam and report the blocked zone of each km.

    loader_file:         expected positions (default XRR_DEFAULT_LOADER_FILE, else km table)
    kms:                 km numbers expected to be mounted (default: all 13)
    vzpi_position:       scan height (user), default 0.5 mm into the columns from the bottom
    step, ct:            vypi step (mm, default XRR_SURVEY_STEP_MM) and count time per point
    fast:                continuous scan with det (default) or step scan with detc
    manual_attenuators:  fixed attenuation for the direct beam in fast mode (as align_vypi)
    vg4_gap:             vg4 opening during the scan, default XRR_VG4_FINE_MM
    vypi_range:          (start, end) user vypi scanned, default XRR_SURVEY_VYPI_RANGE
    log:                 optional CSV file with the scan (vypi, intensity)
    Returns {"zones": [(start, end)], "per_km": {km: {...}}, "suggested": {km: vypi}}.
    Moves vypi, vzpi and bg1; moves nothing back.
    """
    kms = list(XRR_KM_NUMBERS) if kms is None else list(kms)
    step = XRR_SURVEY_STEP_MM if step is None else step
    vg4_gap = XRR_VG4_FINE_MM if vg4_gap is None else vg4_gap
    vypi_range = XRR_SURVEY_VYPI_RANGE if vypi_range is None else vypi_range
    loader_file = XRR_DEFAULT_LOADER_FILE if loader_file is None else loader_file
    import os
    measured, direction = read_loader_file(loader_file) if os.path.exists(loader_file) else ({}, XRR_VZPI_DIRECTION)
    expected = {km: dict(km_default_position(km), **measured.get(km, {})) for km in kms}

    if vzpi_position is None:
        bottoms = [e["vzpi"] for e in expected.values()]
        vzpi_position = _np.mean(bottoms) + direction * 0.5
    first, last = min(vypi_range), max(vypi_range)
    low_limit, high_limit = sorted(vypi.limits)  # reversed for sign -1 when set in dial units
    first, last = max(first, low_limit), min(last, high_limit)
    centre, half = (first + last) / 2, (last - first) / 2
    npts = int(round((last - first) / step))
    print(GREEN(f"survey: vypi {first:.2f} to {last:.2f} ({npts} points), vzpi {vzpi_position:.3f}"))
    if fast:
        check_fast_scan_counters()  # before anything moves

    try:
        umv(bg1, 0, vzpi, vzpi_position, vypi, centre)
        godb()  # leaves the attenuators in automatic mode
        if fast:
            try_to_move_filters(manual_attenuators)
        umv(vg4, vg4_gap)
        counter = det if fast else detc
        plotselect(counter)
        xrr_plot.yscale = "linear"
        if fast:
            fdscan(vypi, -half, half, npts, ct)  # no counter argument: XRR_FAST_SCAN_MG
        else:
            dscan(vypi, -half, half, npts, ct, counter)
        scan = _last_scan()
        y_positions = _scan_values(scan, vypi)
        intensity = _scan_values(scan, counter)
    finally:
        try:
            filters.auto()
        except Exception:
            pass

    if log is not None:
        import csv
        with open(log, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["vypi", "intensity"])
            writer.writerows(zip(y_positions, intensity))

    zones, contrast = _blocked_zones(_np.asarray(y_positions), _np.asarray(intensity))
    if not zones:
        print(RED(f"no blocked zone found (contrast {contrast:.2f}): check vzpi and the beam"))
    per_km, suggested = {}, {}
    for km in kms:
        e = expected[km]["vypi"]
        inside = [zone for zone in zones if zone[0] <= e <= zone[1]]
        entry = {"expected": round(e, 4)}
        if inside:
            start, end = inside[0]
            sharing = [k for k in kms if start <= expected[k]["vypi"] <= end]
            entry.update({"zone": (round(start, 4), round(end, 4)), "width": round(end - start, 4),
                          "centre": round((start + end) / 2, 4), "shared_with": [k for k in sharing if k != km]})
            if len(sharing) == 1:
                suggested[km] = entry["centre"]
        per_km[km] = entry

    print(GREEN(f"\nblocked zones: {len(zones)} (contrast {contrast:.2f})"))
    print(f"{'km':>3}  {'expected':>9}  {'zone start':>10}  {'zone end':>9}  {'width':>6}  {'centre':>8}  note")
    for km in kms:
        r = per_km[km]
        if "zone" not in r:
            print(ORANGE(f"{km:>3}  {r['expected']:>9.3f}  {'':>10}  {'':>9}  {'':>6}  {'':>8}  "
                         f"no blocked zone at the expected vypi (not mounted?)"))
            continue
        note = (f"zone shared with km {r['shared_with']}: choose from the plot" if r["shared_with"]
                else f"suggested {r['centre']:.3f} ({r['centre'] - r['expected']:+.3f})")
        print(f"{km:>3}  {r['expected']:>9.3f}  {r['zone'][0]:>10.3f}  {r['zone'][1]:>9.3f}  "
              f"{r['width']:>6.3f}  {r['centre']:>8.3f}  {note}")
    unmatched = [z for z in zones if not any(z[0] <= expected[k]["vypi"] <= z[1] for k in kms)]
    for z in unmatched:
        print(ORANGE(f"blocked zone {z[0]:.3f} to {z[1]:.3f} matches no expected loader"))
    if suggested:
        print(GREEN(f"\nto write them: set_loader_vypi({suggested})"))
    return {"zones": zones, "per_km": per_km, "suggested": suggested, "vzpi": vzpi_position}
