import numpy as np

from app.handoff.annotation_masks import mask_to_polygon


def test_strict_threshold_recovers_full_mask_from_probabilities():
    mask = np.zeros((100, 100), dtype=np.float32)
    mask[10:90, 10:90] = 0.65
    mask[40:45, 40:45] = 0.95
    points = mask_to_polygon(mask, (10, 10, 90, 90), (100, 100), 0.8, 0.001)
    assert len(points) == 4
    assert np.ptp(points, axis=0).tolist() == [79, 79]


def test_valid_strict_mask_keeps_tighter_boundary():
    mask = np.full((100, 100), 0.65, dtype=np.float32)
    mask[20:80, 20:80] = 0.9
    points = mask_to_polygon(mask, (20, 20, 80, 80), (100, 100), 0.8, 0.001)
    assert np.ptp(points, axis=0).tolist() == [59, 59]


def test_unrecoverable_fragment_is_not_exported():
    mask = np.zeros((100, 100), dtype=np.float32)
    mask[40:45, 40:45] = 0.99
    assert mask_to_polygon(mask, (10, 10, 90, 90), (100, 100), 0.8, 0.001) == []


def test_fallback_does_not_pick_large_background_outside_box():
    mask = np.full((100, 100), 0.65, dtype=np.float32)
    mask[40:45, 40:45] = 0.99
    assert mask_to_polygon(mask, (30, 30, 60, 60), (100, 100), 0.8, 0.001) == []
