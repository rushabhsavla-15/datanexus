"""Regression tests for curation handoff and the project dataset pool."""

import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.session import get_db
from app.core.security import hash_password, create_access_token
from app.auth.models import User
from app.curation.db.models.asset import Asset
from app.curation.db.models.job import Job
from app.curation.db.models.job_source_task import JobSourceTask
from app.curation.domain.enums import AssetStatus, JobStatus, SourceType
from app.annotation.models import Dataset, DatasetFile, AssignmentItem, SyncJob
from app.project.models import Project
from app.project.schemas import ProjectBatchCreateRequest
from app.project.service import ProjectService
from app.handoff.models import DatasetSource
from app.handoff.service import send_job_to_annotation, get_job_handoff_status

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5436/unified_platform",
)
engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(autouse=True)
def annotation_tasks(monkeypatch):
    from app.curation.tasks.filtering_tasks import auto_annotate_dataset_task

    queued = []
    def queue_run(job_id, dataset_id):
        with TestingSessionLocal() as session:
            link = get_job_handoff_status(session, uuid.UUID(job_id))
            assert link is not None and link.dataset_id == dataset_id
        queued.append((job_id, dataset_id))

    monkeypatch.setattr(auto_annotate_dataset_task, "delay", queue_run)
    return queued


@pytest.fixture
def db_session():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def test_client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def seed_users_and_job(db_session):
    """Creates a sample curation job and test users."""
    now_utc = datetime.now(timezone.utc)

    # 1. Users
    de_user = db_session.query(User).filter(User.username == "handoff_data_eng").first()
    if not de_user:
        de_user = User(
            username="handoff_data_eng",
            password_hash=hash_password("EngSecret123!"),
            role="DATA_ENGINEER",
            is_active=True,
            created_at=now_utc,
            updated_at=now_utc,
        )
        db_session.add(de_user)

    annotator = db_session.query(User).filter(User.username == "handoff_annotator").first()
    if not annotator:
        annotator = User(
            username="handoff_annotator",
            password_hash=hash_password("AnnotatorSecret123!"),
            role="ANNOTATOR",
            is_active=True,
            created_at=now_utc,
            updated_at=now_utc,
        )
        db_session.add(annotator)

    # 2. Curation Sourcing Job
    job = Job(
        id=uuid.uuid4(),
        name="Test Autonomous Vehicles Dataset",
        query="autonomous vehicles highway driving",
        target_count=500,
        status=JobStatus.COMPLETED,
        created_at=now_utc,
        updated_at=now_utc,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(de_user)
    db_session.refresh(annotator)
    db_session.refresh(job)

    return {
        "de_user": de_user,
        "annotator": annotator,
        "job": job,
    }


def test_handoff_creation_and_idempotency(db_session, seed_users_and_job, annotation_tasks):
    """Test service-level hand-off creation, linkage, and idempotency."""
    job = seed_users_and_job["job"]
    de_user = seed_users_and_job["de_user"]

    # 1. Initial hand-off
    res = send_job_to_annotation(db_session, job.id, current_user_id=de_user.id)
    assert res["status"] == "ok"
    assert res["is_new"] is True
    dataset_id = res["dataset_id"]
    assert dataset_id is not None
    assert res["catalog_scan_job_id"] is None

    # Verify records in database
    ds = db_session.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert ds is not None
    assert ds.title == job.name
    assert ds.catalog_state == "SCANNING"

    link = db_session.query(DatasetSource).filter(DatasetSource.job_id == job.id).first()
    assert link is not None
    assert link.dataset_id == dataset_id
    assert link.created_by == de_user.id

    assert link.preparation_status == "QUEUED"
    assert annotation_tasks == [(str(job.id), dataset_id)]

    # 2. Second hand-off (Idempotency test)
    res_repeat = send_job_to_annotation(db_session, job.id, current_user_id=de_user.id)
    assert res_repeat["status"] == "ok"
    assert res_repeat["is_new"] is False
    assert res_repeat["dataset_id"] == dataset_id
    assert annotation_tasks == [(str(job.id), dataset_id)]

    # Ensure no duplicate links or datasets were created
    total_links = db_session.query(DatasetSource).filter(DatasetSource.job_id == job.id).count()
    assert total_links == 1


def test_handoff_api_endpoints_and_rbac(test_client, seed_users_and_job):
    """Test API endpoints for hand-off and role permissions."""
    job = seed_users_and_job["job"]
    de_user = seed_users_and_job["de_user"]
    annotator = seed_users_and_job["annotator"]

    de_token = create_access_token({"sub": de_user.username, "role": de_user.role, "uid": de_user.id})
    annotator_token = create_access_token({"sub": annotator.username, "role": annotator.role, "uid": annotator.id})

    # 1. Check status before handoff
    resp = test_client.get(
        f"/api/v1/handoff/jobs/{job.id}/status",
        headers={"Authorization": f"Bearer {de_token}"},
    )
    assert resp.status_code == 200
    status_data = resp.json()
    assert status_data["job_id"] == str(job.id)
    assert status_data["dataset_id"] is None

    # 2. Trigger handoff via API as Data Engineer
    resp_handoff = test_client.post(
        f"/api/v1/handoff/jobs/{job.id}/send-to-annotation",
        headers={"Authorization": f"Bearer {de_token}"},
    )
    assert resp_handoff.status_code == 200
    handoff_json = resp_handoff.json()
    assert handoff_json["status"] == "ok"
    assert handoff_json["is_new"] is True
    created_dataset_id = handoff_json["dataset_id"]

    # 3. Check status after handoff
    resp_after = test_client.get(
        f"/api/v1/handoff/jobs/{job.id}/status",
        headers={"Authorization": f"Bearer {de_token}"},
    )
    assert resp_after.status_code == 200
    assert resp_after.json()["dataset_id"] == created_dataset_id

    # 4. Annotator attempting to trigger handoff must be rejected with 403
    fresh_job_id = uuid.uuid4()
    resp_annotator = test_client.post(
        f"/api/v1/handoff/jobs/{fresh_job_id}/send-to-annotation",
        headers={"Authorization": f"Bearer {annotator_token}"},
    )
    assert resp_annotator.status_code == 403

    # 3. Non-existent job with Data Engineer role returns 404
    resp_not_found = test_client.post(
        f"/api/v1/handoff/jobs/{fresh_job_id}/send-to-annotation",
        headers={"Authorization": f"Bearer {de_token}"},
    )
    assert resp_not_found.status_code == 404


def test_nas_media_selection_fetches_matching_image_sidecar(tmp_path):
    from app.curation.connectors.nas.base import NasConnectionParams
    from app.curation.connectors.nas_share_connector import NasShareConnector

    nas = tmp_path / "nas"
    (nas / "images/train").mkdir(parents=True)
    (nas / "labels/train").mkdir(parents=True)
    Image.new("RGB", (64, 64)).save(nas / "images/train/fire.jpg")
    (nas / "images/clip.mp4").touch()
    (nas / "labels/train/fire.txt").write_text("0 0.5 0.5 0.4 0.4\n")
    (nas / "classes.txt").write_text("Fire\n")

    params = NasConnectionParams(protocol="local", share=str(nas))
    images = NasShareConnector(params, source_folder="images", media_type="images")
    videos = NasShareConnector(params, source_folder="images", media_type="videos")
    image_page = images.discover("fire", None, 10)
    assert [path for item in image_page.items for path in item.external_ref["paths"]] == ["images/train/fire.jpg"]
    assert [path for item in videos.discover("", None, 10).items for path in item.external_ref["paths"]] == ["images/clip.mp4"]

    files = images.fetch(image_page.items[0], tmp_path / "scratch", {}, lambda: False, lambda _: None)
    from contextlib import closing

    with closing(files):
        draft = next(files)
        assert draft.annotation_format == "yolo_txt"
        assert draft.annotation_tmp_path.read_text() == "0 0.5 0.5 0.4 0.4\n"
        assert draft.classes == ["Fire"]
        assert draft.metadata["nas_image_import"] is True


def test_nas_photo_discovery_and_resume_keep_numeric_filename_order(tmp_path):
    from app.curation.connectors.nas.base import NasConnectionParams
    from app.curation.connectors.nas_share_connector import NasShareConnector

    nas = tmp_path / "photos"
    nas.mkdir()
    names = [f"frame_{i}.jpg" for i in range(1, 54)]
    for name in reversed(names):
        Image.new("RGB", (64, 64)).save(nas / name)

    connector = NasShareConnector(NasConnectionParams(protocol="local", share=str(nas)), media_type="images")
    page = connector.discover("52", None, 53)
    assert [item.external_ref["paths"] for item in page.items] == [names[:50], names[50:]]
    assert [item.external_ref["photo_offset"] for item in page.items] == [0, 50]

    drafts = list(connector.fetch(page.items[1], tmp_path / "scratch", {"index": 1}, lambda: False, lambda _: None))
    assert [(draft.original_name, draft.metadata["nas_photo_order"]) for draft in drafts] == [
        ("frame_52.jpg", 52), ("frame_53.jpg", 53),
    ]


def test_nas_main_directory_matches_labels_across_subdirectories(tmp_path):
    from contextlib import closing

    from app.curation.connectors.nas.base import NasConnectionParams
    from app.curation.connectors.nas_share_connector import NasShareConnector

    nas = tmp_path / "nas"
    image_paths = [
        "project/camera/day1/fire.jpg",
        "project/camera/day2/fire.jpg",
        "project/archive/" + "nested/" * 14 + "smoke.jpg",
        "project/west/person.jpg",
        "project/east/person.jpg",
        "project/camera/unlabelled.jpg",
    ]
    labels = {
        "project/reviewed/day1/fire.json": '{"shapes": []}',
        "project/reviewed/day2/fire.json": '{"shapes": []}',
        "project/reviewed/batch2/smoke.jpg.JSON": '{"shapes": []}',
        "project/reviewed/person.json": '{"shapes": []}',
    }
    for path in image_paths:
        (nas / path).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (64, 64)).save(nas / path)
    for path, content in labels.items():
        (nas / path).parent.mkdir(parents=True, exist_ok=True)
        (nas / path).write_text(content)

    connector = NasShareConnector(
        NasConnectionParams(protocol="local", share=str(nas)), source_folder="project", media_type="images",
    )
    page = connector.discover("fire", None, len(image_paths))
    metadata = {}
    for item in page.items:
        with closing(connector.fetch(item, tmp_path / "scratch", {}, lambda: False, lambda _: None)) as drafts:
            for draft in drafts:
                metadata[draft.metadata["nas_path"]] = draft.metadata
                if draft.annotation_tmp_path:
                    assert draft.annotation_tmp_path.read_text() == '{"shapes": []}'

    assert set(metadata) == set(image_paths)
    assert metadata[image_paths[0]]["nas_annotation_path"] == "project/reviewed/day1/fire.json"
    assert metadata[image_paths[1]]["nas_annotation_path"] == "project/reviewed/day2/fire.json"
    assert metadata[image_paths[2]]["nas_annotation_path"] == "project/reviewed/batch2/smoke.jpg.JSON"
    assert all(metadata[path]["nas_annotation_issue"] == "ambiguous_match" for path in image_paths[3:5])
    assert "nas_annotation_path" not in metadata[image_paths[5]]
    assert "nas_annotation_issue" not in metadata[image_paths[5]]


def test_project_pool_preserves_nas_labels_and_dispatches_across_runs(
    db_session, seed_users_and_job, tmp_path, monkeypatch
):
    from app.handoff import auto_annotate, service
    from app.curation.domain.nas_video_sequence import nas_media_filename
    from app.workers.sync_worker.staging import prepare_assignment_workspace

    user = seed_users_and_job["de_user"]
    annotator = seed_users_and_job["annotator"]
    project = Project(
        project_code=f"TEST-{uuid.uuid4().hex[:10]}", name="Fire detection",
        target_labels=["Fire"], task_type="OBJECT_DETECTION",
    )
    db_session.add(project)
    db_session.flush()

    annotations = tmp_path / "fire.json"
    annotations.write_text(json.dumps({
        "imageWidth": 64, "imageHeight": 64,
        "shapes": [{"label": "Fire", "shape_type": "rectangle", "points": [[4, 8], [28, 42]]}],
    }))
    unreadable = tmp_path / "invalid.json"
    unreadable.write_text("{invalid")
    runs = []
    assets = []
    for idx in range(4):
        job = Job(
            id=uuid.uuid4(), project_id=project.id, name=f"NAS images {idx}",
            query="Fire", sources=["nas_share"], status=JobStatus.COMPLETED,
        )
        source = JobSourceTask(id=uuid.uuid4(), job_id=job.id, source_type=SourceType.NAS_SHARE)
        db_session.add(job)
        db_session.flush()
        db_session.add(source)
        db_session.flush()

        image = tmp_path / f"{idx}.jpg"
        Image.new("RGB", (64, 64), color=(20 * idx, 30, 40)).save(image)
        asset = Asset(
            id=uuid.uuid4(), job_id=job.id, job_source_task_id=source.id, source_type=SourceType.NAS_SHARE,
            source_item_id=uuid.uuid4().hex, original_name=image.name,
            nas_path=str(image), annotation_nas_path={0: str(annotations), 2: str(unreadable)}.get(idx),
            status=AssetStatus.COMPLETED, width=64, height=64,
            asset_metadata={
                "nas_image_import": True,
                **({"nas_photo_order": 1} if idx == 1 else {}),
                **({"nas_annotation_issue": "ambiguous_match"} if idx == 3 else {}),
            },
        )
        db_session.add(asset)
        runs.append(job)
        assets.append(asset)
    db_session.commit()

    inferences = []
    class FakeSam:
        def infer_concept(self, image, concept, **kwargs):
            inferences.append(concept)
            return {"scores": np.array([0.9]), "boxes": np.array([[8, 8, 40, 40]])}

    monkeypatch.setattr(auto_annotate, "Sam3Verifier", FakeSam)
    monkeypatch.setattr(auto_annotate, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(service, "get_settings", lambda: SimpleNamespace(
        dataset_root=tmp_path / "pools", default_remote_name="local",
    ))
    monkeypatch.setenv("CONTROLLER_CACHE_DIR", str(tmp_path / "cache"))

    handoffs = [send_job_to_annotation(db_session, run.id, user.id) for run in runs]
    dataset_id = handoffs[0]["dataset_id"]
    assert all(handoff["dataset_id"] == dataset_id for handoff in handoffs)
    dataset_root = Path(db_session.get(Dataset, dataset_id).remote_path)

    try:
        assert not ProjectService.get_project_asset_eligibility(db_session, project.id).eligible_asset_ids
        first_result = auto_annotate.run_auto_annotate_pipeline(str(runs[0].id), dataset_id)
        assert first_result["source_labels"] == 1
        assert not inferences
        assert ProjectService.get_project_asset_eligibility(db_session, project.id).eligible_asset_ids == [assets[0].id]

        second_result = auto_annotate.run_auto_annotate_pipeline(str(runs[1].id), dataset_id)
        assert second_result["sam3_inferred"] == 1
        assert inferences == ["fire"]
        ordered_name = nas_media_filename(assets[1], "image.jpg")
        assert (dataset_root / "images" / ordered_name).is_file()
        ordered_label = json.loads((dataset_root / "images" / Path(ordered_name).with_suffix(".json")).read_text())
        assert ordered_label["imagePath"] == ordered_name
        auto_annotate.run_auto_annotate_pipeline(str(runs[1].id), dataset_id)
        assert inferences == ["fire"]

        assert json.loads((dataset_root / "images" / f"{assets[0].id}.json").read_text())["shapes"][0]["points"] == [[4, 8], [28, 42]]
        for index, issue in ((2, "unusable_source"), (3, "ambiguous_match")):
            result = auto_annotate.run_auto_annotate_pipeline(str(runs[index].id), dataset_id)
            assert result["sam3_inferred"] == 0
            payload = json.loads((dataset_root / "images" / f"{assets[index].id}.json").read_text())
            assert payload["flags"]["nas_annotation_issue"] == issue
        assert inferences == ["fire"]
        assert db_session.query(DatasetFile).filter_by(dataset_id=dataset_id).count() == 8

        image_file = db_session.query(DatasetFile).filter_by(
            dataset_id=dataset_id, basename=f"{assets[0].id}.jpg",
        ).one()
        image_file.file_state = "EXCLUDED"
        db_session.flush()
        summary = ProjectService.get_project_asset_eligibility(db_session, project.id)
        images = ProjectService.list_project_images(db_session, project.id, page_size=1, pool_only=True)
        assert summary.pool_assets == images.total == 4
        assert summary.eligible_assets == 3
        assert summary.assigned_pool_assets == 0
        filtered = ProjectService.get_project_asset_eligibility(db_session, project.id, search="0.jpg")
        assert filtered.pool_assets == 1
        assert filtered.eligible_assets == 0

        image_file.file_state = "ELIGIBLE"
        db_session.flush()
        batches = ProjectService.create_dynamic_project_batches(
            db_session, project.id, ProjectBatchCreateRequest(
                select_all_matching=True, images_per_batch=4, max_images=4, annotator_user_id=annotator.id,
            ), user.id,
        )
        assert batches.total_batches_created == 1
        batch = batches.batches[0]
        assert batch.status == "PREPARING"
        summary = ProjectService.get_project_asset_eligibility(db_session, project.id)
        assert summary.pool_assets == summary.assigned_pool_assets == 4
        assert not summary.eligible_asset_ids
        assert prepare_assignment_workspace(db_session, batch.assignment_id)
        items = db_session.query(AssignmentItem).filter_by(assignment_id=batch.assignment_id).all()
        assert len(items) == 4
        for asset in assets:
            label_name = nas_media_filename(asset, f"{asset.id}.json")
            assert (tmp_path / "cache" / f"assignment_{batch.assignment_id}" / "images" / "images" / label_name).is_file()
        assert db_session.query(SyncJob).filter_by(idempotency_key=f"prepare_assign_{batch.assignment_id}").count() == 1
    finally:
        shutil.rmtree(Path("/tmp/nas_annotation_mock/data/datasets") / dataset_root.name, ignore_errors=True)


@pytest.mark.parametrize("media", ["video", "photo"])
def test_nas_sequence_is_preserved_in_gallery_and_batches(db_session, seed_users_and_job, media):
    from app.curation.db.repositories.asset_repository import AssetRepository
    from app.curation.domain.nas_video_sequence import catalog_asset_id, nas_media_filename

    job = seed_users_and_job["job"]
    user = seed_users_and_job["de_user"]
    annotator = seed_users_and_job["annotator"]
    project = Project(project_code=f"TEST-{uuid.uuid4().hex[:8]}", name="Video sequence")
    db_session.add(project)
    db_session.flush()
    job.project_id = project.id
    source = JobSourceTask(id=uuid.uuid4(), job_id=job.id, source_type=SourceType.NAS_SHARE)
    dataset = Dataset(
        project_id=project.id, name=f"video-{uuid.uuid4().hex[:8]}",
        remote_name="local", remote_path="/data/datasets/video-test", catalog_state="READY",
        current_catalog_version="v1",
    )
    db_session.add_all([source, dataset])
    db_session.flush()

    assets = {}
    expected_keys = ((1, 2), (1, 10), (1, 100), (2, 2), (2, 10))
    scrambled_ids = sorted((uuid.uuid4() for _ in range(5)), reverse=True)
    for index, (clip, frame) in enumerate(((1, 100), (2, 10), (1, 10), (2, 2), (1, 2))):
        original_name = f"folder{clip}_frame{frame}.jpg"
        metadata = {"nas_path": f"source/clip{clip}.mp4", "frame_index": frame}
        source_id = f"nas_{clip:032x}_f{frame}"
        if media == "photo":
            source_id = f"nas_{scrambled_ids[index].hex}"
            metadata = {
                "nas_path": f"source/{original_name}",
                "nas_image_import": True,
                "nas_photo_order": expected_keys.index((clip, frame)) + 1,
            }
        asset = Asset(
            id=scrambled_ids[index], job_id=job.id, job_source_task_id=source.id,
            source_type=SourceType.NAS_SHARE, status=AssetStatus.COMPLETED,
            source_item_id=source_id, original_name=original_name, asset_metadata=metadata,
        )
        db_session.add(asset)
        assets[clip, frame] = asset
        stem = str(asset.id) if media == "video" and clip == 1 else Path(nas_media_filename(asset, f"{asset.id}.jpg")).stem
        for extension, category in (("jpg", "IMAGE"), ("json", "JSON")):
            basename = f"{stem}.{extension}"
            db_session.add(DatasetFile(
                dataset_id=dataset.id, basename=basename, normalized_path=f"images/{basename}",
                extension=f".{extension}", category=category, catalog_version="v1",
            ))
    db_session.commit()

    expected = [assets[key].id for key in expected_keys]
    filenames = [nas_media_filename(asset, f"{asset.id}.jpg") for asset in assets.values()]
    assert [catalog_asset_id(name) for name in sorted(filenames)] == expected
    assert [asset.id for asset in AssetRepository(db_session).list_for_job(job.id)] == expected
    gallery = ProjectService.list_project_images(db_session, project.id, page=2, page_size=2, pool_only=True)
    assert [image.asset_id for image in gallery.items] == expected[2:4]

    assert ProjectService.get_project_asset_eligibility(db_session, project.id).eligible_asset_ids == expected
    batches = ProjectService.create_dynamic_project_batches(
        db_session, project.id, ProjectBatchCreateRequest(
            asset_ids=list(reversed(expected)), images_per_batch=2, max_images=5, annotator_user_id=annotator.id,
        ), user.id,
    )
    dispatched = []
    for batch in batches.batches:
        files = (
            db_session.query(DatasetFile.basename)
            .join(AssignmentItem, AssignmentItem.file_id == DatasetFile.id)
            .filter(AssignmentItem.assignment_id == batch.assignment_id)
            .order_by(AssignmentItem.ordinal)
        )
        dispatched.extend(catalog_asset_id(name) for (name,) in files)
    assert dispatched == expected


@pytest.mark.parametrize(("frame_limit", "expected_frames"), [(6, 6), (None, 125)])
def test_nas_video_resume_keeps_frame_sequence(tmp_path, monkeypatch, frame_limit, expected_frames):
    import cv2

    from app.core.exceptions import CandidateWindowFull
    from app.curation.connectors.nas.base import NasConnectionParams
    from app.curation.connectors import nas_share_connector
    from app.curation.connectors.nas_share_connector import NasShareConnector

    monkeypatch.setattr(nas_share_connector, "monotonic", lambda: 0)

    for name in ("clip10.avi", "clip2.avi"):
        writer = cv2.VideoWriter(str(tmp_path / name), cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 64))
        assert writer.isOpened()
        for frame in range(125):
            writer.write(np.full((64, 64, 3), frame, dtype=np.uint8))
        writer.release()

    params = NasConnectionParams(protocol="local", share=str(tmp_path))
    connector = NasShareConnector(params, media_type="videos", video_fps=10, max_frames_per_video=frame_limit)
    clips = connector.discover("", None, 10).items
    assert [clip.external_ref["paths"] for clip in clips] == [["clip2.avi"], ["clip10.avi"]]
    assert [clip.external_ref["video_order"] for clip in clips] == [0, 1]

    saved_checkpoint = {}
    observed = []
    admitted = []
    stop_checks = []

    def should_stop():
        stop_checks.append(True)
        return False

    def record_progress(update):
        saved_checkpoint.update(update.get("checkpoint", {}))

    def admit(source_id):
        frame = int(source_id.rsplit("_f", 1)[1])
        admitted.append(frame)
        if frame == 3 and admitted.count(3) == 1:
            return SimpleNamespace(status="WINDOW_FULL", window_id=None, window_index=None)
        return SimpleNamespace(status="ADMITTED", reservation_id=uuid.uuid4(), window_id=uuid.uuid4(), window_index=1)

    with pytest.raises(CandidateWindowFull):
        for draft in connector.fetch(clips[0], tmp_path / "scratch", {}, should_stop, record_progress, admit):
            observed.append(draft.metadata["frame_index"])
    assert saved_checkpoint == {"index": 0, "frame_index": 3}

    for draft in connector.fetch(clips[0], tmp_path / "scratch", dict(saved_checkpoint), should_stop, record_progress, admit):
        observed.append(draft.metadata["frame_index"])

    assert admitted == [0, 1, 2, 3, *range(3, expected_frames)]
    assert observed == list(range(expected_frames))
    assert len(stop_checks) == 4


def test_nas_adaptive_video_checkpoints_when_frames_are_skipped(tmp_path, monkeypatch):
    from itertools import count

    import cv2

    from app.curation.connectors import nas_share_connector
    from app.curation.connectors.adaptive_frame_selector import AdaptiveFrameConfig
    from app.curation.connectors.nas.base import NasConnectionParams
    from app.curation.connectors.nas_share_connector import NasShareConnector

    ticks = count()
    monkeypatch.setattr(nas_share_connector, "monotonic", lambda: next(ticks))
    clip = tmp_path / "static.avi"
    writer = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 64))
    assert writer.isOpened()
    for _ in range(30):
        writer.write(np.zeros((64, 64, 3), dtype=np.uint8))
    writer.release()

    connector = NasShareConnector(
        NasConnectionParams(protocol="local", share=str(tmp_path)),
        media_type="videos",
        video_fps=10,
        adaptive_config=AdaptiveFrameConfig(enabled=True),
    )
    item = connector.discover("", None, 1).items[0]
    events = []
    frames = [draft.metadata["frame_index"] for draft in connector.fetch(
        item, tmp_path / "scratch", {}, lambda: False, events.append,
    )]

    assert frames == [0]
    assert any(event.get("checkpoint", {}).get("frame_index", 0) > 1 for event in events)
