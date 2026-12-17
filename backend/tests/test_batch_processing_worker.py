import uuid
from contextlib import nullcontext
from unittest.mock import Mock

import pytest
from celery.exceptions import Retry
from redis.exceptions import ConnectionError

from app.workers.celery_app import celery_app
from app.curation.tasks import batch_orchestration
from app.curation.domain.enums import JobStatus


@pytest.fixture
def batch_task(monkeypatch):
    lock = Mock()
    redis = Mock()
    redis.lock.return_value = lock
    run_batch = Mock()
    task = batch_orchestration.process_active_batch
    monkeypatch.setattr(batch_orchestration, "get_redis", lambda: redis)
    monkeypatch.setattr(batch_orchestration, "_process_active_batch", run_batch)
    monkeypatch.setattr(task, "retry", Mock(side_effect=Retry))
    return task, redis, lock, run_batch


def test_batch_task_uses_a_dedicated_queue():
    router = celery_app.amqp.router
    batch_route = router.route({}, batch_orchestration.process_active_batch.name)
    completion_route = router.route({}, "app.tasks.orchestration_tasks.on_source_finished")

    assert batch_route["queue"].name == "batch_processing"
    assert completion_route["queue"].name == "orchestration"


@pytest.mark.parametrize("lock_unavailable", [False, True])
def test_batch_task_retries_without_doing_work_when_lock_is_unavailable(batch_task, lock_unavailable):
    task, _, lock, run_batch = batch_task
    if lock_unavailable:
        lock.acquire.side_effect = ConnectionError("Redis unreachable")
    else:
        lock.acquire.return_value = False

    with pytest.raises(Retry):
        task.run(str(uuid.uuid4()))

    lock.acquire.assert_called_once_with(blocking=False)
    assert task.retry.call_args.kwargs["queue"] == "batch_processing"
    run_batch.assert_not_called()
    lock.release.assert_not_called()


def test_batch_task_releases_the_job_lock_after_processing_errors(batch_task):
    task, redis, lock, run_batch = batch_task
    job_id = uuid.uuid4()
    run_batch.side_effect = RuntimeError("Batch processing failed")

    with pytest.raises(RuntimeError, match="Batch processing failed"):
        task.run(str(job_id))

    assert redis.lock.call_args.args == (f"job:{job_id}:process_active_batch",)
    run_batch.assert_called_once_with(job_id)
    lock.release.assert_called_once_with()


def test_paused_job_skips_batch_processing_before_mutating_the_batch(monkeypatch):
    db = Mock()
    db.scalar.return_value = JobStatus.PAUSED
    orchestrator = Mock()
    monkeypatch.setattr(batch_orchestration, "session_scope", lambda: nullcontext(db))
    monkeypatch.setattr(batch_orchestration, "BatchOrchestrator", orchestrator)

    result = batch_orchestration._process_active_batch(uuid.uuid4())

    assert result["status"] == "skipped"
    orchestrator.assert_not_called()
    db.commit.assert_not_called()
