PAN_DUTY_CYCLE_FILENAME = "/sys/class/pwm/pwmchip0/pwm2/duty_cycle"
TILT_DUTY_CYCLE_FILENAME = "/sys/class/pwm/pwmchip0/pwm3/duty_cycle"

COORD_RATIO = 1000
PAN_ADJUSTMENT = 157+28+5-14-7
TILT_ADJUSTMENT = 56+10-41+19-5

def virt_pan_to_pan_ns(virt_pan):
    return (int)((virt_pan - PAN_ADJUSTMENT) * COORD_RATIO)


def virt_tilt_to_tilt_ns(virt_tilt):
    return int((virt_tilt - TILT_ADJUSTMENT) * COORD_RATIO)


def pan_ns_to_virt_pan(pan_ns):
    return int((pan_ns / COORD_RATIO) + PAN_ADJUSTMENT)


def tilt_ns_to_virt_tilt(tilt_ns):
    return int((tilt_ns / COORD_RATIO) + TILT_ADJUSTMENT)



#


def servo_cycle_to_virt_coord(pan_ns, tilt_ns):
    return pan_ns_to_virt_pan(pan_ns), tilt_ns_to_virt_tilt(tilt_ns)


def virt_cord_to_servo_cycle(virt_pan, virt_tilt):
    return virt_pan_to_pan_ns(virt_pan), virt_tilt_to_tilt_ns(virt_tilt)


#


def adjust_pan_cycle(pan_ns):
    return pan_ns + PAN_ADJUSTMENT * COORD_RATIO


def adjust_tilt_cycle(tilt_ns):
    return tilt_ns + TILT_ADJUSTMENT * COORD_RATIO


PAN_MIN = max(                  # RIGHT
    600_500,                    # servo limit
    virt_tilt_to_tilt_ns(900)   # relevant - edge of fridge
)
PAN_MAX = min(                  # LEFT
    2_140_748,                  # servo limit
    virt_tilt_to_tilt_ns(1_670) # leftmost corner of table
)
TILT_MIN = max(                 # UP
    800_500,                    # servo limit
    virt_tilt_to_tilt_ns(1_140) # relevant - over top of stove counter
)
TILT_MAX = min(                 # DOWN
    2_400_500,                  # servo limit
    virt_tilt_to_tilt_ns(1_720) # more and the wooden frame of the camera bumps into the metal frame at pan=1670
)

PAN_INITIAL_POS = 1_500_500
TILT_INITIAL_POS = 1_986_249

SQUARE_IMAGE_FIELD_OF_VIEW_HORIZONTAL_DEG = 40.5
SQUARE_IMAGE_FIELD_OF_VIEW_VERTICAL_DEG = 41
FULL_SQUARE_IMAGE_WIDTH_PAN_NS = 243_334
FULL_SQUARE_IMAGE_WIDTH_TILT_NS = 439_690
PAN_NS_PER_DEG = (int)(
    FULL_SQUARE_IMAGE_WIDTH_PAN_NS / SQUARE_IMAGE_FIELD_OF_VIEW_HORIZONTAL_DEG
)
TILT_NS_PER_DEG = (int)(
    FULL_SQUARE_IMAGE_WIDTH_TILT_NS / SQUARE_IMAGE_FIELD_OF_VIEW_VERTICAL_DEG
)
VIRT_PAN_PER_DEG = PAN_NS_PER_DEG / COORD_RATIO
VIRT_TILT_PER_DEG = TILT_NS_PER_DEG / COORD_RATIO

if PAN_MIN > PAN_MAX:
    raise ValueError(f"PAN_MIN {PAN_MIN} cannot be greater than PAN_MAX {PAN_MAX}")
if TILT_MIN > TILT_MAX:
    raise ValueError(f"TILT_MIN {TILT_MIN} cannot be greater than TILT_MAX {TILT_MAX}")

class Servo:

    pan_duty_cycle_ns = PAN_INITIAL_POS
    tilt_duty_cycle_ns = TILT_INITIAL_POS

    def __init__(self):
        with open(PAN_DUTY_CYCLE_FILENAME, "r") as text_file:
            self.pan_duty_cycle_ns = (int)(text_file.read())
        with open(TILT_DUTY_CYCLE_FILENAME, "r") as text_file:
            self.tilt_duty_cycle_ns = (int)(text_file.read())
        print(
            f"current position: pan: {self.pan_duty_cycle_ns}, tilt: {self.tilt_duty_cycle_ns}"
        )

    def set_pan_duty_cycle(self, pan_duty_cycle_ns, force=False):
        pan_duty_cycle_ns = int(pan_duty_cycle_ns)
        if pan_duty_cycle_ns < PAN_MIN or pan_duty_cycle_ns > PAN_MAX:
            if force:
                print(
                    f"Warning: pan_duty_cycle_ns {pan_duty_cycle_ns} forcefully set outside of allowed range [{PAN_MIN}, {PAN_MAX}]"
                )
            else:
                print(
                    f"Warning: Refusing to set pan_duty_cycle_ns because the requested value {pan_duty_cycle_ns} is outside of allowed range [{PAN_MIN}, {PAN_MAX}]"
                )
                pan_duty_cycle_ns = max(PAN_MIN, min(PAN_MAX, pan_duty_cycle_ns))
        if self.pan_duty_cycle_ns != pan_duty_cycle_ns:
            # print(f"setting pan duty cycle to {pan_duty_cycle_ns} ns")
            with open(PAN_DUTY_CYCLE_FILENAME, "w") as text_file:
                text_file.write(f"{pan_duty_cycle_ns}")
            self.pan_duty_cycle_ns = pan_duty_cycle_ns

    def set_tilt_duty_cycle(self, tilt_duty_cycle_ns, force=False):
        tilt_duty_cycle_ns = int(tilt_duty_cycle_ns)
        if tilt_duty_cycle_ns < TILT_MIN or tilt_duty_cycle_ns > TILT_MAX:
            if force:
                print(
                    f"Warning: tilt_duty_cycle_ns {tilt_duty_cycle_ns} forcefully set outside of allowed range [{TILT_MIN}, {TILT_MAX}]"
                )
            else:
                print(
                    f"Warning: Refusing to set tilt_duty_cycle_ns because the requested value {tilt_duty_cycle_ns} is outside of allowed range [{TILT_MIN}, {TILT_MAX}]"
                )
                tilt_duty_cycle_ns = max(TILT_MIN, min(TILT_MAX, tilt_duty_cycle_ns))
        if self.tilt_duty_cycle_ns != tilt_duty_cycle_ns:
            # print(f"setting tilt duty cycle to {tilt_duty_cycle_ns} ns")
            with open(TILT_DUTY_CYCLE_FILENAME, "w") as text_file:
                text_file.write(f"{tilt_duty_cycle_ns}")
            self.tilt_duty_cycle_ns = tilt_duty_cycle_ns

    def move_to_center(self):
        self.set_position(PAN_INITIAL_POS, TILT_INITIAL_POS)

    def move_canvas(self, x, y):
        # x and y are between 0 and 1
        new_pan_duty_cycle_ns = (int)(PAN_MIN + (PAN_MAX - PAN_MIN) * x)
        new_tilt_duty_cycle_ns = (int)(TILT_MIN + (TILT_MAX - TILT_MIN) * y)
        self.set_position(new_pan_duty_cycle_ns, new_tilt_duty_cycle_ns)

    def set_position(self, pan_duty_cycle_ns, tilt_duty_cycle_ns):
        # print(f"setting position: pan: {pan_duty_cycle_ns}, tilt: {tilt_duty_cycle_ns}")
        self.set_tilt_duty_cycle(tilt_duty_cycle_ns)
        self.set_pan_duty_cycle(pan_duty_cycle_ns)

    def dangerous_pan_spin(self):
        self.set_pan_duty_cycle(1000, force=True)
