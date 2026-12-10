from app.curation.services.threshold_utils import resolve_annotation_nms_iou
from app.handoff.annotation_nms import annotation_keep_indices


def test_overlapping_high_confidence_boxes_keep_best_per_class():
    shapes = [
        {"label": "Person", "score": 0.82, "points": [[0, 0], [20, 50]]},
        {"label": "Person", "score": 0.91, "points": [[1, 0], [21, 50]]},
        {"label": "Person", "score": 0.88, "points": [[2, 1], [21, 49]]},
        {"label": "Person", "score": 0.84, "points": [[19, 0], [39, 50]]},
        {"label": "Worker", "score": 0.86, "points": [[1, 0], [21, 50]]},
    ]
    assert annotation_keep_indices(shapes, 0.5) == [1, 3, 4]
    assert annotation_keep_indices(shapes, 0) == list(range(5))


def test_polygon_overlap_compares_shapes_inside_their_boxes():
    first = {"label": "Person", "score": 0.83, "points": [[0, 0], [50, 0], [0, 50]]}
    second = {"label": "Person", "score": 0.89, "points": [[0, 0], [50, 0], [0, 48]]}
    distinct = {
        "label": "Person",
        "score": 0.90,
        "points": [[50, 50], [50, 0], [0, 50]],
    }
    assert annotation_keep_indices([first, second, distinct], 0.5) == [1, 2]


def test_project_setting_overrides_job_and_can_disable_nms():
    job = {"ai_config": {"sam3": {"nms_iou_threshold": 40}}}
    assert resolve_annotation_nms_iou(job) == 0.4
    assert resolve_annotation_nms_iou(job, {"sam3": {"nms_iou_threshold": 0}}) == 0
    assert resolve_annotation_nms_iou(None) == 0.5


def test_single_image_suppresses_across_prompts_before_saving(tmp_path, monkeypatch):
    import json
    import sys
    from contextlib import nullcontext
    from types import SimpleNamespace

    from PIL import Image

    from app.handoff.auto_annotate import annotate_single_image_with_sam3

    prompts_seen = []

    def infer(state, prompt, **kwargs):
        prompts_seen.append(prompt)
        if prompt == "person":
            return {"scores": [0.82, 0.78], "boxes": [[1, 0, 21, 50], [60, 0, 80, 50]]}
        return {"scores": [0.92, 0.83], "boxes": [[0, 0, 20, 50], [30, 0, 50, 50]]}

    monkeypatch.setitem(
        sys.modules,
        "torch",
        SimpleNamespace(
            cuda=SimpleNamespace(is_available=lambda: False),
            inference_mode=nullcontext,
        ),
    )
    verifier = SimpleNamespace(
        _processor=SimpleNamespace(set_image=lambda image: image),
        _load_pil=lambda image: image,
        infer_concept=infer,
    )
    image_path = tmp_path / "frame.jpg"
    annotation_path = tmp_path / "frame.json"
    Image.new("RGB", (100, 100)).save(image_path)
    ok, _, _ = annotate_single_image_with_sam3(
        verifier,
        image_path,
        task_type="OBJECT_DETECTION",
        taxonomy_labels=["Person"],
        label_prompts={"Person": ["person", "pedestrian"]},
        conf_threshold=0.8,
        mask_threshold=0.5,
        mask_fineness=0.001,
        output_json_path=annotation_path,
    )
    assert ok
    assert prompts_seen == ["person", "pedestrian"]
    assert [
        shape["score"] for shape in json.loads(annotation_path.read_text())["shapes"]
    ] == [0.92, 0.83]
