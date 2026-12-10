"""Class-aware suppression of overlapping model-generated annotations."""

from collections import defaultdict

import cv2
import numpy as np


def _iou(left, right):
    a, b = left.min(axis=0), left.max(axis=0)
    c, d = right.min(axis=0), right.max(axis=0)
    extent = np.minimum(b, d) - np.maximum(a, c)
    if np.any(extent <= 0):
        return 0.0

    if len(left) == len(right) == 2:
        intersection = float(np.prod(extent))
        return intersection / (float(np.prod(b - a) + np.prod(d - c)) - intersection)

    # Compare saved contours in a common bounded raster. Nearby people can
    # have overlapping boxes while their segmented regions remain distinct.
    origin = np.minimum(a, c)
    size = np.maximum(b, d) - origin
    scale = 253 / size
    masks = []
    for polygon in (left, right):
        if len(polygon) == 2:
            (x0, y0), (x1, y1) = polygon
            polygon = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
        points = np.rint((polygon - origin) * scale).astype(np.int32) + 1
        mask = np.zeros((256, 256), dtype=np.uint8)
        cv2.fillPoly(mask, [points], 1)
        masks.append(mask)
    return np.count_nonzero(masks[0] & masks[1]) / np.count_nonzero(masks[0] | masks[1])


def annotation_keep_indices(shapes: list[dict], iou_threshold: float) -> list[int]:
    """Keep the highest-scoring shape in each same-label overlap, in input order.

    An IoU threshold of zero disables suppression.
    """
    if iou_threshold <= 0:
        return list(range(len(shapes)))

    groups = defaultdict(list)
    kept = []
    for index, shape in sorted(enumerate(shapes), key=lambda item: -item[1]["score"]):
        points = np.asarray(shape["points"], dtype=float)
        if np.isfinite(points).all() and np.all(np.ptp(points, axis=0) > 0):
            group = groups[shape["label"]]
            if any(_iou(points, previous) >= iou_threshold for previous in group):
                continue
            group.append(points)
        kept.append(index)
    return sorted(kept)
