from bliss.common.utils import modify_annotations, DARKCYAN, RED, ORANGE, CYAN, BLUE, PURPLE, YELLOW, GREEN


f = flint()
p = f.get_live_plot("curve")

def display_position(motor):
    print(YELLOW(f"{motor.name} position is {motor.position:.3f}"))



def save_xrr_position(memposition_obj, position_name):
    umv(bg1, 0)
    print(GREEN(f"saving [vxpi, vypi, vzpi, bg1=0, the] positions for {position_name}"))
    memposition_obj.mpos(position_name,"xyz_bg1_the")

def goto_xrr_position(memposition_obj, position_name):
    if position_name in memposition_obj.postodict().keys():
        # repeat gpos in case motors do not reach position on first attempt
        memposition_obj.gpos(position_name)
        memposition_obj.gpos(position_name)
        memposition_obj.gpos(position_name)
        prev_bg1 = bg1.position
        bg1.position = 0
        print(GREEN(f"now at {position_name}"))
        print(YELLOW(f"bg1 has been reset from {prev_bg1} to 0"))
    else:
        print(RED(f"ERROR: position {position_name} not found in memposition {memposition_obj.name}"))
        
    

def align_bg1_fine2(bg1_position = .3):
    """
    fine tune of bg1 at .1 with 0.002 deg resolution (500 pts/deg)
    """
    print(f"Entering: align_bg1_fine2")
    p.yscale= "linear"
    umv(vg4, .05, bg1, bg1_position, psi, 2*bg1_position)
    plotselect(detc)
    dscan(bg1, -.05, .05, 50, .2)
    position = cen(detc)
    umv(bg1, position)
    bg1.position = bg1_position
    print(f"Exiting: align_bg1_fine2")
    return position


def align_bg1_coarse2(bg1_position = .1, extent = .6, npts = 200, fast = True,  manual_attenuators = 7):
    """
    coarse tune of bg1 with large slits
    """
    print(f"Entering: align_bg1_coarse2")
    p.yscale= "linear"
    umv(vg4, .6, bg1, bg1_position, psi, 2*bg1_position)
    
    if fast == True :
        try_to_move_filters(manual_attenuators)
        plotselect(det)
        fdscan(bg1, -extent, extent, npts, .2)
        position = cen(det)
        filters.auto()
    else:
        plotselect(detc)
        dscan(bg1, -extent, extent, npts, .2)
        position = cen(detc)
    umv(bg1, position)
    bg1.position = bg1_position
    print(f"Exiting: align_bg1_coarse2")
    return position




def godb():
    filters.manu()                                                                                                                                                       
    try_to_move_filters(15)                                                                                                                                                           
    umv(psi,0)                                                                                                                                                           
    filters.auto()   



def try_to_move_filters(manual_attenuators):
        filters.manu()
        # Attention: mv(fil, XX) fails randomly, so keep trying...
        sleep(1)
        tries = 0
        while tries > 5:
            try:
                mv(fil,manual_attenuators)
                break
            except Exception as e:
                print(RED(f"EXCEPTION on try {tries} : {e}"))
                sleep(1)
                tries += 1


def align_vzpi_fine2(bg1_position = .3, extent = .050, npts = 50, ct = .2, fast = True, manual_attenuators = 4):
    """
    tune vzpi with 0.002 resolution at bg1 = .1, psi = .2
    """
    print(f"Entering: align_vzpi_fine2")
    p.yscale= "linear"
    umv(vg4, 0.05)
    umv(bg1, bg1_position, psi, 2*bg1_position)
    if fast:
        try_to_move_filters(manual_attenuators)
        current_det = det
        current_scan = fdscan
    else :
        current_det = detc
        current_scan = dscan

    plotselect(current_det)
    current_scan(vzpi, -extent, extent, npts, .2)
    filters.auto()
    try: 
        height, position, FWHM, beamFWHM = fitslit_nobg(y=current_det)
    except Exception as e:
        print(e)
        position = cen(current_det)
    umv(vzpi, position)
    print(f"Exiting: align_vzpi_fine2")
    return position

def beam_size_from_vzpi_scan():
    """
    get the beam size from the FWHM of the vzpi scan at bg1 = .1, psi = .2
    """
    print(f"Entering: beam_size_from_vzpi_scan")
    p.yscale= "linear"
    umv(vg4, 0.05)
    for bg1_pos in [.1,.2,.3,.4,.5,.6,.7,.8,.9,1.]:
        newdataset(f"run3_bg1_{bg1_pos:.1f}") 
        filters.auto()
        umv(bg1, bg1_pos, psi, 2*bg1_pos)
        manual_attenuators = fil.position
        filters.manu()
        try_to_move_filters(manual_attenuators)
        current_det = det
        current_scan = fdscan
        
        plotselect(current_det)
        current_scan(vzpi, -.1, .1, 100, .2)
        filters.auto()
        try: 
            height, position, FWHM, beamFWHM = fitslit_nobg(y=current_det)
            print(CYAN(f"beam size from vzpi scan is {beamFWHM:.4f}"))
        except Exception as e:
            print(e)
            beamFWHM = None
        print(f"Exiting: beam_size_from_vzpi_scan")
    return beamFWHM


def align_vxpi2(bg1_low=-.3, bg1_high=.3, ct_low=.2, ct_high=.2, extent = .075, npts = 150, fast = True, 
                manual_attenuators_low = 4, manual_attenuators_high = 4):
    """
    tune vxpi (position along the beam) to get the center of rotation at the enter of the sample
    """
    print(f"Entering: align_vxpi2")
    p.yscale= "linear"
    umv(vg4, 0.05)
    # low angle
    vzpi_low = align_vzpi_fine2(bg1_position = bg1_low, extent = extent, npts = npts, ct = ct_low, fast = fast, manual_attenuators = manual_attenuators_low)
    # high angle
    vzpi_high = align_vzpi_fine2(bg1_position = bg1_high, extent = extent, npts = npts, ct = ct_high, fast = fast, manual_attenuators = manual_attenuators_high)
    # vxpi offset
    delta_vzpi = vzpi_high-vzpi_low
    vxpi_offset = (delta_vzpi)/np.deg2rad(bg1_high-bg1_low)
    print(CYAN(f"delta vzpi = {delta_vzpi:.4f} ; vxpi_offset = {vxpi_offset:.3f}"))
    umvr(vxpi,vxpi_offset)
    print(f"Exiting: align_vxpi2")
    return delta_vzpi, vxpi_offset 


def align_vypi(fast = True, manual_attenuators=14):
    umv(bg1,0)
    godb()
    if fast == True:
        try_to_move_filters(manual_attenuators)
        plotselect(det)
        fdscan(vypi, -13, -7, 120,.1)
        try: 
            height, vypi1, FWHM = fitstepdown(y=det)
        except Exception as e:
            # if the fit has failed
            print(e)
            vypi1 = cen(det)
        fdscan(vypi, 7, 13, 120,.1)
        try: 
            height, vypi2, FWHM = fitstepup(y=det)
        except Exception as e:
            # if the fit has failed
            print(e)
            vypi2 = cen(det)
        filters.auto()

    else :
        plotselect(detc)
        dscan(vypi, -13, -7, 120, .1)
        try: 
            height, vypi1, FWHM, beamFWHM = fitstepdown(y=detc)
        except Exception as e:
            # if the fit has failed
            print(e)
            vypi1 = cen(detc)
        dscan(vypi, 7, 13, 120, .1)
        try: 
            height, vypi2, FWHM, beamFWHM = fitstepup(y=detc)
        except Exception as e:
            # if the fit has failed
            print(e)
            vypi2 = cen(detc)
            
    center = (vypi2+vypi1)/2
    width = (vypi2-vypi1)
    if abs(width-20) > 2 :
        print(RED("ERROR the width is too different from the expected one"))
        elog_print("ERROR the width is too different from the expected one, using estimated vypi position")
        center = vypi.position
    print(CYAN(f"center is at vypi {center:.3f}, width is {width:.3f}"))
    umv(vypi, center)
    return center, width
     



def tunemir():
    p.yscale= "linear"
    plotselect(mon4)
    dscan(ma2,-.01, .01, 50, .2, mon4, detc)
    print(CYAN(f"correcting ma2 by {cen(mon4)-ma2.position:.4f}"))
    goto_cen(mon4)


def vypi_scan(vypi_start, vypi_end):
    go()
    for vypi_pos in np.arange(vypi_start, vypi_end+1, 1):
        umv(vypi, vypi_pos)
        align_bg1_fine2()
        align_vxpi2()
        align_bg1_fine2()
        align_vxpi2()
        align_bg1_fine2()
        xrr_scan_ewoks(bg1,-.1,2,psi,-.2,4,420,1)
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
        xrr_scan_ewoks(bg1,-.1,2,psi,-.2,4,420,1)
        tunemir()
    shcl()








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

def transmission_direct_beam():
    plotselect(detc)
    umv(vg4,0.05)
    godb()
    umv(bg1,0)
    dscan(psi,-.02,.02,50,1)


def align():
    # alignment procedure
    open_bl()
    align_bg1_coarse2(extent = 1, npts = 200, fast=True)
    align_vzpi_fine2(bg1_position = .3, extent = .3, npts = 100, ct = .1)
    align_bg1_fine2()
    align_vxpi2()
    #align_vxpi2()
    align_bg1_fine2()
    # direct beam through sample away of interface
    # umvr(vzpi, -.725/2)
    # transmission_direct_beam()    
    # umvr(vzpi, .725/2)
    # direct beam above sample
    # umvr(vzpi, -1.5)
    # transmission_direct_beam()    
    # umvr(vzpi, 1.5)
    # direct beam at interface
    # align_vzpi_fine2(bg1_position = .3, extent = .3, npts = 100, ct = .1)
    transmission_direct_beam()    




def fast_align():
    # alignment procedure
    open_bl()
    align_bg1_coarse2(extent = .5, npts = 100, fast=True)
    align_vzpi_fine2(bg1_position = .3, extent = .3, npts = 100, ct = .1)
    align_bg1_fine2()
    #align_vxpi2()
    align_vxpi2()
    align_bg1_fine2()

def alignAM():
    # alignment procedure
    open_bl()
    align_bg1_coarse2(extent = .4, npts = 100)
    align_vzpi_fine2(bg1_position = .2, extent = .3, npts = 100, ct = .1)
    align_bg1_fine2(bg1_position = .2)
    align_vxpi2(bg1_low=-.2, bg1_high=.2)
    align_vxpi2(bg1_low=-.2, bg1_high=.2)
    align_bg1_fine2(bg1_position = .2)

def measureAM():
    open_bl()
    # measurement procedure
    xrr_processor.sample_length = 4
    xrr_processor.dark_current = 2000
    xrr_processor.direct_beam_amp = 44137
    xrr_scan_ewoks2(psi_start = -.2, psi_stop = 4, npts = 2100, count_time = 0.5, 
                    bg_psi_start = .5, bg_psi_stop = 4, bg_npts = 100, bg_offset = -0.05, bg_count_time = 0.5)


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
    #xrr_scan_ewoks2(psi_start = -.2, psi_stop = 6.2, npts = 640, count_time = count_time, 
    #                bg_psi_start = 2.2, bg_psi_stop = 6.2, bg_npts = 400, bg_offset = 0.05, bg_count_time = count_time)


def night18Feb():

    sampleNamesMR = ["MR01A", "MR01B", "MR03A", "MR03B", "MR05A", "MR05B"]
    sampleThicknessMR = 1.44
    mountNumberMR = 2
    AcquireLoader(sampleNamesMR, mountNumberMR, sampleThicknessMR)

    sampleNamesAM = ["AM_O2_Nextral_100", "AM_O2_Nextral_300", "AM_O2_Nextral_500",
                    "AM_N2_Nextral_100", "AM_N2_Nextral_300", "AM_N2_Nextral_500",
                    "AM_N2_0V_100", "AM_N2_0V_300", "AM_N2_0V_500",
                    "AM_Ar_0V_100", "AM_Ar_0V_300", "AM_Ar_0V_500"]
    sampleThicknessAM = 1.6
    mountNumberAM = 4
    AcquireLoader(sampleNamesAM, mountNumberAM, sampleThicknessAM)





def night02Jul():
    sampleNamesNB = ["SiN_Atmo_100_1","SiN_Atmo_100_2","SiN_Atmo_200_1","SiN_Atmo_200_2","SiN_Atmo_400_1","SiN_Atmo_400_2","SiN_Atmo_500_1","SiN_Atmo_500_2"
                        ,"SiN_SV_100_1","SiN_SV_100_2","SiN_SV_200_1","SiN_SV_200_2","SiN_SV_400_1","SiN_SV_400_2","SiN_SV_500_1","SiN_SV_500_2"
                        ,"SiN_O2_100_1","SiN_O2_100_2","SiN_O2_200_1","SiN_O2_200_2","SiN_O2_400_1","SiN_O2_400_2","SiN_O2_500_1","SiN_O2_500_2"
                        ,"SiN_N2_100_1","SiN_N2_100_2","SiN_N2_200_1","SiN_N2_200_2","SiN_N2_400_1","SiN_N2_400_2","SiN_N2_500_1","SiN_N2_500_2"
                        ,"AlN_sym_100_1","AlN_sym_100_2","AlN_300_1","AlN_300_2","AlN_500_1","AlN_500_1"]
    
    AcquireLoader(sampleNamesNB)


def night03Jul():
    sampleNamesNB = ["SiN_N2_400_2", "SiN_N2_500_1","SiN_N2_500_2","AlN_sym_100_1","AlN_sym_100_2","AlN_300_1","AlN_300_2","AlN_500_1","AlN_500_1"]
    
    AcquireLoader(sampleNamesNB, vxpi_start = 8.3777, vzpi_start = 28.98)

    # shift a bit vypi 
    umv(vypi,88)
    sampleNamesNB = ["SiN_Atmo_100_1","SiN_Atmo_100_2","SiN_Atmo_200_1","SiN_Atmo_200_2","SiN_Atmo_400_1","SiN_Atmo_400_2","SiN_Atmo_500_1","SiN_Atmo_500_2"
                        ,"SiN_SV_100_1","SiN_SV_100_2","SiN_SV_200_1","SiN_SV_200_2","SiN_SV_400_1","SiN_SV_400_2","SiN_SV_500_1","SiN_SV_500_2"
                        ,"SiN_O2_100_1","SiN_O2_100_2","SiN_O2_200_1","SiN_O2_200_2","SiN_O2_400_1","SiN_O2_400_2","SiN_O2_500_1","SiN_O2_500_2"
                        ,"SiN_N2_100_1","SiN_N2_100_2","SiN_N2_200_1","SiN_N2_200_2","SiN_N2_400_1","SiN_N2_400_2","SiN_N2_500_1","SiN_N2_500_2"
                        ,"AlN_sym_100_1","AlN_sym_100_2","AlN_300_1","AlN_300_2","AlN_500_1","AlN_500_1"]
    sampleNamesNB_shifted = [s+"_shifted" for s in sampleNamesNB]
    
    AcquireLoader(sampleNamesNB_shifted, vxpi_start = 8.496, vzpi_start = 74.06)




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


def monochromator_check():
    # simple scan, no centering afterwards, the feedback should take care of it
    feedbackoff()
    dscan(x2p,-1,1,40,0.1,monopt1,mag)
    feedbackon()
    for iii in np.arange(20, 0, -1):
        print(ORANGE(f"checking mono, sleeping {iii}s for stabilisation...   "), end="\r")
        sleep(1)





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




def night01Apr():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85
    sampleList = ["P0848","P0849","P0822","P0821","P0824","P0823","B111","B112","P0832", "P0831"]
    
    sampleNamesCenter = [f"{sampleName}_center_dial" for sampleName in sampleList[2:]] # P0848 and P0849 already measured at the center position
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=0, vypi_label="center")
    
    sampleNamesLeft = [f"{sampleName}_center_dial" for sampleName in sampleList]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesLeft, delta_vypi=-5, vypi_label="left")

    sampleNamesRight = [f"{sampleName}_center_dial" for sampleName in sampleList]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesRight, delta_vypi=5, vypi_label="right")



def night02Apr():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85
    sampleList = ["NC009B_D2O_center_dial","P0849_D2O_center_dial","P0848_D2O_center_dial","P0822_D2O_center_dial", "NC009A_D2O_center_dial"]
    
    # run 1
    #acquire_sample_series_at_delta_vypi(sampleNames=sampleList[1:], delta_vypi=0, vypi_label="1_center")
    
    #acquire_sample_series_at_delta_vypi(sampleNames=sampleList, delta_vypi=-5, vypi_label="1_left")

    #acquire_sample_series_at_delta_vypi(sampleNames=sampleList, delta_vypi=5, vypi_label="1_right")

    # run 2
    #acquire_sample_series_at_delta_vypi(sampleNames=sampleList, delta_vypi=0, vypi_label="2_center")
    
    #acquire_sample_series_at_delta_vypi(sampleNames=sampleList[-1:], delta_vypi=-5, vypi_label="2_left")

    acquire_sample_series_at_delta_vypi(sampleNames=sampleList[1:], delta_vypi=5, vypi_label="2_right")
    
    # run 2
    acquire_sample_series_at_delta_vypi(sampleNames=sampleList, delta_vypi=0, vypi_label="3_center")
    
    acquire_sample_series_at_delta_vypi(sampleNames=sampleList, delta_vypi=-5, vypi_label="3_left")

    acquire_sample_series_at_delta_vypi(sampleNames=sampleList, delta_vypi=5, vypi_label="3_right")


def afternoon03Apr():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85
    for the_pos in [0,  1,  2, 3, -1, -2]:
        goto_xrr_position(nanochannels_pos, "P008B_D2O_center_dial")
        umvr(the, the_pos)
        align_bg1_fine2()
        newsample(f"P008B_D2O_{the_pos:+d}mm")
        #newdataset("alignment")
        #align()
        newdataset("measurement")
        measure()


def draft():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85
    sampleList = ["NC005B_D2O_center_dial",
                  "NC006B_D2O_center_dial",
                  "NC007B_D2O_center_dial",
                  "NC008B_D2O_center_dial"
                  ]
    
    # run 1
    acquire_sample_series_at_delta_vypi(sampleNames=sampleList, delta_vypi=0, vypi_label="1_center")
    

def check_diff():
    sampleList = ["P0848","P0849","P0822","P0821","P0824","P0823","B111","B112","P0832", "P0831"]
    sampleNamesCenter = [f"{sampleName}_center_dial" for sampleName in sampleList[:]] # P0848 and P0849 already measured at the center position
    newsample("check_diff")
    for sampleName in sampleNamesCenter:
        goto_xrr_position(nanochannels_pos, sampleName)
        umv(bg1,.1,psi,.2)
        newdataset(sampleName)
        dscan(bg1, -.1, .1, 50, .2)



def night31Mar():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.9

    #NC001A_center_dial was measured with the wrong direct_beam_amplitude
    #sampleNamesCenter_A = [f"NC{nchannel:0>3d}A_center_dial" for nchannel in range(2,13)]
    #acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter_A, delta_vypi=0, vypi_label="center")

    # for the first 3 channels, we want to measure at the center position and at +/-5 mm from the center position to check them first,
    # then we will measure the remaining channels 
    sampleNamesLeft_A = [f"NC{nchannel:0>3d}A_center_dial" for nchannel in [9,8,5]] 
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesLeft_A, delta_vypi=-5, vypi_label="left")

    sampleNamesRight_A = [f"NC{nchannel:0>3d}A_center_dial" for nchannel in [9,8,5]]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesRight_A, delta_vypi=5, vypi_label="right")

    # remaining channels (NC012A at left already done on Apr. 1st morning)
    sampleNamesLeft_A = [f"NC{nchannel:0>3d}A_center_dial" for nchannel in range(1,12) if nchannel not in [5,8,9]] 
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesLeft_A, delta_vypi=-5, vypi_label="left")

    sampleNamesRight_A = [f"NC{nchannel:0>3d}A_center_dial" for nchannel in range(1,13) if nchannel not in [5,8,9]]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesRight_A, delta_vypi=5, vypi_label="right")


    sampleNamesCenter_B = [f"NC{nchannel:0>3d}B_center_dial" for nchannel in range(1,13)]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter_B, delta_vypi=0, vypi_label="center")

    sampleNamesLeft_B = [f"NC{nchannel:0>3d}B_center_dial" for nchannel in range(1,13)] 
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesLeft_B, delta_vypi=-5, vypi_label="left")

    sampleNamesRight_B = [f"NC{nchannel:0>3d}B_center_dial" for nchannel in range(1,13)]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesRight_B, delta_vypi=5, vypi_label="right")

def night31Mar_end():
    #NC001A_center_dial was measured with the wrong direct_beam_amplitude
    sampleNamesCenter_A = [f"NC{nchannel:0>3d}A_center_dial" for nchannel in range(12,13)]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter_A, delta_vypi=0, vypi_label="center")

    sampleNamesLeft_A = [f"NC{nchannel:0>3d}A_center_dial" for nchannel in range(12,13)] 
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesLeft_A, delta_vypi=-5, vypi_label="left")

    sampleNamesRight_A = [f"NC{nchannel:0>3d}A_center_dial" for nchannel in range(12,13)]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesRight_A, delta_vypi=5, vypi_label="right")

    sampleNamesCenter_B = [f"NC{nchannel:0>3d}B_center_dial" for nchannel in range(12,13)]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter_B, delta_vypi=0, vypi_label="center")

    sampleNamesLeft_B = [f"NC{nchannel:0>3d}B_center_dial" for nchannel in range(12,13)] 
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesLeft_B, delta_vypi=-5, vypi_label="left")

    sampleNamesRight_B = [f"NC{nchannel:0>3d}B_center_dial" for nchannel in range(12,13)]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesRight_B, delta_vypi=5, vypi_label="right")


def night03Apr():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85
    sampleNamesCenter = ["P0848_D2O_center_dial",
                         "P0849_D2O_center_dial",
                         "P0822_D2O_center_dial",
                         "P0839_D2O_center_dial",
                         "P0838_D2O_center_dial",
                         "P0834_D2O_center_dial",
                         "P0833_D2O_center_dial",
                         "P0819_D2O_center_dial",
                         "P0818_D2O_center_dial",
                         "NC007B_D2O_center_dial",
                         "NC006B_D2O_center_dial",
                         "NC005B_D2O_center_dial",
                         "NC009B_D2O_center_dial",
                         "NC008B_D2O_center_dial",
                      ]

    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=0, suffix="D2O", vypi_label="center", theta_offset=3)
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=-5, suffix="D2O", vypi_label="left", theta_offset=3)
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=5, suffix="D2O", vypi_label="right", theta_offset=3)



def morning04Apr():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85

    # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
    sampleNames_all = ["P0838_NdCl3_0.1M_the3_center_dial",
                       "P0849_SrCl2_1E-4M_the3_center_dial",
                       "P0848_SrSO4_1E-4M_the3_center_dial",
                       "P0818_D2O_the3_center_dial",
                       "P0839_NdCl3_0.1M_the3_center_dial",
                       "P0819_D2O_the3_center_dial",
                      ]
    

    sampleNames_loop = ["P0839_NdCl3_0.1M_the3_center_dial",
                        "P0849_SrCl2_1E-4M_the3_center_dial",
                        "P0848_SrSO4_1E-4M_the3_center_dial",
                        "P0819_D2O_the3_center_dial",
                      ]

    # first acquire the full series at the center position
    # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
    # theta movement deactivated in the acquire_sample_series_at_delta_vypi function when theta_offset is set to 3 deg, since the positions are already offset by 3 deg in theta
    iteration = 1
    suffix_all = ["NdCl3_0.1M_loop_1", "SrCl2_1E-4M_loop_1", "SrSO4_1E-4M_loop_1", "D2O_loop_1", "NdCl3_0.1M_loop_1" , "D2O_loop_1"]
    

    print(CYAN(f"Starting iteration {iteration} at the center position"))
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=0, suffix=suffix_all, vypi_label="center", theta_offset=3)
    
    # then loop:
    while True:
        # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
        # theta movement deactivated in the acquire_sample_series_at_delta_vypi function when theta_offset is set to 3 deg, since the positions are already offset by 3 deg in theta
        iteration += 1
        suffix_loop = [f"NdCl3_0.1M_loop_{iteration}", 
                       f"SrCl2_1E-4M_loop_{iteration}", 
                       f"SrSO4_1E-4M_loop_{iteration}",
                       f"D2O_loop_{iteration}", 
                       ]
        print(CYAN(f"Starting iteration {iteration} at the center position"))
        acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_loop, delta_vypi=0, suffix=suffix_loop, vypi_label="center", theta_offset=3)


def day05Apr():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85

    # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
    sampleNames_all = ["P0838_NdCl3_0.1M_the3_center_dial",
                       "P0849_SrCl2_1E-4M_the3_center_dial",
                       "P0848_SrSO4_1E-4M_the3_center_dial",
                       "P0818_D2O_the3_center_dial",
                       "P0839_NdCl3_0.1M_the3_center_dial",
                       "P0819_D2O_the3_center_dial",
                      ]
    # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
    # theta movement deactivated in the acquire_sample_series_at_delta_vypi function when theta_offset is set to 3 deg, since the positions are already offset by 3 deg in theta

    iteration = 13
    # then loop:
    while True:
        # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
        # theta movement deactivated in the acquire_sample_series_at_delta_vypi function when theta_offset is set to 3 deg, since the positions are already offset by 3 deg in theta
        iteration += 1
        suffix_all = [f"NdCl3_0.1M_loop_{iteration}", 
                       f"SrCl2_1E-4M_loop_{iteration}", 
                       f"SrSO4_1E-4M_loop_{iteration}",
                       f"D2O_loop_{iteration}", 
                       f"NdCl3_0.1M_loop_{iteration}", 
                       f"D2O_loop_{iteration}",
                       ]
        print(CYAN(f"Starting iteration {iteration} at the center position"))
        acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=0, suffix=suffix_all, vypi_label="center", theta_offset=3)
        acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=-5, suffix=suffix_all, vypi_label="left", theta_offset=3)
        acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=5, suffix=suffix_all, vypi_label="right", theta_offset=3)


def night05Apr():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85

    # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
    sampleNames_all = ["P0838_NdCl3_0.1M_the3_center_dial",
                       "P0849_SrCl2_1E-4M_the3_center_dial",
                       "P0848_SrSO4_1E-4M_the3_center_dial",
                       "P0818_D2O_the3_center_dial",
                       "P0839_NdCl3_0.1M_the3_center_dial",
                       "P0819_D2O_the3_center_dial",
                      ]
    # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
    # theta movement deactivated in the acquire_sample_series_at_delta_vypi function when theta_offset is set to 3 deg, since the positions are already offset by 3 deg in theta

    iteration = 15
    
    suffix_all = [f"NdCl3_0.1M_loop_{iteration}", 
                  f"SrCl2_1E-4M_loop_{iteration}", 
                  f"SrSO4_1E-4M_loop_{iteration}",
                  f"D2O_loop_{iteration}", 
                  f"NdCl3_0.1M_loop_{iteration}", 
                  f"D2O_loop_{iteration}",
                  ]
    print(CYAN(f"Starting iteration {iteration} at the center position"))
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=0, suffix=suffix_all, vypi_label="center", theta_offset=3)
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=-5, suffix=suffix_all, vypi_label="left", theta_offset=3)
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=5, suffix=suffix_all, vypi_label="right", theta_offset=3)
    
    # wrap up
    shcl(1)
    shcl(2)
    umv(bg1, 0, psi, 0)
    bm32endproposal()
    print("\n")
    print(YELLOW("*"*49))
    print(YELLOW("* Night of Apr. 5th finished, shutter is CLOSED *"))
    print(YELLOW("*"*49))
    print("\n")








def night30Jun():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85

    # Done after alignement 
    #sampleNamesCenter = ["P0847_center_dial",]
    #acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=0, suffix="_", vypi_label="center", theta_offset=3)
    
    #sampleNamesCenter = ["P0846_center_dial",
    #                     "P0820_center_dial",
    #                     "P0840_center_dial",
    #                     "P0826_center_dial",
    #                     "P0830_center_dial",
    #                     "P0835_center_dial",
    #                     "P0836_center_dial",
    #                  ]
    #acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=0, suffix="_", vypi_label="center", theta_offset=3)
    

    sampleNamesCenter = ["P0847_center_dial",
                         "P0846_center_dial",
                         "P0820_center_dial",
                         "P0840_center_dial",
                         "P0826_center_dial",
                         "P0830_center_dial",
                         "P0835_center_dial",
                         "P0836_center_dial",
                      ]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=-5, suffix="_", vypi_label="left", theta_offset=3)
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=5, suffix="_", vypi_label="right", theta_offset=3)


    sampleNamesCenter = ["SrSO4_1E-4M_H2O_center_dial",
                         "NdCl3_0.1M_H2O_center_dial",
                         "H2O_D17_center_dial",
                         ]
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=0, suffix="_", vypi_label="center", theta_offset=3)
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=-5, suffix="_", vypi_label="left", theta_offset=3)
    acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=5, suffix="_", vypi_label="right", theta_offset=3)




def day01Jul():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85

    # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
    sampleNames_all = ["P0840_center_dial",
                        "P0826_center_dial",
                        "P0830_center_dial",
                        "P0835_center_dial",
                        "P0836_center_dial",
                        "P0847_center_dial",
                        "P0846_center_dial",
                        "P0820_center_dial",
                        ]
    iteration = 3
    # then loop:
    while True:
        # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
        # theta movement deactivated in the acquire_sample_series_at_delta_vypi function when theta_offset is set to 3 deg, since the positions are already offset by 3 deg in theta
        iteration += 1
        suffix_all = [f"NdCl3_1.5M_loop_{iteration}", 
                      f"NdCl3_1.0M_loop_{iteration}", 
                      f"SrCl2_0.1M_loop_{iteration}", 
                      f"SrCl2_1.0M_loop_{iteration}", 
                      f"SrCl2_1.5M_loop_{iteration}",
                      f"CsCl_0.1M_loop_{iteration}", 
                      f"CsCl_1.0M_loop_{iteration}", 
                      f"CsCl_1.5M_loop_{iteration}",
                       ]
        print(CYAN(f"Starting iteration {iteration} at the center position"))
        acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=0, suffix=suffix_all, vypi_label="center", theta_offset=3)
        



def day05Jul():
    # continuing day01Jul after a few days
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85

    # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
    sampleNames_all = ["P0840_center_dial",
                        "P0826_center_dial",
                        "P0830_center_dial",
                        "P0835_center_dial",
                        "P0836_center_dial",
                        "P0847_center_dial",
                        "P0846_center_dial",
                        "P0820_center_dial",
                        ]
    iteration = 9
    # then loop:
    while True:
        # WARNING: these positions are already offset by 3 deg in theta, so we will not move theta during the acquisition
        # theta movement deactivated in the acquire_sample_series_at_delta_vypi function when theta_offset is set to 3 deg, since the positions are already offset by 3 deg in theta
        iteration += 1
        suffix_all = [f"NdCl3_1.5M_loop_{iteration}_after_3days", 
                      f"NdCl3_1.0M_loop_{iteration}_after_3days", 
                      f"SrCl2_0.1M_loop_{iteration}_after_3days", 
                      f"SrCl2_1.0M_loop_{iteration}_after_3days", 
                      f"SrCl2_1.5M_loop_{iteration}_after_3days",
                      f"CsCl_0.1M_loop_{iteration}_after_3days", 
                      f"CsCl_1.0M_loop_{iteration}_after_3days", 
                      f"CsCl_1.5M_loop_{iteration}_after_3days",
                       ]
        print(CYAN(f"Starting iteration {iteration} at the center position"))
        acquire_sample_series_at_delta_vypi(sampleNames=sampleNames_all, delta_vypi=0, suffix=suffix_all, vypi_label="center", theta_offset=3)
     



def test_night06Jun():
    umv(vg5,.15,hg5,2,vg6,.3,hg6,2)
    xrr_processor.sample_length = 4.85
    #sampleNamesCenter = ["P0848_D2O_center_dial",
    #                     "P0849_D2O_center_dial",
    #                     "P0822_D2O_center_dial",
    #                     "P0839_D2O_center_dial",
    #                     "P0838_D2O_center_dial",
    #                     "P0834_D2O_center_dial",
    #                     "P0833_D2O_center_dial",
    #                     "P0819_D2O_center_dial",
    #                     "P0818_D2O_center_dial",
    #                     "NC007B_D2O_center_dial",
    #                     "NC006B_D2O_center_dial",
    #                     "NC005B_D2O_center_dial",
    #                     "NC009B_D2O_center_dial",
    #                     "NC008B_D2O_center_dial",
    #                  ]
    sampleNamesCenter = ["H2O_D17_center_dial",
                      ]
    test_acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=0, suffix="_", vypi_label="center", theta_offset=3)
    #test_acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=-5, suffix="_", vypi_label="left", theta_offset=3)
    #test_acquire_sample_series_at_delta_vypi(sampleNames=sampleNamesCenter, delta_vypi=5, suffix="_", vypi_label="right", theta_offset=3)










def xrr_scan_ewoks2(psi_start, psi_stop, npts, count_time, 
                    bg_psi_start, bg_psi_stop, bg_npts, bg_offset, bg_count_time, *counter_args):
    p.yscale= "log"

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



def pedro_macro():
    for sampleName in ["Cr2O3","alloy","substrate"]:
        open_bl()
        pedro01.gpos(sampleName)
        pedro01.gpos(sampleName)
        pedro01.gpos(sampleName)
        newdataset(sampleName+"_pos1")
        ascan(psi,7,30,23,30, mpxcdte, mon4, mon3, machinfo)
    for sampleName in ["Cr2O3","alloy","substrate"]:
        open_bl()
        pedro01.gpos(sampleName)
        pedro01.gpos(sampleName)
        pedro01.gpos(sampleName)
        umvr(vypi,2)
        newdataset(sampleName+"_pos2")
        ascan(psi,7,30,23,30, mpxcdte, mon4, mon3, machinfo)
    shcl(2)
    print(YELLOW("Pedro macro finished, shutter is CLOSED"))

def pedro_mesh_scan():
    step_size = 2
    start_pos = 10
    positions = [start_pos+((ii+1)*step_size) for ii in range(8) ]
    for jj, sampleName in enumerate(["alloy","substrate"]):
        open_bl()
        newdataset(sampleName+"_mesh")
        
        for ii, pos in enumerate(positions):
            pedro01.gpos(sampleName)
            pedro01.gpos(sampleName)
            pedro01.gpos(sampleName)
            print(CYAN(f"Scanning {sampleName} at position {pos:.1f} deg (step {ii+1}/{len(positions)})"))
            umv(psi, pos)
            dmesh(vypi, -3, 3, 6, vzpi, -2, 2, 4, 10, mpxcdte, mon4, mon3, machinfo)    



def mesh_batmap(count_time=1):
    open_bl()
    tunemir()
    #ct()
    amesh(vypi, 66, 86, 80, vzpi, 57.5, 71.5, 140, count_time)

def mesh_Simap(count_time=.2):
    open_bl()
    tunemir()
    #ct()
    amesh(vypi, 66, 86, 20, vzpi, 57.5, 71.5, 35, count_time)

def batmap():
    # 003 LCo
    umv(psi, 5.61)
    umv(bg1, 0)
    mv(fil,0)
    newdataset("003_map")
    mesh_batmap(count_time=1)

    # 101, 006, 102 et 104 LCo
    umv(psi, 11.7)
    umv(bg1, 0)
    mv(fil,0)
    newdataset("101_006_102_104_map")
    mesh_batmap(count_time=1)

    # ref Si
    mv(fil,9)
    umv(psi, 13.735)
    umv(bg1, 7.16)
    newdataset("Si_ref_map")
    mesh_Simap(count_time=.2)
    shcl()