"""
Recipes: the alignment and measurement functions named in the align and measure columns of
the sample sheets (and usable by hand).

    default_align(sample), default_measure(sample)   the defaults of the sheets
    fast_align(), alignAM(), measureAM()             shortcuts with other parameters

A function with one required argument receives the sample (XrrSample: name, loader, slot,
thickness_mm, length_mm, extra, first_in_loader, previous, ...); a function whose
arguments all have defaults is called without any. A recipe may return a dict (written in
the run log) and signals a failed sample by raising XrrSampleFailed("reason").

To write your own: copy custom_align / custom_measure (end of this file) into your own
file, uncomment, rename (e.g. align_SiSi), change the values, load the file after
xrr_macros.py with load_recipes("/path/my_recipes.py") and put the new name in the sheet.
Not with user_script_load: BLISS 2.x runs such a file with the objects of the session setup
only, so align, measure, ... would not be defined when the recipe runs (NameError).
"""


XRR_DIRECT_BEAM_AMP_AM = 44137    # measureAM; ihma802: AM_N2_0V 44-45 k, the other AM 64-87 k


# ---------------------------------------------------------------------------
# Defaults of the sample sheets (XRR_DEFAULT_ALIGN, XRR_DEFAULT_MEASURE)
# ---------------------------------------------------------------------------

def default_align(sample):
    """
    Default alignment: align() without the direct beam scan (done in default_measure), with
    vxpi aligned until it converges. After the first sample of a loader, bg1 starts from the
    previous sample (small offsets within a stack), so the coarse bg1 scan is narrower.
    """
    if sample.first_in_loader:
        return align(coarse_extent=1, coarse_npts=200, vxpi_converge=True, direct_beam=False)
    return align(coarse_extent=.5, coarse_npts=100, vxpi_converge=True, direct_beam=False)


def default_measure(sample):
    """Default measurement: direct beam scan, then measure() with the sample length from the sheet."""
    measure(sample_length=sample.length_mm, direct_beam=True)


# ---------------------------------------------------------------------------
# Shortcuts
# ---------------------------------------------------------------------------

def fast_align():
    """Shorter coarse bg1 scan, no direct beam scan."""
    return align(coarse_extent=.5, coarse_npts=100, direct_beam=False)


def alignAM():
    """
    AM samples: bg1 at 0.2, vxpi aligned twice at bg1 +/-0.3, no direct beam scan.
    Coarse bg1 scan +/-0.6 (same 0.008 step as before): the bg1 zero moved by up to 0.6 deg
    between neighbours in ihma802. vxpi at +/-0.2 was too noisy there (corrections up to 2 mm).
    """
    return align(coarse_extent=.6, coarse_npts=150, bg1_position=.2, vxpi_bg1_low=-.3, vxpi_bg1_high=.3,
                 vxpi_repeats=2, direct_beam=False)


def measureAM():
    """
    AM samples: finer, shorter specular scan; short background scan below the sample.
    direct_beam_amp XRR_DIRECT_BEAM_AMP_AM (44137) matches only AM_N2_0V in ihma802.
    """
    measure(psi_stop=4, npts=2100, count_time=.5,
            bg_psi_start=.5, bg_psi_stop=4, bg_npts=100, bg_offset=-.05,
            direct_beam_amp=XRR_DIRECT_BEAM_AMP_AM)


# ---------------------------------------------------------------------------
# Loading your own recipes
# ---------------------------------------------------------------------------

_MISSING = object()


def load_recipes(path):
    """
    Load a file of your own recipes: load_recipes("/data/visitor/xx0000/bm32/my_recipes.py").

    The file is run in a copy of the name space of these macros, so its functions can call
    align, measure, align_vzpi_fine, ... and the session objects, without any import. Its
    public names are then copied into the session, where run_sheet finds them by name.
    A file loaded with user_script_load cannot do this: BLISS 2.x runs it with the objects of
    the session setup only (bliss.setup_globals), without these macros.
    - Names imported from bliss.setup_globals would replace macros of the same name (the
      session's align_vxpi, go, ...): the XRR versions are kept.
    - An XRR_* constant assigned in the file applies to the file's functions only;
      xrr_set changes it for the macros.
    - Load the file again after reloading xrr_macros.py (its functions keep the old macros).
    Returns the names copied into the session.
    """
    import os
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    name = os.path.basename(path)
    xrr = globals()
    namespace = {k: v for k, v in xrr.items() if not k.startswith("__")}
    namespace.update(__name__=os.path.splitext(name)[0], __file__=path)
    with open(path) as f:
        exec(compile(f.read(), path, "exec"), namespace)

    try:
        import bliss.setup_globals as _setup
        setup = vars(_setup)
    except Exception:
        setup = {}
    kept = [k for k, v in namespace.items()
            if k in xrr and v is not xrr[k] and setup.get(k, _MISSING) is v]
    for k in kept:
        namespace[k] = xrr[k]
    if kept:
        print(ORANGE(f"{name}: kept the XRR versions of {kept} (imported from the session setup)"))

    changed = [k for k, v in namespace.items()
               if not k.startswith("_") and xrr.get(k, _MISSING) is not v]
    constants = [k for k in changed if k.startswith("XRR_")]
    if constants:
        print(ORANGE(f"{name}: {constants} apply to the functions of this file only; "
                     f"use xrr_set to change them for the macros"))
    env = _session_env()
    exported = [k for k in changed if k not in constants]
    for k in exported:
        if k in xrr:
            print(ORANGE(f"{name}: {k} replaces the XRR {k} in the session (the macros keep theirs)"))
        env[k] = namespace[k]
    print(GREEN(f"loaded {path}: {', '.join(sorted(exported)) or 'nothing new'}"))
    return sorted(exported)


# ---------------------------------------------------------------------------
# Templates: every parameter written out. The values are those of default_align and
# default_measure. Copy into your own file, uncomment, rename and edit.
#   fast=True:  continuous scans (fdscan), manual attenuators (manual_attenuators), det;
#               bg1 and vzpi scans: if the detector switches off (0 counts), it is restarted
#               (restartNaI) and the scan repeated with 2 more attenuators
#   fast=False: step scans (dscan), automatic attenuators, detc
# Angles in degrees, distances in mm, counting times in s per point, npts = intervals.
# ---------------------------------------------------------------------------

# def custom_align(sample):
#     fast = True
#     open_bl()
#     # 1. coarse bg1, vg4 open (XRR_VG4_COARSE_MM): Gaussian fit of the bg1 scan
#     #    (fit_peak), then bg1 user is set to bg1_position at the peak
#     align_bg1_coarse(bg1_position=.1,
#                      extent=1 if sample.first_in_loader else .5,   # scan +/- extent
#                      npts=200 if sample.first_in_loader else 100,
#                      ct=.2, fast=fast, manual_attenuators=0)
#     # 2. height: vzpi scan at bg1 = bg1_position, Gaussian fit (fit_peak), vzpi moved there
#     align_vzpi_fine(bg1_position=.3, extent=.3, npts=100, ct=.1,
#                     fast=fast, manual_attenuators=2)
#     # 3. fine bg1 (always a step scan with detc)
#     align_bg1_fine(bg1_position=.3, extent=.05, npts=50, ct=.2)
#     # 4. vxpi: vzpi scans at bg1_low and bg1_high (may be on the same side of 0),
#     #    vxpi corrected by delta vzpi / (tan bg1_high - tan bg1_low), vzpi to the height
#     #    extrapolated to bg1 = 0, bg1 to 0; repeated until the correction
#     #    is below tolerance, at most max_tries times (else XrrSampleFailed).
#     #    For a fixed number of passes instead: for i in range(2): align_vxpi(...same...)
#     vxpi_tries, vxpi_offset = align_vxpi_converge(
#         tolerance=.25, max_tries=3,
#         bg1_low=-.3, bg1_high=.3, ct_low=.2, ct_high=.2, extent=.075, npts=150,
#         fast=fast, manual_attenuators_low=4, manual_attenuators_high=4)
#     # 5. fine bg1 again
#     align_bg1_fine(bg1_position=.3, extent=.05, npts=50, ct=.2)
#     # 6. optional: direct beam through the sample (default_measure does it before measuring)
#     # transmission_direct_beam(count_time=1)
#     # 7. optional: centre vypi on the loader edges
#     # align_vypi(fast=fast, manual_attenuators=14)
#     return {"vxpi_tries": vxpi_tries, "vxpi_last_offset": round(vxpi_offset, 4)}


# def custom_measure(sample):
#     measure(
#         # specular scan: psi from psi_start to psi_stop (bg1 = psi/2), npts intervals
#         psi_start=-.2, psi_stop=4.2, npts=440, count_time=1,
#         # background scan: bg1 offset by bg_offset; None = same as the specular scan
#         bg_psi_start=None, bg_psi_stop=None, bg_npts=None, bg_offset=.05, bg_count_time=None,
#         # processing (xrr_processor)
#         sample_length=sample.length_mm,   # mm, from the sheet (footprint correction)
#         direct_beam_amp=None,             # None: XRR_CALIBRATION (64351 or the last
#                                           # measure_direct_beam_amp); "fit": measured now on
#                                           # this sample; "scan": point at psi = 0; or a number
#         dark_current=None,                # mon4 counts/s; None: XRR_CALIBRATION (2000 or the
#                                           # last measure_dark_current)
#         beam_size=.042,                   # mm, vertical beam size on the sample
#         zrange=100, qmax=1., peak_distance=60,
#         # direct beam scan before the XRR scans, with the same count time
#         direct_beam=True,
#         open_beamline=True)
