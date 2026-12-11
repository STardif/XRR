"""
Column height check: compare the height of each loader's column of samples, measured with
two vzpi scans in the direct beam (one at each end of the column), with the sum of the
thicknesses in its sheet.

    stacks = {1: "/path/FR_20261211.xlsx:SiSi", 2: "/path/FR_20261211.xlsx:SipSiC"}
    check_column_height(stacks)                          # every mounted loader
    check_column_height(stacks, loaders=[2])             # some loaders
    check_column_height("/path/mounting.yml")
    check_column_height(stacks, "/path/loaders.yaml")    # with another loader file

stacks, loader file: the same as for run_sheet (default loader file, else the km table). The scans are made at the centre of the shortest
sample of the column, so that the beam crosses every sample.

Geometry (motor coordinates, sign-agnostic): slot 1's interface is at the loader's vzpi,
the next slots follow in the direction vzpi_direction. The column then spans
    end A (slot 1 side)  = vzpi_slot1 - direction * thickness_slot1 / 2
    end B (last slot)    = end A + direction * sum of the thicknesses
At each end, vzpi is scanned over +/- margin with bg1 at 0: the beam is blocked inside the
column and passes outside it. The end is where the intensity crosses half way between the
blocked and the free levels. The bottom of the column (74.7) is close to the end of the vzpi
travel (75; software limit 75.2 after refcage): a window that would pass a limit of vzpi (vzpi.limits) is
shifted inside it, XRR_COLUMN_LIMIT_GAP_MM away, keeping its width.

Scans follow the convention of the alignment functions:
    fast=True   continuous scan (fdscan), attenuators in manual mode, raw counter det
                (the automatic attenuators inhibit counting while a filter moves, which
                does not work while the motor moves continuously)
    fast=False  step scan (dscan, 0.3-0.7 s motor overhead per point), automatic
                attenuators, dead-time corrected counter detc

Each sheet must list the whole column (every slot from 1 to the top sample).
"""

import numpy as _np


XRR_COLUMN_TOLERANCE_MM = 0.1   # |measured - expected height| above which a column is flagged
XRR_COLUMN_LIMIT_GAP_MM = 0.02  # closest approach of a column scan to a vzpi limit


# _last_scan and _scan_values: see fitting.py


def _find_column_end(z, y, outside_sign, min_contrast=0.5):
    """
    Position where the intensity crosses half way between its low (beam blocked) and high
    (beam free) levels. outside_sign: +1 if the free beam (outside the column) is on the
    high vzpi side of the end, -1 if on the low side.
    Returns (position, contrast) or raises XrrSampleFailed if no clear end is found.
    """
    order = _np.argsort(z)
    z, y = z[order], y[order]
    if len(y) >= 5:
        y = _np.convolve(y, _np.ones(5) / 5, mode="same")  # light smoothing against noise
        z, y = z[2:-2], y[2:-2]
    low, high = _np.percentile(y, 5), _np.percentile(y, 95)
    contrast = (high - low) / high if high > 0 else 0.0
    if contrast < min_contrast:
        raise XrrSampleFailed(f"no column end in the scan (contrast {contrast:.2f}): "
                              f"widen the margin or check the estimate")
    half = (low + high) / 2
    above = y > half
    crossings = _np.nonzero(above[1:] != above[:-1])[0]
    # several crossings (noise): keep the one with the steepest local change
    best = max(crossings, key=lambda i: abs(y[min(i + 3, len(y) - 1)] - y[max(i - 2, 0)]))
    z0, z1, y0, y1 = z[best], z[best + 1], y[best], y[best + 1]
    position = z0 + (half - y0) * (z1 - z0) / (y1 - y0)
    # the free beam must be on the outside of the column
    outside = y[(z - position) * outside_sign > 0]
    inside = y[(z - position) * outside_sign < 0]
    if len(outside) == 0 or len(inside) == 0 or outside.mean() <= inside.mean():
        raise XrrSampleFailed(f"column end at vzpi {position:.4f} has the beam blocked on the "
                              f"outside: wrong estimate or wrong vzpi_direction")
    return position, contrast


def _column_scan_window(estimate, margin, limits, gap=None):
    """
    (low, high) vzpi of the scan of a column end: estimate +/- margin, shifted inside
    limits (vzpi.limits) by at least gap, the width kept (reduced only if the travel is
    shorter than the window).
    """
    gap = XRR_COLUMN_LIMIT_GAP_MM if gap is None else gap
    lowest, highest = min(limits) + gap, max(limits) - gap
    low, high = estimate - margin, estimate + margin
    if high > highest:
        low, high = low - (high - highest), highest
    if low < lowest:
        low, high = lowest, min(high + (lowest - low), highest)
    return low, high


def _scan_column_end(estimate, outside_sign, margin, npts, ct, fast):
    low, high = _column_scan_window(estimate, margin, vzpi.limits)
    if (low, high) != (estimate - margin, estimate + margin):
        print(ORANGE(f"column end near the vzpi limits {vzpi.limits}: scanning vzpi "
                     f"{low:.3f} to {high:.3f} (estimate {estimate:.3f})"))
    centre, half_width = (low + high) / 2, (high - low) / 2
    umv(vzpi, centre)
    counter = det if fast else detc
    if fast:
        check_fast_scan_counters()
        fdscan(vzpi, -half_width, half_width, npts, ct)  # no counter argument: XRR_FAST_SCAN_MG
    else:
        dscan(vzpi, -half_width, half_width, npts, ct, counter)
    scan = _last_scan()
    z = _scan_values(scan, vzpi)
    y = _scan_values(scan, counter)
    return _find_column_end(z, y, outside_sign)


def check_column_height(stacks, loader_file=None, loaders=None, margin=0.5, npts=100, ct=0.1,
                        fast=True, manual_attenuators=14, vg4_gap=None, tolerance=None, log=None):
    """
    Measure the height of each loader's column and compare it with the sheet.

    stacks:              {loader: "file[:sheet]"} or mounting YAML file, as for run_sheet
    loader_file:         loader positions, as for run_sheet (default XRR_DEFAULT_LOADER_FILE)
    loaders:             list of loader numbers to check (default: every mounted loader)
    margin, npts, ct:    each end is scanned over vzpi estimate +/- margin (mm)
    fast:                continuous scans with det (default) or step scans with detc
    manual_attenuators:  fixed attenuation for the direct beam in fast mode (as align_vypi)
    vg4_gap:             vg4 opening during the scans, default XRR_VG4_FINE_MM (as
                         transmission_direct_beam)
    tolerance:           mm, default XRR_COLUMN_TOLERANCE_MM
    log:                 optional CSV file for the results
    Returns a list of dicts, one per loader. Moves nothing back afterwards.
    """
    tolerance = XRR_COLUMN_TOLERANCE_MM if tolerance is None else tolerance
    vg4_gap = XRR_VG4_FINE_MM if vg4_gap is None else vg4_gap
    samples, sources, _ = read_stacks(stacks)
    check_samples(samples, session=False)  # as run_sheet (slots 1..N, no gap)
    if fast:
        check_fast_scan_counters()  # before anything moves
    tables, direction = loader_table(samples, loader_file)
    mounted = sorted(sources)
    loaders = mounted if loaders is None else list(loaders)
    unknown = [l for l in loaders if l not in mounted]
    if unknown:
        raise ValueError(f"loader(s) {unknown} not mounted (mounted: {mounted})")

    results = []
    for loader in loaders:
        column = sorted((s for s in samples if s.loader == loader), key=lambda s: s.slot)
        table = tables[loader]
        shortest = min(column, key=lambda s: s.length_mm)
        scan_vxpi = sample_vxpi(shortest, tables)
        expected = sum(s.thickness_mm for s in column)
        end_a_est = table["vzpi"] - direction * column[0].thickness_mm / 2
        end_b_est = end_a_est + direction * expected
        result = {"loader": loader, "source": sources[loader], "samples": len(column),
                  "expected_mm": round(expected, 4),
                  "end_a_est": round(end_a_est, 4), "end_b_est": round(end_b_est, 4),
                  "vypi": round(table["vypi"], 4), "vxpi": round(scan_vxpi, 4), "positions": table["source"]}
        print(GREEN(f"\n=== loader {loader} ({sources[loader]}): {len(column)} samples, expected height "
                    f"{expected:.3f} mm ==="))
        try:
            umv(vypi, table["vypi"], vxpi, scan_vxpi, bg1, 0)
            godb()  # leaves the attenuators in automatic mode
            if fast:
                try_to_move_filters(manual_attenuators)
            umv(vg4, vg4_gap)
            plotselect(det if fast else detc)
            xrr_plot.yscale = "linear"
            # end A: the free beam is on the side away from the column (-direction)
            end_a, contrast_a = _scan_column_end(end_a_est, -direction, margin, npts, ct, fast)
            end_b, contrast_b = _scan_column_end(end_b_est, direction, margin, npts, ct, fast)
            measured = abs(end_b - end_a)
            difference = measured - expected
            slot1_interface = end_a + direction * column[0].thickness_mm / 2
            result.update({
                "end_a": round(end_a, 4), "end_b": round(end_b, 4),
                "measured_mm": round(measured, 4), "difference_mm": round(difference, 4),
                "difference_per_sample_mm": round(difference / len(column), 4),
                "slot1_interface_vzpi": round(slot1_interface, 4),
                "slot1_offset_vs_table_mm": round(slot1_interface - table["vzpi"], 4),
                "contrast_a": round(contrast_a, 2), "contrast_b": round(contrast_b, 2),
                "status": "ok" if abs(difference) <= tolerance else "check",
            })
            colour = GREEN if result["status"] == "ok" else RED
            print(colour(f"loader {loader}: measured {measured:.3f} mm, expected {expected:.3f} mm, "
                         f"difference {difference:+.3f} mm ({difference / len(column):+.4f} mm per sample)"))
            print(CYAN(f"slot 1 interface at vzpi {slot1_interface:.4f} "
                       f"(estimate {table['vzpi']:.4f}, offset {slot1_interface - table['vzpi']:+.4f} mm)"))
        except Exception as e:
            result.update({"status": "failed", "error": f"{type(e).__name__}: {e}"})
            print(RED(f"loader {loader}: column check failed ({result['error']})"))
        finally:
            try:
                filters.auto()
            except Exception:
                pass
        results.append(result)

    print(GREEN("\nloader  samples  expected  measured  difference  slot1 offset  status"))
    for r in results:
        print(f"{r['loader']:>6}  {r['samples']:>7}  {r['expected_mm']:>8.3f}  "
              f"{r.get('measured_mm', float('nan')):>8.3f}  {r.get('difference_mm', float('nan')):>+10.3f}  "
              f"{r.get('slot1_offset_vs_table_mm', float('nan')):>+12.4f}  {r['status']}")

    if log is not None:
        import csv
        fields = list(dict.fromkeys(k for r in results for k in r))
        with open(log, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(results)
        print(GREEN(f"results written to {log}"))
    return results
