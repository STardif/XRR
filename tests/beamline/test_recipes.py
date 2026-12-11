"""
Short recipes for the beamline tests (tests/beamline/README.md). Load them after the macros:

    load_recipes("/data/bm32/inhouse/STAFF/SAM/GitHub/XRR/tests/beamline/test_recipes.py")

The measurements are the default ones (psi -0.2 to 4.2, background with bg1 + 0.05, the
same count time) in 50 intervals instead of 440: about 4 minutes per sample with the direct
beam scan, against about 30. The alignment is not shortened: it is what is being tested.
"""


def measure_short(sample_length=None, npts=50, count_time=1, direct_beam=True, direct_beam_amp=None):
    """
    measure() in npts intervals (specular and background scans), by hand:
        measure_short()                          direct beam scan, then the XRR scans
        measure_short(direct_beam_amp="fit")     direct_beam_amp measured on this sample
        measure_short(direct_beam_amp="scan")    left to the processor (point at psi = 0)
    sample_length None: XRR_DEFAULT_LENGTH_MM (4 mm).
    """
    measure(psi_start=-.2, psi_stop=4.2, npts=npts, count_time=count_time,
            sample_length=sample_length, direct_beam=direct_beam, direct_beam_amp=direct_beam_amp)


def test_measure(sample):
    """Sheet recipe: measure_short with the sample length of the sheet."""
    measure_short(sample_length=sample.length_mm)
    return {"test_npts": 50}


def test_measure_fit(sample):
    """Sheet recipe: measure_short, direct_beam_amp measured on the sample ("fit")."""
    measure_short(sample_length=sample.length_mm, direct_beam_amp="fit")
    return {"test_npts": 50, "test_direct_beam_amp": "fit"}


def test_measure_scan(sample):
    """Sheet recipe: measure_short, direct_beam_amp left to the processor ("scan")."""
    measure_short(sample_length=sample.length_mm, direct_beam_amp="scan")
    return {"test_npts": 50, "test_direct_beam_amp": "scan"}


def test_fail(sample):
    """Sheet recipe that fails on purpose: the runner logs the sample as failed and goes on."""
    raise XrrSampleFailed(f"test failure of {sample.name} (test_fail recipe)")


def test_show(sample):
    """Sheet recipe that moves nothing: prints what the runner gives the recipes and returns it
    for the run log."""
    previous = sample.previous["name"] if sample.previous else None
    print(GREEN(f"test_show {sample.name}: loader {sample.loader}, slot {sample.slot}, "
                f"{sample.thickness_mm} mm, length {sample.length_mm} mm, "
                f"first_in_loader {sample.first_in_loader}, previous {previous}, extra {sample.extra}"))
    return {"test_first_in_loader": sample.first_in_loader, "test_previous": previous}
