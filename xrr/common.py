"""Shared helpers: plot handle, attenuators, stored sample positions."""


from bliss.common.utils import modify_annotations, DARKCYAN, RED, ORANGE, CYAN, BLUE, PURPLE, YELLOW, GREEN


# Named xrr_plot, not p: the gmt session setup already uses the global `p`
# for the attenuator chain preset (see usepm() in gmt_setup.py), and loading
# these macros with export_global=True would overwrite it.
f = flint()
xrr_plot = f.get_live_plot("curve")


# Slit and attenuator settings shared by the alignment, the direct beam scans and the checks
XRR_VG4_FINE_MM = 0.05      # vg4 for the height, fine bg1, vxpi, vypi and direct beam scans
XRR_VG4_COARSE_MM = 0.6     # vg4 for the coarse bg1 scan
XRR_FIL_DIRECT_BEAM = 15    # attenuators put in (manual) before psi goes to the direct beam (godb)


class XrrSampleFailed(Exception):
    """
    Raised when a sample cannot be aligned or measured. In run_sheet the sample is then
    marked failed in the log and the run goes on with the next one.
    """


def display_position(motor):
    print(YELLOW(f"{motor.name} position is {motor.position:.3f}"))


def _dial_position_name(position_name):
    """
    mempositions stores dial values only when the name contains "_dial";
    otherwise it stores user values. goto_xrr_position resets the bg1 user
    value to 0 after the move, which is only correct if the stored position
    is a dial position. Append "_dial" when it is missing.
    """
    if "_dial" in position_name:
        return position_name
    dial_name = f"{position_name}_dial"
    print(ORANGE(f"position name {position_name} has no '_dial': using {dial_name}"))
    return dial_name


def save_xrr_position(memposition_obj, position_name, ask=True):
    """
    Save [vxpi, vypi, vzpi, bg1=0, the] as dial values under <position_name>_dial.
    ask=False overwrites an existing position without asking (mpos would otherwise wait
    for an answer at the keyboard, which blocks an unattended run).
    """
    position_name = _dial_position_name(position_name)
    umv(bg1, 0)
    print(GREEN(f"saving [vxpi, vypi, vzpi, bg1=0, the] dial positions for {position_name}"))
    memposition_obj.mpos(position_name, "xyz_bg1_the", ask=ask)


def goto_xrr_position(memposition_obj, position_name):
    position_name = _dial_position_name(position_name)
    if position_name in memposition_obj.postodict().keys():
        # repeat gpos in case motors do not reach position on first attempt
        memposition_obj.gpos(position_name)
        sleep(.1)
        memposition_obj.gpos(position_name)
        sleep(.1)
        memposition_obj.gpos(position_name)
        sleep(.1)
        prev_bg1 = bg1.position
        bg1.position = 0
        print(GREEN(f"now at {position_name}"))
        print(YELLOW(f"bg1 has been reset from {prev_bg1} to 0"))
    else:
        print(RED(f"ERROR: position {position_name} not found in memposition {memposition_obj.name}"))


def godb():
    """psi to the direct beam (0) behind XRR_FIL_DIRECT_BEAM attenuators, then automatic attenuators."""
    filters.manu()
    try_to_move_filters(XRR_FIL_DIRECT_BEAM)
    umv(psi,0)
    filters.auto()


def try_to_move_filters(manual_attenuators, max_tries=5):
    """
    Switch the attenuators to manual mode and move them to `manual_attenuators`.
    mv(fil, XX) fails randomly, so retry up to `max_tries` times, then raise
    rather than scan with the wrong attenuation.
    """
    filters.manu()
    sleep(.1)
    for tries in range(1, max_tries + 1):
        try:
            mv(fil, manual_attenuators)
            return
        except Exception as e:
            print(RED(f"EXCEPTION on try {tries}/{max_tries} : {e}"))
            sleep(.1)
    raise RuntimeError(f"could not move fil to {manual_attenuators} after {max_tries} tries")
