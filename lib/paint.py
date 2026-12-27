from rfdetr.assets.coco_classes import COCO_CLASSES
import os
import shutil
import threading
import time
import cv2
from dataclasses import dataclass
from datetime import datetime
from ultralytics import YOLO
from lib.frame_generator import FgFrame, get_frame_jpg_bytes
from rfdetr import RFDETRNano

from typing import Any, List, Optional, Tuple


def paint_detected_objects(frame, detected_objects, color=(0, 0, 255)):
    if not detected_objects:
        return
    for obj in detected_objects:
        x1 = obj["bbox"]["x1"]
        y1 = obj["bbox"]["y1"]
        x2 = obj["bbox"]["x2"]
        y2 = obj["bbox"]["y2"]
        class_name = obj["class_name"]
        confidence = obj["confidence"]
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 1)
        label = f"{class_name} {confidence:.2f}"
        cv2.putText(
            frame,
            label,
            (x1, y1 - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            color,
            1,
        )
