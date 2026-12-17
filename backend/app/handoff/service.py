"""Service for moving completed collection runs into annotation."""

import logging
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.annotation.models import AuditEvent, Dataset
from app.core.config import get_settings
from app.curation.db.models.job import Job
from app.curation.domain.enums import JobStatus
from app.handoff.models import DatasetSource
from app.project.models import Project
from app.core.slugify import job_folder_name

logger = logging.getLogger(__name__)


def send_job_to_annotation(
    db: Session,
    job_id: uuid.UUID,
    current_user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Attach a completed run to its annotation dataset and queue preparation."""
    job = db.query(Job).filter(Job.id == job_id).with_for_update().first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Sourcing job {job_id} not found")

    link = get_job_handoff_status(db, job_id)
    is_new = link is None
    if link:
        dataset = db.get(Dataset, link.dataset_id)
    else:
        if job.status not in (JobStatus.COMPLETED, JobStatus.COMPLETED_PARTIAL):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Collection must finish before annotation preparation.")

        settings = get_settings()
        project = None
        if job.project_id:
            project = db.query(Project).filter(Project.id == job.project_id).with_for_update().one()
        name = f"project-{project.id}" if project else job_folder_name(job.name, job.id)
        dataset = db.query(Dataset).filter(Dataset.name == name).first() if project else None

        if dataset is None:
            base_name = name
            counter = 1
            while db.query(Dataset.id).filter(Dataset.name == name).first() is not None:
                name = f"{base_name}-{counter}"
                counter += 1
            dataset_root = Path("/data") / settings.dataset_root
            dataset = Dataset(
                name=name,
                title=f"{project.name[:242]} Dataset Pool" if project else (job.name or f"Job {str(job.id)[:8]}"),
                remote_name=settings.default_remote_name,
                remote_path=str(dataset_root / name),
                catalog_state="SCANNING",
                project_status="ACTIVE",
                project_id=job.project_id,
            )
            db.add(dataset)
            db.flush()

        link = DatasetSource(dataset_id=dataset.id, job_id=job_id, created_by=current_user_id)
        db.add(link)
        if current_user_id:
            db.add(AuditEvent(
                user_id=current_user_id,
                action="JOB_HANDOFF_TO_ANNOTATION",
                resource_type="dataset",
                resource_id=str(dataset.id),
                details={"job_id": str(job_id), "dataset_name": dataset.name},
            ))

    result = {
        "status": "ok",
        "is_new": is_new,
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "job_id": job_id,
        "catalog_scan_job_id": None,
    }
    if not is_new and link.preparation_status != "ERROR":
        db.commit()
        return {**result, "message": f"Annotation preparation is {link.preparation_status.lower()}."}

    link.preparation_status = "QUEUED"
    if not dataset.current_catalog_version:
        dataset.catalog_state = "SCANNING"
    db.commit()

    try:
        from app.curation.tasks.filtering_tasks import auto_annotate_dataset_task

        auto_annotate_dataset_task.delay(str(job_id), result["dataset_id"])
    except Exception as exc:
        logger.exception("Could not queue annotation preparation for job %s", job_id)
        db.refresh(link, with_for_update=True)
        if link.preparation_status == "QUEUED":
            link.preparation_status = "ERROR"
            dataset = db.get(Dataset, result["dataset_id"])
            if not dataset.current_catalog_version:
                dataset.catalog_state = "ERROR"
        db.commit()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Could not queue annotation preparation. Retry the handoff.") from exc

    return {**result, "message": "Annotation preparation queued."}


def get_job_handoff_status(db: Session, job_id: uuid.UUID) -> Optional[DatasetSource]:
    return db.query(DatasetSource).filter(DatasetSource.job_id == job_id).order_by(DatasetSource.id).first()
