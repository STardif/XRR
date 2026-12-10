"""
Column height check: compare the height of each loader's column of samples, measured with
two vzpi scans in the direct beam (one at each end of the column), with the sum of the
thicknesses in its sheet.

    stacks = {1: "/path/FR_20261211.xlsx:SiSi", 2: "/path/FR_20261211.xlsx:SipSiC"}
    check_column_height(stacks)                          # every mounted loader
    check_column_height(stacks, loaders=[2])             # some loaders
    check_column_height("/path/mounting.yml")
    check_column_height(stacks, "/path/loaders.yaml")    # with measured loader positions

stacks, loader file: the same as for run_sheet (loader positions from the kinematic mounts,
optionally overridden by the loader file). The scans are made at the centre of the shortest
sample of the column, so that the beam crosses every sample.

Geometry (motor coordinates, sign-agnostic): slot 1's interface is at the loader's vzpi,
the next slots follow in the direction vzpi_direction. The column then spans
    end A (slot 1 side)  = vzpi_slot1 - direction * thickness_slot1 / 2
    end B (last slot)    = end A + direction * sum of the thicknesses
At each end, vzpi is scanned over +/- margin with bg1 at 0: the beam is blocked inside the
column and passes outside it. The end is where the intensity crosses half way between the
blocked and the free levels.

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


def _last_scan():
    """Last scan of the session (fdscan does not return its scan)."""
    from bliss import current_session
    return current_session.scans[-1]


def _scan_values(scan, item):
    """
    Values of an axis or counter in a finished scan. Several channel names are tried, then
    any channel whose name ends with the item's name (a continuous scan may name the motor
    channel after its encoder or its master).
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
            return _np.asarray(data[key], dtype=float)
        except Exception:
            pass
    if name:
        matches = [k for k in data.keys() if str(k).split(":")[-1] == name]
        if len(matches) == 1:
            return _np.asarray(data[matches[0]], dtype=float)
    raise KeyError(f"no single channel for {name or item} in the scan "
                   f"(channels: {list(data.keys())})")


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


def _scan_column_end(estimate, outside_sign, margin, npts, ct, fast):
    umv(vzpi, estimate)
    if fast:
        fdscan(vzpi, -margin, margin, npts, ct)
        counter = det
    else:
        dscan(vzpi, -margin, margin, npts, ct)
        counter = detc
    scan = _last_scan()
    z = _scan_values(scan, vzpi)
    y = _scan_values(scan, counter)
    return _find_column_end(z, y, outside_sign)


def check_column_height(stacks, loader_file=None, loaders=None, margin=0.5, npts=100, ct=0.1,
                        fast=True, manual_attenuators=14, vg4_gap=0.05, tolerance=None, log=None):
    """
    Measure the height of each loader's column and compare it with the sheet.

    stacks:              {loader: "file[:sheet]"} or mounting YAML file, as for run_sheet
    loader_file:         optional measured loader positions, as for run_sheet
    loaders:             list of loader numbers to check (default: every mounted loader)
    margin, npts, ct:    each end is scanned over vzpi estimate +/- margin (mm)
    fast:                continuous scans with det (default) or step scans with detc
    manual_attenuators:  fixed attenuation for the direct beam in fast mode (as align_vypi)
    vg4_gap:             vg4 opening during the scans (as transmission_direct_beam)
    tolerance:           mm, default XRR_COLUMN_TOLERANCE_MM
    log:                 optional CSV file for the results
    Returns a list of dicts, one per loader. Moves nothing back afterwards.
    """
    tolerance = XRR_COLUMN_TOLERANCE_MM if tolerance is None else tolerance
    samples, sources, _ = read_stacks(stacks)
    check_samples(samples)  # same checks as run_sheet (slots 1..N, no gap)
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
