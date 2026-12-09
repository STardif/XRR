"""Shared helpers: plot handle, attenuators, stored sample positions."""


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


def godb():
    filters.manu()                                                                                                                                                       
    try_to_move_filters(15)                                                                                                                                                           
    umv(psi,0)                                                                                                                                                           
    filters.auto()


def try_to_move_filters(manual_attenuators, max_tries=5):
    """
    Switch the attenuators to manual mode and move them to `manual_attenuators`.
    mv(fil, XX) fails randomly, so retry up to `max_tries` times, then raise
    rather than scan with the wrong attenuation.
    """
    filters.manu()
    sleep(1)
    for tries in range(1, max_tries + 1):
        try:
            mv(fil, manual_attenuators)
            return
        except Exception as e:
            print(RED(f"EXCEPTION on try {tries}/{max_tries} : {e}"))
            sleep(1)
    raise RuntimeError(f"could not move fil to {manual_attenuators} after {max_tries} tries")
