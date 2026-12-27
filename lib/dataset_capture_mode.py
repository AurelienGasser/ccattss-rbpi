import time
from lib.servo import PAN_MIN, TILT_MAX, PAN_MAX
import threading
from random import random

tilt_min = 1_850_000


class DatasetCaptureMode:
    def __init__(self, servo, object_detector):
        self.servo = servo
        self.object_detector = object_detector
        self.locked_on_target_since = None
        self.speed_ns_per_sec = 1000
        self.reset_pan(1)  # 1 for forward, -1 for backward
        self.reset_tilt(1)
        self.last_capture_at_ms = time.time() * 1000
        self.last_camera_move_ms = time.time() * 1000

    def run(self):
        t = threading.Thread(target=self._detect_loop, daemon=True)
        t.start()

    def _detect_loop(self):
        while True:
            try:
                self.update_locked_on_target()
                self.update_scanning()
            except Exception as e:
                print(f"Error in dataset capture mode loop: ")
                print(e)
            time.sleep(0.1)

    def update_scanning(self):
        now = time.time() * 1000
        if now - self.last_camera_move_ms < 5000:
            return
        self.last_camera_move_ms = now
        elapsed_pan_ms = time.time() * 1000 - self.started_pan_movement_at_ms
        elapsed_tilt_ms = time.time() * 1000 - self.started_tilt_movement_at_ms
        new_pan = (
            self.initial_pan_duty_cycle_ns
            + (elapsed_pan_ms * self.speed_ns_per_sec / 1_000 * -self.pan_direction)
            + (round(random() * 20) - 10)
        )
        new_tilt = (
            self.initial_tilt_duty_cycle_ns
            + (elapsed_tilt_ms * self.speed_ns_per_sec / 1_000 * -self.tilt_direction)
            + (round(random() * 20) - 10)
        )

        if new_pan >= PAN_MAX:
            self.reset_pan(1)
        elif new_pan <= PAN_MIN:
            self.reset_pan(-1)
        else:
            self.servo.set_pan_duty_cycle(new_pan)

        if new_tilt >= TILT_MAX:
            self.reset_tilt(1)
        elif new_tilt <= tilt_min:
            self.reset_tilt(-1)
        else:
            self.servo.set_tilt_duty_cycle(new_tilt)

    def update_locked_on_target(self):
        now = time.time() * 1000
        if now - self.last_camera_move_ms < 1500:
            return
        inference_results = self.object_detector.inference_result
        if not inference_results.cats:
            return
        now = time.time() * 1000
        if now - self.last_capture_at_ms < 2000:
            return
        self.last_capture_at_ms = now
        suffix = "train"
        if self.servo.pan_duty_cycle_ns < 1_162_000:
            suffix = "valid"
        elif self.servo.pan_duty_cycle_ns < 1_540_000:
            suffix = "test"
        suffix += (
            f"_conf-{round(10 * inference_results.cats[0]['confidence']) / 10}"
        )
        self.object_detector.save_training_image(
            inference_results, suffix
        )

    def reset_pan(self, direction):
        self.pan_direction = direction
        self.started_pan_movement_at_ms = time.time() * 1000
        self.initial_pan_duty_cycle_ns = self.servo.pan_duty_cycle_ns

    def reset_tilt(self, direction):
        self.tilt_direction = direction
        self.started_tilt_movement_at_ms = time.time() * 1000
        self.initial_tilt_duty_cycle_ns = self.servo.tilt_duty_cycle_ns
