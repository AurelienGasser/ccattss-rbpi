from lib.servo import Servo
import threading
import time
import cv2
import numpy as np
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Tuple
from picamera2 import (
    Picamera2,
)  # sudo apt update; [sudo apt upgrade]; sudo apt install -y python3-picamera2


# picam2['config']?
#
# [{'bit_depth': 10,
#   'crop_limits': (16, 0, 2560, 1920),
#   'exposure_limits': (134, 4879289, 20000),
#   'format': SGBRG10_CSI2P,
#   'fps': 58.92,
#   'size': (640, 480),
#   'unpacked': 'SGBRG10'},
#  {'bit_depth': 10,
#   'crop_limits': (0, 0, 2592, 1944),
#   'exposure_limits': (86, 3066985, 20000),
#   'format': SGBRG10_CSI2P,
#   'fps': 46.34,
#   'size': (1296, 972),
#   'unpacked': 'SGBRG10'},
#  {'bit_depth': 10,
#   'crop_limits': (348, 434, 1928, 1080),
#   'exposure_limits': (110, 3066979, 20000),
#   'format': SGBRG10_CSI2P,
#   'fps': 32.81,
#   'size': (1920, 1080),
#   'unpacked': 'SGBRG10'},
#  {'bit_depth': 10,
#   'crop_limits': (0, 0, 2592, 1944),
#   'exposure_limits': (130, 3066985, 20000),
#   'format': SGBRG10_CSI2P,
#   'fps': 15.63,
#   'size': (2592, 1944),
#   'unpacked': 'SGBRG10'}]

# picam2['camera_properties']:
#
# {'ColorFilterArrangement': 2,
#  'Location': 2,
#  'Model': 'ov5647',
#  'PixelArrayActiveAreas': [(16, 6, 2592, 1944)],
#  'PixelArraySize': (2592, 1944),
#  'Rotation': 0,
#  'ScalerCropMaximum': (0, 0, 2592, 1944),
#  'SensorSensitivity': 1.0,
#  'SystemDevices': (20753,
#                    20754,
#                    20755,
#                    20756,
#                    20757,
#                    20758,
#                    20759,
#                    20739,
#                    20740,
#                    20741,
#                    20742),
#  'UnitCellSize': (1400, 1400)}


@dataclass
class FgFrame:
    servo_pan_ns: int
    servo_tilt_ns: int
    frame: np.ndarray
    frame_bytes: bytes
    timestamp: datetime
    frame_lore: np.ndarray
    frame_lore_bytes: bytes
    frame_lore_shape: Tuple[int, ...]
    fps: int


CROP_MODE = "center"
FIELD_OF_VIEW_H_DEGREES = (
    54  # https://www.arducam.com/arducam-ov5647-standard-raspberry-pi-camera-b0033.html
)
FIELD_OF_VIEW_V_DEGREES = (
    41  # https://www.arducam.com/arducam-ov5647-standard-raspberry-pi-camera-b0033.html
)
FOCUS_LENGTH_MM = 3.6  # https://www.arducam.com/arducam-ov5647-standard-raspberry-pi-camera-b0033.html
FOCAL_LENGTH_PX = 520.4387729923019
RESOLUTION_W = 1280
RESOLUTION_H = 1280
LORE_RESOLUTION_W = 384
LORE_RESOLUTION_H = 384


class FrameGenerator:

    def __init__(self, servo: Servo):
        self.fps = 0
        self.servo = servo
        self.frame: Optional[FgFrame] = None
        self.callbacks = []
        self.callback_lock = threading.Lock()
        self.init_camera()

    def init_camera(self):
        self.picam2 = Picamera2()
        # resolution=(320, 240)
        # resolution=(640, 480)
        # resolution = (1280, 720)
        # resolution = (1280,1280)
        # resolution=(1280, 960)
        # resolution=(1920, 1080)
        # resolution=(2592, 1944)
        camera_config = self.picam2.create_video_configuration(
            main={"size": (RESOLUTION_W, RESOLUTION_H), "format": "RGB888"},
            lores={"size": (LORE_RESOLUTION_W, LORE_RESOLUTION_H), "format": "RGB888"},
        )
        self.picam2.configure(camera_config)
        inverse_aspect_ratio = (
            self.picam2.camera_properties["PixelArraySize"][1]
            / self.picam2.camera_properties["PixelArraySize"][0]
        )
        scale_crop_maximum = self.picam2.camera_properties["ScalerCropMaximum"][2]
        square_image_scaler_crop_maximum = scale_crop_maximum * inverse_aspect_ratio
        square_image_field_of_view_horizontal = (
            FIELD_OF_VIEW_H_DEGREES * inverse_aspect_ratio
        )
        square_image_field_of_view_vertical = FIELD_OF_VIEW_V_DEGREES
        focal_length_horizontal_px = LORE_RESOLUTION_W / (
            2 * np.tan(np.radians(square_image_field_of_view_horizontal) / 2)
        )
        focal_length_vertical_px = LORE_RESOLUTION_H / (
            2 * np.tan(np.radians(square_image_field_of_view_vertical) / 2)
        )
        print("inverse aspect ratio:", inverse_aspect_ratio)
        print("scaler crop maximum:", scale_crop_maximum)
        print("square image scaler crop maximum:", square_image_scaler_crop_maximum)
        print(
            "square image field of view h degrees:",
            square_image_field_of_view_horizontal,
        )
        print(
            "square image field of view v degrees:", square_image_field_of_view_vertical
        )
        print("horizontal focal length px:", focal_length_horizontal_px)
        print("vertical focal length px:", focal_length_vertical_px)
        self.focal_length_horizontal_px = focal_length_horizontal_px
        self.focal_length_vertical_px = focal_length_vertical_px
        self.picam2.start()

    def run(self):
        t = threading.Thread(target=self.capture_frames)
        t.daemon = True
        t.start()

    def capture_frames(self):
        frames = 0
        lastSecond = datetime.now()
        while True:
            try:
                frames += 1
                now = datetime.now()
                if (now - lastSecond).seconds >= 1:
                    self.fps = frames
                    lastSecond = now
                    frames = 0
                self.capture_frame()
                time.sleep(0.05)

            except Exception as e:
                print(f"Error in capture_frames: {e}")
                # Small delay before retrying
                time.sleep(0.1)

    def capture_frame(self):
        frame_timestamp = datetime.now()
        servo_pan_ns = self.servo.pan_duty_cycle_ns
        servo_tilt_ns = self.servo.tilt_duty_cycle_ns
        frame = self.picam2.capture_array("main")
        frame = cv2.flip(frame, 0)
        frame = cv2.flip(frame, 1)
        # frame = crop_and_resize_frame(frame, CROP_MODE)

        frame_bytes = get_frame_jpg_bytes(frame)

        frame_lore = self.picam2.capture_array("lores")
        frame_lore = cv2.flip(frame_lore, 0)
        frame_lore = cv2.flip(frame_lore, 1)
        # frame_lore = crop_and_resize_frame(frame_lore, CROP_MODE)

        frame_lore_bytes = get_frame_jpg_bytes(frame_lore)

        self.frame = FgFrame(
            servo_pan_ns=servo_pan_ns,
            servo_tilt_ns=servo_tilt_ns,
            frame=frame,
            frame_bytes=frame_bytes,
            timestamp=frame_timestamp,
            frame_lore=frame_lore,
            frame_lore_bytes=frame_lore_bytes,
            frame_lore_shape=frame_lore.shape,
            fps=self.fps,
        )
        with self.callback_lock:
            for callback in self.callbacks:
                callback(self.frame)

    def add_frame_callback(self, callback):
        with self.callback_lock:
            self.callbacks.append(callback)

    def remove_frame_callback(self, callback):
        with self.callback_lock:
            if callback in self.callbacks:
                self.callbacks.remove(callback)


def get_frame_jpg_bytes(frame):
    _, buffer = cv2.imencode(".jpg", frame)
    return buffer.tobytes()


def crop_and_resize_frame(frame, crop_mode):
    """
    Crop frame to a square and resize to 640x640

    Args:
        frame: Input frame (numpy array)
        crop_mode: 'center', 'left', or 'right'

    Returns:
        Cropped and resized frame
    """
    height, width = frame.shape[:2]
    min_dimension = min(width, height)

    # Determine the box for a center crop
    left = (width - min_dimension) // 2
    top = (height - min_dimension) // 2
    right = left + min_dimension
    bottom = top + min_dimension

    if crop_mode == "left":
        left = 0
        right = min_dimension
    elif crop_mode == "right":
        left = width - min_dimension
        right = width

    # Crop to a square
    frame_cropped = frame[top:bottom, left:right]

    # Resize to 640x640 using LANCZOS interpolation
    frame_resized = cv2.resize(
        frame_cropped, (640, 640), interpolation=cv2.INTER_LANCZOS4
    )

    return frame_resized
