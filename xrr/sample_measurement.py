"""Sample measurement: specular + background XRR scans and online processing."""


def xrr_scan_ewoks2(psi_start, psi_stop, npts, count_time, 
                    bg_psi_start, bg_psi_stop, bg_npts, bg_offset, bg_count_time, *counter_args):
    xrr_plot.yscale = "log"

    from esrf_ontologies import technique
    technique_metadata = technique.get_technique_metadata("XRR")

    # For ICAT:
    technique_metadata.fill_dataset_metadata(current_session.scan_saving.dataset)

    # For HDF5:
    scan_info = technique_metadata.get_scan_info()

    #Acq scan
    scan = a2scan(psi, psi_start, psi_stop, bg1, psi_start/2, psi_stop/2, npts, count_time, *counter_args, scan_info=scan_info)
    xrr_processor.scan_nb = int(scan.scan_number)

    #Background scan
    background = a2scan(psi, bg_psi_start, bg_psi_stop, bg1, bg_psi_start/2+bg_offset, bg_psi_stop/2+bg_offset, bg_npts, bg_count_time, *counter_args, scan_info=scan_info)
    xrr_processor.bg_scan_nb = int(background.scan_number)

    xrr_processor.run_processing(scan, background)


def measure(psi_start=-.2, psi_stop=4.2, npts=440, count_time=1,
            bg_psi_start=None, bg_psi_stop=None, bg_npts=None, bg_offset=.05, bg_count_time=None,
            sample_length=4, direct_beam_amp=64351, dark_current=2000, beam_size=.042,
            zrange=100, qmax=1., peak_distance=60, direct_beam=False, open_beamline=True):
    """
    XRR measurement: specular scan (psi, bg1 = psi/2), background scan with bg1 offset by
    bg_offset, then online processing. The defaults reproduce the previous measure().

    Background scan: bg_psi_start, bg_psi_stop, bg_npts and bg_count_time default to the
    specular scan values.
    Every xrr_processor parameter is set here, so nothing is inherited from a previous
    measurement: sample_length (mm), direct_beam_amp, dark_current, beam_size (mm, from the
    vzpi scan), zrange, qmax, peak_distance; itime is the count time.
    direct_beam: run transmission_direct_beam() before the XRR scans.
    """
    bg_psi_start = psi_start if bg_psi_start is None else bg_psi_start
    bg_psi_stop = psi_stop if bg_psi_stop is None else bg_psi_stop
    bg_npts = npts if bg_npts is None else bg_npts
    bg_count_time = count_time if bg_count_time is None else bg_count_time

    if open_beamline:
        open_bl()
    if direct_beam:
        transmission_direct_beam()
    plotselect(detc)
    xrr_processor.sample_length = sample_length
    xrr_processor.direct_beam_amp = direct_beam_amp
    xrr_processor.dark_current = dark_current
    xrr_processor.itime = count_time
    xrr_processor.beam_size = beam_size
    xrr_processor.zrange = zrange
    xrr_processor.qmax = qmax
    xrr_processor.peak_distance = peak_distance
    xrr_scan_ewoks2(psi_start=psi_start, psi_stop=psi_stop, npts=npts, count_time=count_time,
                    bg_psi_start=bg_psi_start, bg_psi_stop=bg_psi_stop, bg_npts=bg_npts,
                    bg_offset=bg_offset, bg_count_time=bg_count_time)


def measureAM():
    """AM samples: finer, shorter specular scan; short background scan below the sample."""
    measure(psi_stop=4, npts=2100, count_time=.5,
            bg_psi_start=.5, bg_psi_stop=4, bg_npts=100, bg_offset=-.05,
            direct_beam_amp=44137)
