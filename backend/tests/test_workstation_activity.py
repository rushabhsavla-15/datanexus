"""Verify offline revision capture in both workstation distributions."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("distribution", ["local-app", "desktop-app"])
def test_offline_activity_outbox(tmp_path, distribution):
    spec = importlib.util.spec_from_file_location(
        "workstation_activity", ROOT / distribution / "annotator_agent" / "activity.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    workspace = tmp_path / "work"
    workspace.mkdir()
    seeded = workspace / "seeded.json"
    created = workspace / "created.json"
    seeded.write_text(json.dumps({"shapes": [], "flags": {}}))
    db_path = tmp_path / "events.sqlite"
    outbox = module.ActivityOutbox(db_path)
    manifest = {
        "assignment_id": 1,
        "lease_generation": 1,
        "annotator_id": 5,
        "project_id": None,
        "items": [{"file_id": 7}, {"file_id": 8}],
    }
    outbox.register_download(
        "account", manifest, workspace, {7: "seeded.jpg", 8: "created.jpg"}
    )
    outbox.observe("account", workspace, "device")
    assert not outbox.pending("account")
    created.write_text('{"shapes": [], "flags": {}}')
    seeded.write_text('{"shapes": [], "flags": {"changed": true}}')
    outbox.observe("account", workspace, "device")
    created.write_text('{"shapes": [], "flags": {"corrected": true}}')
    outbox.observe("account", workspace, "device")
    outbox.register_download(
        "other", manifest, workspace, {7: "seeded.jpg", 8: "created.jpg"}
    )
    created.write_text('{"shapes": [], "flags": {"other_account": true}}')
    outbox.observe("account", workspace, "device")
    outbox.detach("other")

    reopened = module.ActivityOutbox(db_path)
    pending = reopened.pending("account")
    assert [
        (row["image_id"], row["event_type"], row["annotation_version"])
        for row in pending
    ] == [
        (7, "JSON_MODIFIED", 1),
        (8, "JSON_CREATED", 1),
        (8, "JSON_MODIFIED", 2),
    ]
    assert not reopened.pending("another-account")
    reopened.acknowledge(
        "account",
        [{"event_id": row["event_id"], "status": "duplicate"} for row in pending],
    )
    assert not reopened.pending("account")
