"""
Sentinel mode implementation - automatic pan servo scanning
"""

from dataclasses import dataclass
import json
from datetime import datetime
import time
from lib.servo import Servo, virt_pan_to_pan_ns, virt_tilt_to_tilt_ns
from lib.frame_generator import FOCAL_LENGTH_PX
from lib.object_detector import InferenceResult
from lib.servo import PAN_NS_PER_DEG, TILT_NS_PER_DEG
import math
from typing import Any, List, Optional, Tuple
from lib.geometry import (
    bbox_intersection_over_union,
    x1y1_to_box,
    bbox_intersection_over_union_x1y1,
)

SENTINEL_MOVE_TO_TARGET_SPEED = 0.03
SENTINEL_SCAN_TILT_NS = virt_tilt_to_tilt_ns(1_300)
SENTINEL_SCAN_PAN_NS_MAX = virt_pan_to_pan_ns(1_524) # left
SENTINEL_SCAN_PAN_NS_MIN = virt_pan_to_pan_ns(1_240) # right


@dataclass
class Target:
    inference_result: InferenceResult
    target: Optional[Any]
    moved: bool


class SentinelMode:
    def __init__(self, servo: Servo, object_detector):
        self.servo = servo
        self.object_detector = object_detector
        self.direction = 1  # 1 for forward, -1 for backward
        self.enabled = False
        self.last_inference_result_processed = None

    def set_speed(self, speed_ns_per_sec):
        """Set the speed of the sentinel mode in nanoseconds per second"""
        print("Setting sentinel mode speed to", speed_ns_per_sec)
        self.speed_ns_per_sec = speed_ns_per_sec
        self.reset(self.direction)

    def get_target(self, inference_result):
        eligible = inference_result.cats if inference_result else None
        if not eligible:
            return None
        with open("sentinel_config.json", "r") as f:
            config = json.load(f)
        conf = config["confidence"]
        targets = list(filter(lambda o: o["confidence"] >= conf, eligible))
        # prefer to keep tracking the same target if we can
        if self.locked_on_target:
            targets.sort(
                key=lambda o: bbox_intersection_over_union(
                    x1y1_to_box(o["bbox"]),
                    x1y1_to_box(self.locked_on_target.target["bbox"]),
                ),
                reverse=True,
            )
        return targets[0] if targets else None

    def process_inference_result(self, inference_result):
        if not inference_result:
            return
        if (
            not self.last_inference_result_processed
            or self.last_inference_result_processed.timestamp
            != inference_result.timestamp
        ):
            target = self.get_target(inference_result)
            if self.locked_on_target:
                if target:
                    self.locked_on_target.inference_result = inference_result
                    self.locked_on_target.target = target
                    self.locked_on_target.moved = False
                else:
                    # target lost
                    self.reset(self.direction)
            elif target:
                # target acquired
                self.locked_on_target = Target(
                    inference_result=inference_result,
                    target=target,
                    moved=False,
                )
        self.last_inference_result_processed = inference_result

    def update(self):
        """Update sentinel mode - should be called regularly (every 10ms)"""
        if not self.enabled:
            return
        self.process_inference_result(self.object_detector.inference_result)
        if self.locked_on_target:
            self.step_locked_on_target()
        else:
            self.step_scan()
        self.last_update_ts = time.time() * 1000

    def step_scan(self):
        self.step_scan_horizontally()
        self.step_go_back_to_vertical_middle()

    def step_scan_horizontally(self):
        elapsed_ms = time.time() * 1000 - self.started_movement_at_ms
        new_pan_ns = self.starting_pan_duty_cycle_ns + (
            elapsed_ms * self.speed_ns_per_sec / 1_000 * -self.direction
        )
        if new_pan_ns >= SENTINEL_SCAN_PAN_NS_MAX:
            new_pan_ns = SENTINEL_SCAN_PAN_NS_MAX
            self.reset(1)
        elif new_pan_ns <= SENTINEL_SCAN_PAN_NS_MIN:
            new_pan_ns = SENTINEL_SCAN_PAN_NS_MIN
            self.reset(-1)

        self.servo.set_pan_duty_cycle(new_pan_ns)

    def step_go_back_to_vertical_middle(self):
        elapsed_since_last_update_ms = time.time() * 1000 - self.last_update_ts
        delta = SENTINEL_SCAN_TILT_NS - self.servo.tilt_duty_cycle_ns
        max_movement_ns = elapsed_since_last_update_ms * self.speed_ns_per_sec / 1_000
        if delta > 0:
            new_tilt_duty_cycle_ns = self.servo.tilt_duty_cycle_ns + max_movement_ns
            if new_tilt_duty_cycle_ns > SENTINEL_SCAN_TILT_NS:
                new_tilt_duty_cycle_ns = SENTINEL_SCAN_TILT_NS
        else:
            new_tilt_duty_cycle_ns = self.servo.tilt_duty_cycle_ns - max_movement_ns
            if new_tilt_duty_cycle_ns < SENTINEL_SCAN_TILT_NS:
                new_tilt_duty_cycle_ns = SENTINEL_SCAN_TILT_NS
        # print("go back to vertical middle")
        self.servo.set_tilt_duty_cycle(new_tilt_duty_cycle_ns)

    def step_locked_on_target(self):
        if self.locked_on_target.moved:
            return
        inference_result = self.locked_on_target.inference_result
        target = self.locked_on_target.target
        frame_height, frame_width, _ = inference_result.fg_frame.frame_lore_shape
        bbox = target["bbox"]

        center_of_image_x = frame_width / 2
        center_of_image_y = frame_height / 2
        target_center_x = (bbox["x1"] + bbox["x2"]) / 2  # from left
        target_center_y = (bbox["y1"] + bbox["y2"]) / 2  # from top

        delta_x_lore_px = target_center_x - frame_width / 2
        delta_y_lore_px = target_center_y - frame_height / 2
        angle_x_rad = math.atan2(delta_x_lore_px, FOCAL_LENGTH_PX)
        angle_y_rad = math.atan2(delta_y_lore_px, FOCAL_LENGTH_PX)
        angle_x_deg = math.degrees(angle_x_rad)
        angle_y_deg = math.degrees(angle_y_rad)
        delta_pan_ns = angle_x_deg * PAN_NS_PER_DEG
        delta_tilt_ns = angle_y_deg * TILT_NS_PER_DEG
        new_pan_ns = round(inference_result.fg_frame.servo_pan_ns - delta_pan_ns)
        new_tilt_ns = round(inference_result.fg_frame.servo_tilt_ns + delta_tilt_ns)
        # print(
        #     f"delta_x_lore_px: {delta_x_lore_px}, delta_y_lore_px: {delta_y_lore_px}, angle_x_deg: {angle_x_deg}, angle_y_deg: {angle_y_deg}, delta_pan_ns: {delta_pan_ns}, delta_tilt_ns: {delta_tilt_ns}, new_pan_ns: {new_pan_ns}, new_tilt_ns: {new_tilt_ns}"
        # )
        self.servo.set_position(new_pan_ns, new_tilt_ns)
        self.locked_on_target.moved = True

    def enable(self):
        """Enable sentinel mode"""
        self.enabled = True
        self.reset(self.direction)
        print("Sentinel mode enabled")

    def disable(self):
        """Disable sentinel mode"""
        self.enabled = False
        print("Sentinel mode disabled")

    def reset(self, direction):
        self.direction = direction
        self.locked_on_target = None
        self.last_update_ts = time.time() * 1000
        self.started_movement_at_ms = time.time() * 1000
        self.starting_pan_duty_cycle_ns = self.servo.pan_duty_cycle_ns
