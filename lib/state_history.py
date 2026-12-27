from dataclasses import dataclass, field
from typing import Callable, Optional
from lib.frame_generator import FgFrame, get_frame_jpg_bytes
from lib.object_detector import InferenceResult
from lib.paint import paint_detected_objects
from lib.geometry import is_camera_pointing_inside_counter, bbox_contains

STATES_TO_KEEP = 120


@dataclass
class Computed:
    frame_bytes: bytes
    is_camera_pointing_inside_counter: bool
    is_camera_pointing_at_human: bool
    is_camera_pointing_at_cat: bool
    cat_confidence: Optional[float]


@dataclass
class State:
    frame: FgFrame
    inference_result: InferenceResult
    get_counters: Callable
    _computed: Optional[Computed] = None

    @property
    def computed(self):
        if self._computed is None:
            self._computed = self._compute()
        return self._computed

    def clear_computed(self):
        self._computed = None

    def _compute(self):
        h, w = self.frame.frame_lore.shape[:2]
        cx, cy = w // 2, h // 2

        frame_copy = self.frame.frame_lore.copy()
        if self.inference_result:
            paint_detected_objects(frame_copy, self.inference_result.cats)
            paint_detected_objects(
                frame_copy, self.inference_result.humans, color=(0, 255, 0)
            )
        frame_bytes = get_frame_jpg_bytes(frame_copy)
        camera_pointing_inside_counter = is_camera_pointing_inside_counter(
            self.get_counters(), self.frame.servo_pan_ns, self.frame.servo_tilt_ns
        )
        cats = self.inference_result.cats if self.inference_result else []
        humans = self.inference_result.humans if self.inference_result else []
        is_camera_pointing_at_human = any(
            bbox_contains(human["bbox"], cx, cy) for human in humans
        )
        cat_confidences = [
            cat["confidence"] for cat in cats if bbox_contains(cat["bbox"], cx, cy)
        ]
        cat_confidence = max(cat_confidences) if cat_confidences else None
        is_camera_pointing_at_cat = cat_confidence is not None
        return Computed(
            frame_bytes=frame_bytes,
            is_camera_pointing_inside_counter=camera_pointing_inside_counter,
            is_camera_pointing_at_human=is_camera_pointing_at_human,
            is_camera_pointing_at_cat=is_camera_pointing_at_cat,
            cat_confidence=cat_confidence,
        )


class StateHistory:

    def __init__(
        self,
        frame_generator,
        object_detector,
        get_counters: Callable,
        spray_callback: Callable,
    ):
        self.states: list[State] = []
        self.get_counters = get_counters
        self.spray_callback = spray_callback
        frame_generator.add_frame_callback(self.on_new_frame)
        object_detector.add_frame_callback(self.on_new_inference_result)

    @property
    def current_state(self):
        return self.states[-1] if self.states else None

    def on_new_frame(self, frame: FgFrame):
        new_state = State(
            frame=frame,
            inference_result=(
                self.current_state.inference_result if self.current_state else None
            ),
            get_counters=self.get_counters,
        )
        self.states.append(new_state)
        while len(self.states) > STATES_TO_KEEP:
            self.states.pop(0)

    def on_new_inference_result(self, inference_result: InferenceResult):
        for state in self.states:
            if state.frame.timestamp >= inference_result.fg_frame.timestamp:
                state.inference_result = inference_result
                state.clear_computed()
        if len(inference_result.cats) > 0 and len(self.states) > 0:
            self.spray_callback(self.states[-1])
