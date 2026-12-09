"""Complete macros combining optics checks, sample alignment and measurement over sample series."""


def acquire_sample_series_at_delta_vypi(sampleNames, delta_vypi, vypi_label, suffix="", do_align=True, theta_offset=0):
        for iii, sampleName in enumerate(sampleNames):
            if type(suffix) == list:
                assert len(suffix) == len(sampleNames) #if suffix is a list, it must have the same length as sampleNames
                current_suffix = suffix[iii]
            else:
                current_suffix = suffix

            # monochromator check
            if do_align:
                monochromator_check()
                # mirror check
                tunemir()

            # sample alignment and measurement
            print(GREEN(f"going to {sampleName} at {vypi_label}"))
            goto_xrr_position(nanochannels_pos, sampleName)
            #from April experiment: WARNING : sample positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
            umvr(the, theta_offset)
            #print(YELLOW(f"from April experiment : not moving theta since the recorded position is already offset"))            
            umvr(vypi, delta_vypi)
            newsample(f"{sampleName.split('_center_dial')[0]}_{current_suffix}_theta_{theta_offset:+d}_{vypi_label}")
            if do_align:
                newdataset("alignment")
                align()
                #fast_align()
            newdataset("measurement")
            measure()


def test_acquire_sample_series_at_delta_vypi(sampleNames, delta_vypi, vypi_label, suffix="", do_align=True, theta_offset=0):
        for iii, sampleName in enumerate(sampleNames):
            if type(suffix) == list:
                assert len(suffix) == len(sampleNames) #if suffix is a list, it must have the same length as sampleNames
                current_suffix = suffix[iii]
            else:
                current_suffix = suffix

            # sample alignment and measurement
            print(GREEN(f"going to {sampleName} at {vypi_label}"))
            goto_xrr_position(nanochannels_pos, sampleName)
            #from April experiment: WARNING : sample positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
            umvr(the, theta_offset)
            #print(YELLOW(f"from April experiment : not moving theta since the recorded position is already offset"))            
            umvr(vypi, delta_vypi)
            umv(bg1, .1, psi, .2)
            dscan(bg1, -.1, .1, 40, .1)
            print(GREEN(f"got to {sampleName}"))


#ef AcquireLoader(sampleNames, mountNumber, sampleThickness):
def AcquireLoader(sampleNames, vxpi_start, vzpi_start):

    #umv(vxpi, 8.496, vzpi, 74.06)
    umv(vxpi, vxpi_start, vzpi, vzpi_start)
    for iii, sampleName in enumerate(sampleNames):
        if "AlN" in sampleName:
            sampleThickness = 2*.725
        else:
            sampleThickness = 2*.775

        if 0 : # sampleName.endswith("B") or sampleName == "MR01A":
        #    print(f"skipping {sampleName}")
        #    umvr(vzpi, -sampleThickness)
            pass
        else:
            print(f"Processing sample {iii+1}/{len(sampleNames)}: {sampleName}")
            newsample(sampleName)
            newdataset("alignment")
            align()
            newdataset("measurement")
            #if sampleName.startswith("AM"):
            #    direct_beam_amp = 63378
            #else :
            #    direct_beam_amp = 123414
            #if "AM_N2_0V" in sampleName:
            #    sample_length = 5
            #    direct_beam_amp = 40808
            #else:
            #    sample_length = 4
            #xrr_processor.sample_length = sample_length
            #xrr_processor.direct_beam_amp = direct_beam_amp

            measure()
            # going to the next sample position
            umvr(vzpi, -sampleThickness)


def prealign():
    # actual sample list for bottom to top is
    # "P0848","P0849","P0822","P0821","P0824","P0823","B111","B112","P0832", "P0831"
    # P0848 and P0849 are already aligned
    goto_xrr_position(nanochannels_pos, "P0823_center_dial")
    for sampleName in ["B111","B112","P0832", "P0831"]:
        umvr(vzpi, -1.45)
        newsample(f"{sampleName}_center_dial")
        newdataset("alignment")
        align()
        align_vypi()
        save_xrr_position(nanochannels_pos, f"{sampleName}_center_dial")


def check_diff():
    sampleList = ["P0848","P0849","P0822","P0821","P0824","P0823","B111","B112","P0832", "P0831"]
    sampleNamesCenter = [f"{sampleName}_center_dial" for sampleName in sampleList[:]] # P0848 and P0849 already measured at the center position
    newsample("check_diff")
    for sampleName in sampleNamesCenter:
        goto_xrr_position(nanochannels_pos, sampleName)
        umv(bg1,.1,psi,.2)
        newdataset(sampleName)
        dscan(bg1, -.1, .1, 50, .2)


def vypi_scan(vypi_start, vypi_end):
    go()
    for vypi_pos in np.arange(vypi_start, vypi_end+1, 1):
        umv(vypi, vypi_pos)
        align_bg1_fine2()
        align_vxpi2()
        align_bg1_fine2()
        align_vxpi2()
        align_bg1_fine2()
        xrr_scan_ewoks2(psi_start = -.2, psi_stop = 4, npts = 420, count_time = 1,
                        bg_psi_start = -.2, bg_psi_stop = 4, bg_npts = 420, bg_offset = 0.05, bg_count_time = 1)
        tunemir()
    shcl()


def vypi_scan_FR(vypi_start, vypi_end):
    go()
    for vypi_pos, sampleName in zip([0,          60,   120 ], 
                                    ['GG07', 'GG08', 'GG09']):
        newsample(sampleName)
        open_bl()
        newdataset("alignment")
        umv(vypi, vypi_pos)
        align_bg1_fine2()
        align_vzpi_fine2(extent = .25/2, npts = 100)
        align_vxpi2(bg1_low=-.3, bg1_high=.3, ct_low=.2, ct_high=.2, extent = .075, npts = 150)
        align_bg1_fine2()
        align_vxpi2()
        align_bg1_fine2()
        newdataset("measurement")
        xrr_scan_ewoks2(psi_start = -.2, psi_stop = 4, npts = 420, count_time = 1,
                        bg_psi_start = -.2, bg_psi_stop = 4, bg_npts = 420, bg_offset = 0.05, bg_count_time = 1)
        tunemir()
    shcl()


def insituSiSiO2():
    #temperature=[30,100,200,300,500]
    temperature=[300,500]
    for targettemp in temperature :
        four.ramprate = 60
        four.deadband = 1
        mv(four.axis,targettemp)
        loopscan(120,1,T)
        newdataset(f'alignement{targettemp}C')
        fast_align()
        newdataset(f'measurement{targettemp}C')
        measure()

        if targettemp > 50 :
            newdataset(f'alignement{targettemp}C')
            fast_align()
            newdataset(f'measurement{targettemp}C')
            measure()
