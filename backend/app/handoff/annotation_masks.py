"""Convert SAM masks to polygons while screening out tiny foreground fragments."""

import cv2
import numpy as np

DEFAULT_MASK_THRESHOLD = 0.5
MIN_BOX_COVERAGE = 0.10


def mask_to_polygon(mask, box, image_size, threshold, fineness):
    """Use the configured pixel cutoff first, then try 0.5 for fragmented masks.

    Coverage is relative to the detection box, so small objects can still pass.
    Input floats are pixel probabilities. Existing boolean masks can only be
    checked for coverage because their probabilities are no longer available.
    """
    if mask is None:
        return []
    mask = np.asarray(mask)
    if mask.ndim == 3 and mask.shape[0] == 1:
        mask = mask[0]
    if mask.ndim != 2 or not mask.size:
        return []

    x0, y0, x1, y1 = box
    box_area = (x1 - x0) * (y1 - y0)
    if box_area <= 0:
        return []
    probabilities = np.issubdtype(mask.dtype, np.floating)
    cutoffs = (threshold,)
    if probabilities and threshold > DEFAULT_MASK_THRESHOLD:
        cutoffs += (DEFAULT_MASK_THRESHOLD,)

    for cutoff in cutoffs:
        foreground = (mask > cutoff if probabilities else mask > 0).astype(np.uint8)
        if foreground.shape[::-1] != image_size:
            foreground = cv2.resize(foreground, image_size, interpolation=cv2.INTER_NEAREST)
        contours, _ = cv2.findContours(foreground, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        contour = max(contours, key=cv2.contourArea)
        if cv2.contourArea(contour) < max(2, box_area * MIN_BOX_COVERAGE):
            continue
        if cutoff != threshold:
            left, top, width, height = cv2.boundingRect(contour)
            overlap_width = max(0, min(x1, left + width) - max(x0, left))
            overlap_height = max(0, min(y1, top + height) - max(y0, top))
            if overlap_width * overlap_height < 0.5 * width * height:
                continue
        epsilon = fineness * cv2.arcLength(contour, True)
        polygon = cv2.approxPolyDP(contour, epsilon, True).reshape(-1, 2)
        if len(polygon) >= 3 and cv2.contourArea(polygon) >= max(2, box_area * MIN_BOX_COVERAGE):
            return polygon.tolist()
    return []
