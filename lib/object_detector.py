from rfdetr.assets.coco_classes import COCO_CLASSES
import os
import shutil
import threading
import time
import cv2
from dataclasses import dataclass
from datetime import datetime
from lib.frame_generator import FgFrame, get_frame_jpg_bytes
from rfdetr import RFDETRNano
from typing import Any, List, Optional, Tuple
from lib.geometry import bbox_intersection_over_union_x1y1


@dataclass
class InferenceResult:
    fg_frame: FgFrame
    cats: List[Any]
    humans: List[Any]
    timestamp: datetime
    dps: int = 0


CONFIDENCE = 0.2
# model_file = "yolo12n.pt"
INFERENCE_MIN_INTERVAL = 0.0
SAVE_TRAINING_IMAGES_MIN_INTERVAL = 0.0
VANESAS_THROTTLE = 0.6


class ObjectDetector:

    def __init__(self, frame_generator):
        self.frame_generator = frame_generator
        self.dps = 0
        self.saving_training_images = False
        self.last_training_image_save_time = None
        self.callbacks = []
        self.callback_lock = threading.Lock()
        self.inference_result = None
        self.model = RFDETRNano(resolution=384)
        self.model.optimize_for_inference()

    def run(self):
        t = threading.Thread(target=self._detect_loop, daemon=True)
        t.start()

    def _detect_loop(self):
        num_inferences = 0
        lastSecond = datetime.now()
        while True:
            fg_frame = self.frame_generator.frame
            if fg_frame is None:
                time.sleep(0.1)
                continue
            num_inferences += 1
            now = datetime.now()
            if (now - lastSecond).seconds >= 1:
                self.dps = num_inferences
                lastSecond = now
                num_inferences = 0
            self._process_frame(fg_frame)
            time.sleep(VANESAS_THROTTLE)  # Vanesa's throttle

    def _process_frame(self, fg_frame):
        if (
            self.inference_result
            and self.inference_result.timestamp is not None
            and (datetime.now() - self.inference_result.timestamp).total_seconds()
            < INFERENCE_MIN_INTERVAL
        ):
            time.sleep(0.01)
            return
        now = datetime.now()
        inferences = self.model.predict(
            cv2.cvtColor(fg_frame.frame_lore, cv2.COLOR_BGR2RGB),
            threshold=CONFIDENCE,
        )
        cats, humans = get_detected_objects(inferences)

        self.inference_result = InferenceResult(
            fg_frame=fg_frame, cats=cats, humans=humans, timestamp=now, dps=self.dps
        )

        with self.callback_lock:
            for callback in self.callbacks:
                callback(self.inference_result)

        if self.saving_training_images:
            if (self.last_training_image_save_time is None) or (
                time.time() - self.last_training_image_save_time
                > SAVE_TRAINING_IMAGES_MIN_INTERVAL
            ):
                self.last_training_image_save_time = time.time()
                self.save_training_image(self.inference_result)

    def add_frame_callback(self, callback):
        with self.callback_lock:
            self.callbacks.append(callback)

    def remove_frame_callback(self, callback):
        with self.callback_lock:
            if callback in self.callbacks:
                self.callbacks.remove(callback)

    def save_single_frame(self, suffix=None):
        frame = self.inference_result
        if frame.fg_frame.frame_lore_bytes is not None:
            ts = frame.fg_frame.timestamp
            suffix_str = f"_{suffix}" if suffix else ""
            filename = f"frame_{ts.isoformat('T', 'seconds')}_single{suffix_str}.jpg"
            _save_image(frame.fg_frame.frame_lore_bytes, filename)
            print(f"Saved single frame: {filename}")

    def save_training_image(self, inference_results: InferenceResult, suffix=None):
        fg_frame = inference_results.fg_frame
        raw_frame = fg_frame.frame_lore
        ts = inference_results.timestamp
        suffix_str = f"_{suffix}" if suffix else ""

        filename_base = f"frame_{ts.isoformat('T', 'seconds')}{suffix_str}"
        filename_image = f"{filename_base}.jpg"
        _save_image(get_frame_jpg_bytes(raw_frame), filename_image)

        # Save YOLO format annotations for objects only (not humans)
        img_height, img_width = raw_frame.shape[:2]
        filename_annotation = f"{filename_base}.txt"
        _save_yolo_annotations(
            inference_results.cats, img_width, img_height, filename_annotation
        )

        frame_copy = raw_frame.copy()
        _paint_detected_objects(frame_copy, inference_results.cats)
        _paint_detected_objects(frame_copy, inference_results.humans, color=(0, 255, 0))
        filename_detected = (
            f"frame_{ts.isoformat('T', 'seconds')}_detected{suffix_str}.jpg"
        )
        _save_image(get_frame_jpg_bytes(frame_copy), filename_detected)


def _save_image(frame_bytes, filename):
    os.makedirs("tmp", exist_ok=True)
    os.makedirs("frames", exist_ok=True)
    with open(f"tmp/{filename}", "wb") as f:
        f.write(frame_bytes)
    shutil.move(f"tmp/{filename}", f"frames/{filename}")


def _save_yolo_annotations(detected_objects, img_width, img_height, filename):
    """Save bounding boxes in YOLO format: <class> <x_center> <y_center> <width> <height>
    All coordinates are normalized to [0, 1]"""
    os.makedirs("tmp", exist_ok=True)
    os.makedirs("frames", exist_ok=True)

    lines = []
    if detected_objects:
        for obj in detected_objects:
            x1 = obj["bbox"]["x1"]
            y1 = obj["bbox"]["y1"]
            x2 = obj["bbox"]["x2"]
            y2 = obj["bbox"]["y2"]

            # Convert to YOLO format (normalized coordinates)
            x_center = ((x1 + x2) / 2) / img_width
            y_center = ((y1 + y2) / 2) / img_height
            width = (x2 - x1) / img_width
            height = (y2 - y1) / img_height

            # Class 0 for all objects
            lines.append(f"0 {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}\n")

    with open(f"tmp/{filename}", "w") as f:
        f.writelines(lines)
    shutil.move(f"tmp/{filename}", f"frames/{filename}")


def get_detected_objects(inference):
    cats = []
    humans = []
    if inference is not None and len(inference) > 0:
        for i in range(len(inference)):
            box = inference.xyxy[i]
            class_id = int(inference.class_id[i])
            confidence = (
                float(inference.confidence[i])
                if hasattr(inference, "confidence")
                else 1.0
            )
            res = {
                "class_name": COCO_CLASSES[class_id],
                "confidence": confidence,
                "bbox": {
                    "x1": int(box[0]),
                    "y1": int(box[1]),
                    "x2": int(box[2]),
                    "y2": int(box[3]),
                },
            }
            if class_id in [17, 18]:  # cat, dog
                cats.append(res)
            elif class_id == 1:  # person
                humans.append(res)

    # Sometimes the model detects a single cat as both a cat and a dog
    cats = deduplicate_cats(cats)

    return cats, humans


def deduplicate_cats(cats):
    duplicates = []
    for i in range(len(cats)):
        for j in range(i + 1, len(cats)):
            if (
                bbox_intersection_over_union_x1y1(cats[i]["bbox"], cats[j]["bbox"]) > 0.9
                and cats[i]["class_name"] != cats[j]["class_name"]
            ):
                if cats[i]["confidence"] >= cats[j]["confidence"]:
                    duplicates.append(j)
                else:
                    duplicates.append(i)
    return [cat for i, cat in enumerate(cats) if i not in duplicates]
