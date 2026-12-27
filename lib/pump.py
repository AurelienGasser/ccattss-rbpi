import threading
import gpiod
import time

GPIO_PIN = 26

thread_lock = threading.Lock()


def toggle_pump(enable: bool):
    with gpiod.request_lines(
        "/dev/gpiochip4",
        consumer="pump",
        config={
            GPIO_PIN: gpiod.LineSettings(
                direction=gpiod.line.Direction.OUTPUT,
                output_value=gpiod.line.Value.ACTIVE,
            )
        },
    ) as request:
        request.set_value(
            GPIO_PIN, gpiod.line.Value.ACTIVE if enable else gpiod.line.Value.INACTIVE
        )


def spray(spray_sec):
    with thread_lock:
        toggle_pump(True)
        time.sleep(spray_sec)
        toggle_pump(False)


def test_pump():
    toggle_pump(True)
    time.sleep(3)
    toggle_pump(False)
