"""Experiment-specific run scripts from ch7886 (dated sample lists) and non-XRR scans.
Kept for reference; NOT loaded by xrr_macros.py."""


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
