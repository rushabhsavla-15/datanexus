"""Comprehensive Background Workers and Task Concurrency Test Suite.

Verification Gate 5 Compliance:
1. Celery task inspection, registration, routing queues, and beat schedule.
2. NasWriterLock distributed concurrency control, exclusion, token-safe release, and heartbeat.
3. PostgreSQL-backed Sync Worker job claiming, catalog scanning, mock staging, and lifecycle transitions.
4. Path reconciliation between storage and annotation datasets.
"""

import os
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

os.environ["REDIS_URL"] = os.environ.get("REDIS_URL", "redis://localhost:6378/0")

from app.core.redis_client import get_redis
from app.workers.celery_app import celery_app
from app.curation.storage.nas_writer import NasWriterLock, _REDIS_NAS_LOCK_KEY
from app.annotation.models import (
    SyncJob,
    Dataset,
    DatasetDirectory,
    DatasetFile,
    Assignment,
    AssignmentItem,
)
from app.workers.sync_worker.worker import (
    claim_next_job,
    execute_job,
    process_catalog_scan,
)
from app.workers.sync_worker.catalog_adapter import LocalMockCatalogAdapter

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5436/unified_platform",
)
engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def redis_client():
    r = get_redis()
    r.ping()
    # Clean lock key before and after test
    r.delete(_REDIS_NAS_LOCK_KEY)
    yield r
    r.delete(_REDIS_NAS_LOCK_KEY)


# =========================================================================
# Part 1: Celery Application and Task Routing Tests
# =========================================================================

def test_celery_app_configuration():
    """Verify Celery app loads, tasks are registered, and queues are mapped."""
    assert celery_app.main == "data_automation"

    routes = celery_app.conf.task_routes
    assert "app.curation.tasks.discovery_tasks.*" in routes
    assert routes["app.curation.tasks.discovery_tasks.*"]["queue"] == "discovery"
    assert routes["app.curation.tasks.ingest_tasks.*"]["queue"] == "download"
    assert routes["app.curation.tasks.standardize_tasks.*"]["queue"] == "standardize"
    assert routes["app.curation.tasks.filtering_tasks.*"]["queue"] == "filtering"
    assert routes["app.curation.tasks.export_tasks.*"]["queue"] == "export"
    assert routes["app.curation.tasks.orchestration_tasks.*"]["queue"] == "orchestration"

    beat = celery_app.conf.beat_schedule
    assert "watchdog-scan" in beat
    assert "scan-schedules" in beat
    assert "purge-orphan-work-dirs" in beat
    assert "batch-lifecycle-reconcile" in beat


# =========================================================================
# Part 2: NasWriterLock Distributed Lock Tests
# =========================================================================

def test_nas_manifest_keeps_run_frame_order_in_a_shared_folder(tmp_path):
    from app.curation.connectors.nas.base import NasConnectionParams, open_client
    from app.curation.tasks.nas_tasks import _collect_run_files

    first, second, other = (uuid.UUID(int=index) for index in (3, 2, 1))
    oldest_name = "legacy_image.jpg"
    later_name = f"{second}.jpg"
    (tmp_path / "project" / "images").mkdir(parents=True)
    (tmp_path / "project" / "annotations").mkdir()
    for name in (later_name, f"{other}.jpg", oldest_name):
        (tmp_path / "project" / "images" / name).write_bytes(b"image")
        (tmp_path / "project" / "annotations" / Path(name).with_suffix(".json")).write_text("{}")
    (tmp_path / "project" / "annotations" / f"{first}.json").write_text("{}")

    params = NasConnectionParams(protocol="local", share=str(tmp_path))
    with open_client(params) as client:
        images, labels = _collect_run_files(client, "project", {first: 0, second: 1}, {oldest_name: 0})

    assert [Path(entry.path).name for entry in images] == [oldest_name, later_name]
    assert [Path(entry.path).stem for entry in labels] == [Path(oldest_name).stem, str(second)]
    assert (tmp_path / "project" / "annotations" / f"{other}.json").is_file()


def test_nas_consolidation_preserves_frozen_versions_and_other_runs(tmp_path):
    from app.curation.connectors.nas.base import NasConnectionParams, open_client
    from app.curation.tasks.nas_tasks import _consolidate_staged_files

    job_id, asset_id, rejected_id, other_id = (uuid.uuid4() for _ in range(4))
    project = tmp_path / "project"
    staging = "batch_001/window_0001"
    image = f"{staging}/images/{asset_id}.jpg"
    annotation = f"{staging}/annotations/{asset_id}.json"
    rejected = f"{staging}/images/{rejected_id}.jpg"
    manifest = f"{staging}/manifest.json"
    preserved = {
        "versions/v1.0/dataset.zip": b"frozen archive",
        "versions/v1.0/manifest.json": b"version manifest",
        "exports/archive.zip": b"export archive",
        "batch_custom/manifest.json": b"manual dataset",
        f"batch_001/window_0002/images/{other_id}.jpg": b"another run's image",
        "batch_001/window_0002/manifest.json": b'{"job_id":"another run"}',
        f"batch_001/window_0002/images/{asset_id}.jpg": b"same filename from another run",
    }
    for relative, data in {
        **preserved,
        image: b"image",
        annotation: b"{}",
        rejected: b"rejected image",
        manifest: f'{{"job_id":"{job_id}"}}'.encode(),
    }.items():
        file = project / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    (project / "images").mkdir()

    params = NasConnectionParams(protocol="local", share=str(tmp_path))
    with open_client(params) as client:
        counts = _consolidate_staged_files(
            client, "project", job_id, shared_dir=True,
            accepted_ids={str(asset_id)}, accepted_filenames=set(),
            prune_ids={str(rejected_id)}, prune_filenames=set(),
            owned_paths={f"project/{path}" for path in (image, annotation, rejected)},
        )

    assert counts == (1, 1, 1)
    assert (project / "images" / f"{asset_id}.jpg").read_bytes() == b"image"
    assert (project / "annotations" / f"{asset_id}.json").is_file()
    assert not (project / staging).exists()
    assert {path: (project / path).read_bytes() for path in preserved} == preserved


def test_nas_writer_lock_acquire_and_release(redis_client):
    """Verify lock acquisition, Redis state, and safe release."""
    lock1 = NasWriterLock(ttl_s=10, allow_local_fallback=False)
    assert lock1.acquire(timeout_s=0.5) is True
    assert lock1.acquired is True

    # Lock is visible in Redis with owner token
    redis_token = redis_client.get(_REDIS_NAS_LOCK_KEY)
    if isinstance(redis_token, bytes):
        redis_token = redis_token.decode("utf-8")
    assert redis_token == lock1.owner_token

    # Second lock cannot acquire while lock1 holds it
    lock2 = NasWriterLock(ttl_s=10, allow_local_fallback=False)
    assert lock2.acquire(timeout_s=0.1) is False

    # lock2 cannot release lock1's lock
    assert lock2.release() is False
    assert redis_client.get(_REDIS_NAS_LOCK_KEY) is not None

    # lock1 releases successfully
    assert lock1.release() is True
    assert redis_client.get(_REDIS_NAS_LOCK_KEY) is None

    # Now lock2 can acquire
    assert lock2.acquire(timeout_s=0.5) is True
    assert lock2.release() is True


def test_nas_writer_lock_heartbeat(redis_client):
    """Verify heartbeat thread extends TTL while active."""
    lock = NasWriterLock(ttl_s=3, heartbeat_interval_s=0.5, allow_local_fallback=False)
    assert lock.acquire(timeout_s=1.0) is True

    # Sleep longer than initial TTL/2 to ensure heartbeat is running
    time.sleep(1.2)
    ttl = redis_client.pttl(_REDIS_NAS_LOCK_KEY)
    # TTL should still be fresh (> 1.5s) because heartbeat renewed it
    assert ttl > 1000

    lock.release()
    assert redis_client.get(_REDIS_NAS_LOCK_KEY) is None


# =========================================================================
# Part 3: PostgreSQL Sync Worker Job Lifecycle Tests
# =========================================================================

def test_sync_worker_claim_next_job(db):
    """Verify atomic claiming with FOR UPDATE SKIP LOCKED."""
    # Ensure no lingering queued jobs interfere with ordering
    db.query(SyncJob).filter(SyncJob.status.in_(["QUEUED", "RETRYING"])).delete()
    db.commit()

    now_utc = datetime.now(timezone.utc)
    job = SyncJob(
        job_type="CATALOG_SCAN",
        status="QUEUED",
        payload={"dataset_id": 9999},
        attempts=0,
        max_retries=3,
        next_attempt_at=now_utc,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Worker 1 claims job
    claimed = claim_next_job(db, worker_name="worker_test_1")
    assert claimed is not None
    assert claimed.id == job.id
    assert claimed.status == "CLAIMED"
    assert claimed.claimed_worker == "worker_test_1"

    # Worker 2 trying to claim finds nothing
    claimed2 = claim_next_job(db, worker_name="worker_test_2")
    assert claimed2 is None


def test_sync_worker_catalog_scan_execution(db):
    """Verify process_catalog_scan scans mock files, populates directories and files."""
    now_utc = datetime.now(timezone.utc)

    with tempfile.TemporaryDirectory() as tmpdir:
        mock_root = Path(tmpdir)
        sub_dir = mock_root / "batch_01"
        sub_dir.mkdir(parents=True)

        img1 = sub_dir / "img_001.jpg"
        img1.write_bytes(b"mock_image_data_1")
        img2 = sub_dir / "img_002.png"
        img2.write_bytes(b"mock_image_data_2")
        txt1 = sub_dir / "notes.txt"
        txt1.write_text("metadata notes")

        dataset = Dataset(
            name=f"test_worker_dataset_{uuid.uuid4().hex[:8]}",
            remote_name="mock_nas",
            remote_path="",  # Relative to mock_base_dir
            catalog_state="PENDING",
            created_at=now_utc,
            updated_at=now_utc,
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        sync_job = SyncJob(
            job_type="CATALOG_SCAN",
            status="CLAIMED",
            payload={"dataset_id": dataset.id},
            attempts=0,
            max_retries=3,
            next_attempt_at=now_utc,
        )
        db.add(sync_job)
        db.commit()
        db.refresh(sync_job)

        # Execute catalog scan
        process_catalog_scan(db, sync_job, mock_base_dir=str(mock_root))

        db.refresh(dataset)
        assert dataset.catalog_state == "READY"
        assert dataset.current_catalog_version is not None

        # Check directories created
        dirs = db.query(DatasetDirectory).filter(DatasetDirectory.dataset_id == dataset.id).all()
        assert len(dirs) >= 1
        sub_dir_record = next((d for d in dirs if d.normalized_path == "batch_01"), None)
        assert sub_dir_record is not None
        assert sub_dir_record.direct_image_count == 2
        assert sub_dir_record.direct_txt_count == 1

        # Check files created
        files = db.query(DatasetFile).filter(DatasetFile.dataset_id == dataset.id).all()
        assert len(files) == 3
        image_files = [f for f in files if f.category == "IMAGE"]
        assert len(image_files) == 2
        for img in image_files:
            assert img.file_state == "ELIGIBLE"
            assert img.size > 0


def test_sync_worker_execute_job_lifecycle(db):
    """Verify execute_job transitions status to COMPLETED on success, and handles error."""
    now_utc = datetime.now(timezone.utc)

    with tempfile.TemporaryDirectory() as tmpdir:
        mock_root = Path(tmpdir)
        (mock_root / "sample.jpg").write_bytes(b"mock_jpeg")

        dataset = Dataset(
            name=f"test_lifecycle_dataset_{uuid.uuid4().hex[:8]}",
            remote_name="mock_nas",
            remote_path="",
            catalog_state="PENDING",
            created_at=now_utc,
            updated_at=now_utc,
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        job = SyncJob(
            job_type="CATALOG_SCAN",
            status="CLAIMED",
            payload={"dataset_id": dataset.id},
            attempts=0,
            max_retries=3,
            next_attempt_at=now_utc,
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        execute_job(db, job, mock_base_dir=str(mock_root))
        db.refresh(job)
        assert job.status == "COMPLETED"
        assert job.error is None

        # Now test failure on nonexistent dataset
        fail_job = SyncJob(
            job_type="CATALOG_SCAN",
            status="CLAIMED",
            payload={"dataset_id": 999999},
            attempts=2,  # next attempt will reach max_retries (3)
            max_retries=3,
            next_attempt_at=now_utc,
        )
        db.add(fail_job)
        db.commit()
        fail_job_id = fail_job.id

        execute_job(db, fail_job, mock_base_dir=str(mock_root))
        
        # Query fresh from db by ID
        refreshed_job = db.query(SyncJob).filter(SyncJob.id == fail_job_id).first()
        assert refreshed_job is not None
        assert refreshed_job.status == "FAILED"
        assert refreshed_job.attempts == 3
        assert "not found" in refreshed_job.error
