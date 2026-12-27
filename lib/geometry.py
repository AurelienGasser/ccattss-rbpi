import matplotlib.path as mplPath
import numpy as np
from lib.servo import pan_ns_to_virt_pan, virt_pan_to_pan_ns, virt_tilt_to_tilt_ns


def is_camera_pointing_inside_counter(
    counters, pan_duty_cycle_ns, tilt_duty_cycle_ns, tolerance_ns=5_000
):
    if len(counters) == 0:
        return False
    for counter in counters:
        coords = counter["coords"]
        if is_point_in_polygon(
            pan_duty_cycle_ns,
            tilt_duty_cycle_ns,
            [
                [
                    virt_pan_to_pan_ns(coords["bottomLeft"]["pan"]) - tolerance_ns,
                    virt_tilt_to_tilt_ns(coords["bottomLeft"]["tilt"]) - tolerance_ns,
                ],
                [
                    virt_pan_to_pan_ns(coords["bottomRight"]["pan"]) + tolerance_ns,
                    virt_tilt_to_tilt_ns(coords["bottomRight"]["tilt"]) - tolerance_ns,
                ],
                [
                    virt_pan_to_pan_ns(coords["topRight"]["pan"]) + tolerance_ns,
                    virt_tilt_to_tilt_ns(coords["topRight"]["tilt"]) + tolerance_ns,
                ],
                [
                    virt_pan_to_pan_ns(coords["topLeft"]["pan"]) - tolerance_ns,
                    virt_tilt_to_tilt_ns(coords["topLeft"]["tilt"]) + tolerance_ns,
                ],
            ],
        ):
            return True
    return False

def is_point_in_polygon(x, y, poly):
    bbPath = mplPath.Path(np.array([poly[0], poly[1], poly[2], poly[3]]))
    return bbPath.contains_point((x, y))


def bbox_intersection_over_union_x1y1(boxA, boxB):
    return bbox_intersection_over_union(x1y1_to_box(boxA), x1y1_to_box(boxB))


def x1y1_to_box(box):
    return [box["x1"], box["y1"], box["x2"], box["y2"]]


# https://pyimagesearch.com/2016/11/07/intersection-over-union-iou-for-object-detection/
def bbox_intersection_over_union(boxA, boxB):
    # determine the (x, y)-coordinates of the intersection rectangle
    xA = max(boxA[0], boxB[0])
    yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2])
    yB = min(boxA[3], boxB[3])
    # compute the area of intersection rectangle
    interArea = max(0, xB - xA + 1) * max(0, yB - yA + 1)
    # compute the area of both the prediction and ground-truth
    # rectangles
    boxAArea = (boxA[2] - boxA[0] + 1) * (boxA[3] - boxA[1] + 1)
    boxBArea = (boxB[2] - boxB[0] + 1) * (boxB[3] - boxB[1] + 1)
    # compute the intersection over union by taking the intersection
    # area and dividing it by the sum of prediction + ground-truth
    # areas - the intersection area
    iou = interArea / float(boxAArea + boxBArea - interArea)
    # return the intersection over union value
    return iou


def bbox_contains(bbox, cx, cy):
    return bbox["x1"] <= cx <= bbox["x2"] and bbox["y1"] <= cy <= bbox["y2"]
