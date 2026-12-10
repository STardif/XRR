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


def measure():
    open_bl()
    # measurement procedure
    plotselect(detc)
    count_time = 1
    xrr_processor.dark_current = 2000
    xrr_processor.direct_beam_amp = 64351 #44137
    xrr_processor.itime = count_time
    xrr_processor.beam_size = 0.042 # from vzpi scan
    xrr_processor.zrange = 100
    xrr_processor.qmax = 1.
    xrr_processor.peak_distance = 60
    #xrr_scan_ewoks2(psi_start = -.2, psi_stop = 4, npts = 420, count_time = 1, 
    #                bg_psi_start = -.2, bg_psi_stop = 4, bg_npts = 420, bg_offset = 0.05, bg_count_time = 1)
    xrr_scan_ewoks2(psi_start = -.2, psi_stop = 4.2, npts = 440, count_time = count_time, 
                    bg_psi_start = -.2, bg_psi_stop = 4.2, bg_npts = 440, bg_offset = 0.05, bg_count_time = count_time)


def measureAM():
    open_bl()
    # measurement procedure
    xrr_processor.sample_length = 4
    xrr_processor.dark_current = 2000
    xrr_processor.direct_beam_amp = 44137
    xrr_scan_ewoks2(psi_start = -.2, psi_stop = 4, npts = 2100, count_time = 0.5, 
                    bg_psi_start = .5, bg_psi_stop = 4, bg_npts = 100, bg_offset = -0.05, bg_count_time = 0.5)
