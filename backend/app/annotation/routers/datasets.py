from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import exists, and_, or_, func
from app.annotation.database import get_db
from app.annotation.models import (
    Dataset,
    DatasetDirectory,
    DatasetFile,
    Assignment,
    AssignmentItem,
    ActiveImageClaim,
    AnnotationSubmission,
    BackgroundDeclaration,
    SyncJob,
    User,
    AuditEvent,
)
from app.annotation.schemas import DatasetCreate, DatasetOut, DatasetDirectoryOut, DatasetFileOut
from app.annotation.config import settings
from app.annotation.dependencies import require_role
from app.annotation.assignment_service import restore_and_cleanup_dataset

router = APIRouter(prefix="/datasets", tags=["Datasets & Catalog"])


@router.get("/overview")
def get_datasets_overview(
    current_user: User = Depends(require_role(["ADMIN", "MANAGER"])),
    db: Session = Depends(get_db),
):
    """Return aggregated annotation metrics, per-dataset summaries with assignments, and pending approvals."""
    total_projects = db.query(Dataset).count()
    total_images = db.query(DatasetFile).filter(DatasetFile.category == "IMAGE").count()
    assigned_images = db.query(ActiveImageClaim).count()
    completed_states = [
        "VERIFIED_COMPLETE",
        "COMPLETED",
        "SUBMITTED",
        "UPLOAD_PENDING",
        "BACKGROUND_DECLARED",
        "BACKGROUND_REVIEW",
        "BACKGROUND_APPROVED",
    ]
    completed_images = (
        db.query(AssignmentItem).filter(AssignmentItem.item_state.in_(completed_states)).count()
    )
    available_images = max(0, total_images - assigned_images - completed_images)

    stats = {
        "total_projects": total_projects,
        "total_images": total_images,
        "available_images": available_images,
        "assigned_images": assigned_images,
        "completed_images": completed_images,
        "active_assignments": db.query(Assignment)
        .filter(Assignment.status.in_(["READY", "IN_PROGRESS", "PREPARING"]))
        .count(),
        "verified_complete": completed_images,
        "in_progress": db.query(AssignmentItem)
        .filter(AssignmentItem.item_state.in_(["PENDING", "DOWNLOADING", "ANNOTATING"]))
        .count(),
        "review_count": db.query(AssignmentItem)
        .filter(AssignmentItem.item_state.in_(["FAILED", "CONFLICT"]))
        .count(),
        "active_annotators": db.query(User)
        .filter(User.role == "ANNOTATOR", User.is_active.is_(True))
        .count(),
    }

    users_map = {u.id: u.username for u in db.query(User).all()}
    datasets = db.query(Dataset).order_by(Dataset.id.desc()).all()

    projects = []
    for ds in datasets:
        ds_total = (
            db.query(DatasetFile)
            .filter(DatasetFile.dataset_id == ds.id, DatasetFile.category == "IMAGE")
            .count()
        )
        ds_assigned = (
            db.query(func.count(ActiveImageClaim.file_id))
            .join(DatasetFile, ActiveImageClaim.file_id == DatasetFile.id)
            .filter(DatasetFile.dataset_id == ds.id)
            .scalar()
            or 0
        )
        ds_completed = (
            db.query(func.count(AssignmentItem.id))
            .join(DatasetFile, AssignmentItem.file_id == DatasetFile.id)
            .filter(
                DatasetFile.dataset_id == ds.id,
                AssignmentItem.item_state.in_(completed_states),
            )
            .scalar()
            or 0
        )
        ds_available = max(0, ds_total - ds_assigned - ds_completed)
        progress = int((ds_completed / ds_total) * 100) if ds_total > 0 else 0

        project_assignments = []
        for a in ds.assignments:
            comp_cnt = (
                db.query(func.count(AssignmentItem.id))
                .filter(
                    AssignmentItem.assignment_id == a.id,
                    AssignmentItem.item_state.in_(completed_states),
                )
                .scalar()
                or 0
            )
            a_progress = int((comp_cnt / a.allocated_count) * 100) if a.allocated_count > 0 else 0
            project_assignments.append(
                {
                    "id": a.id,
                    "directory_scope": a.directory_scope,
                    "scope_type": a.scope_type,
                    "annotator_id": a.annotator_id,
                    "annotator_username": users_map.get(a.annotator_id, f"User #{a.annotator_id}"),
                    "allocated_count": a.allocated_count,
                    "completed_count": comp_cnt,
                    "progress_percent": a_progress,
                    "status": a.status,
                    "created_at": a.created_at,
                }
            )

        pending_count = sum(
            1 for a in ds.assignments if a.status in ("SUBMITTED_FOR_REVIEW", "COMPLETION_REQUESTED")
        )
        is_fully_completed = bool(progress == 100 and ds_total > 0 and ds_available == 0)
        proj_status = "COMPLETED" if is_fully_completed else (ds.project_status or "ACTIVE")

        projects.append(
            {
                "id": ds.id,
                "project_id": str(ds.project_id) if ds.project_id else None,
                "title": ds.title or ds.name.replace("_", " ").title(),
                "name": ds.name,
                "description": ds.description,
                "assigned_under": ds.assigned_under or "admin",
                "project_status": proj_status,
                "remote_name": ds.remote_name,
                "remote_path": ds.remote_path,
                "catalog_state": ds.catalog_state,
                "created_at": ds.created_at,
                "total_images": ds_total,
                "available_images": ds_available,
                "assigned_images": ds_assigned,
                "completed_images": ds_completed,
                "progress_percent": progress,
                "assignment_count": len(project_assignments),
                "pending_completion_count": pending_count,
                "assignments": project_assignments,
            }
        )

    pending_completions_rows = (
        db.query(Assignment)
        .filter(Assignment.status.in_(["SUBMITTED_FOR_REVIEW", "COMPLETION_REQUESTED"]))
        .order_by(Assignment.updated_at.desc())
        .all()
    )
    ds_map = {d.id: d.title or d.name for d in datasets}
    pending_completions = [
        {
            "id": a.id,
            "dataset_id": a.dataset_id,
            "dataset_title": ds_map.get(a.dataset_id, f"Dataset #{a.dataset_id}"),
            "annotator_id": a.annotator_id,
            "annotator_username": users_map.get(a.annotator_id, f"User #{a.annotator_id}"),
            "allocated_count": a.allocated_count,
            "directory_scope": a.directory_scope,
            "scope_type": a.scope_type,
            "created_at": a.created_at,
        }
        for a in pending_completions_rows
    ]

    return {
        "stats": stats,
        "projects": projects,
        "pending_completions": pending_completions,
        "default_remote": settings.DEFAULT_REMOTE_NAME,
    }


@router.get("", response_model=List[DatasetOut])
def list_datasets(
    current_user: User = Depends(require_role(["ADMIN", "MANAGER", "ANNOTATOR"])),
    db: Session = Depends(get_db),
):
    return db.query(Dataset).order_by(Dataset.id.asc()).all()


@router.post("", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
def register_dataset(
    req: DatasetCreate,
    current_user: User = Depends(require_role(["ADMIN", "MANAGER"])),
    db: Session = Depends(get_db),
):
    existing = db.query(Dataset).filter(Dataset.name == req.name).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset name already exists")

    remote_name = (req.remote_name or "").strip() or settings.DEFAULT_REMOTE_NAME
    remote_path = req.remote_path.strip()

    ds = Dataset(
        title=(req.title or "").strip() or req.name.replace("_", " ").title(),
        name=req.name.strip(),
        description=(req.description or "").strip() or None,
        assigned_under=(req.assigned_under or "").strip() or current_user.username,
        project_status=(req.project_status or "ACTIVE").strip(),
        remote_name=remote_name,
        remote_path=remote_path,
        catalog_state="SCANNING" if req.auto_scan else "IDLE",
    )
    db.add(ds)
    db.flush()

    if req.auto_scan:
        job = SyncJob(
            job_type="CATALOG_SCAN",
            status="QUEUED",
            payload={"dataset_id": ds.id},
        )
        db.add(job)

    audit = AuditEvent(
        user_id=current_user.id,
        action="DATASET_REGISTERED",
        resource_type="dataset",
        resource_id=str(ds.id),
        details={"name": ds.name, "remote_path": ds.remote_path, "auto_scan": req.auto_scan},
    )
    db.add(audit)
    db.commit()
    db.refresh(ds)
    return ds


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(
    dataset_id: int,
    current_user: User = Depends(require_role(["ADMIN", "MANAGER", "ANNOTATOR"])),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    return ds


@router.delete("/{dataset_id}")
def delete_dataset(
    dataset_id: int,
    current_user: User = Depends(require_role(["ADMIN", "MANAGER"])),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    title = ds.title or ds.name
    # 1. Restore all staged images from annotator workspaces back to the original dataset directory structure on NAS
    try:
        restore_and_cleanup_dataset(db, dataset_id)
    except Exception as r_err:
        pass

    # 2. Cascade delete all related assignments, submissions, claims, items, files, directories, and sync jobs
    assignments = db.query(Assignment).filter(Assignment.dataset_id == dataset_id).all()
    assignment_ids = [a.id for a in assignments]
    files = db.query(DatasetFile).filter(DatasetFile.dataset_id == dataset_id).all()
    file_ids = [f.id for f in files]

    if assignment_ids or file_ids:
        conds_sub = []
        conds_bg = []
        conds_claim = []
        if assignment_ids:
            conds_sub.append(AnnotationSubmission.assignment_id.in_(assignment_ids))
            conds_bg.append(BackgroundDeclaration.assignment_id.in_(assignment_ids))
            conds_claim.append(ActiveImageClaim.assignment_id.in_(assignment_ids))
        if file_ids:
            conds_sub.append(AnnotationSubmission.file_id.in_(file_ids))
            conds_bg.append(BackgroundDeclaration.file_id.in_(file_ids))
            conds_claim.append(ActiveImageClaim.file_id.in_(file_ids))

        if conds_sub:
            db.query(AnnotationSubmission).filter(or_(*conds_sub)).delete(synchronize_session=False)
        if conds_bg:
            db.query(BackgroundDeclaration).filter(or_(*conds_bg)).delete(synchronize_session=False)
        if conds_claim:
            db.query(ActiveImageClaim).filter(or_(*conds_claim)).delete(synchronize_session=False)

    if assignment_ids:
        db.query(AssignmentItem).filter(AssignmentItem.assignment_id.in_(assignment_ids)).delete(synchronize_session=False)
        db.query(Assignment).filter(Assignment.id.in_(assignment_ids)).delete(synchronize_session=False)

    db.query(DatasetFile).filter(DatasetFile.dataset_id == dataset_id).delete(synchronize_session=False)
    db.query(DatasetDirectory).filter(DatasetDirectory.dataset_id == dataset_id).delete(synchronize_session=False)

    all_jobs = db.query(SyncJob).all()
    for j in all_jobs:
        if isinstance(j.payload, dict) and j.payload.get("dataset_id") == dataset_id:
            db.delete(j)

    try:
        db.delete(ds)
    except Exception:
        db.query(Dataset).filter(Dataset.id == dataset_id).delete(synchronize_session=False)

    try:
        audit = AuditEvent(
            user_id=current_user.id,
            action="PROJECT_DELETED",
            resource_type="dataset",
            resource_id=str(dataset_id),
            details={"title": title, "name": getattr(ds, "name", "dataset")},
        )
        db.add(audit)
    except Exception:
        pass

    db.commit()
    return {"message": f"Project '{title}' and all associated assignments deleted successfully"}


@router.post("/{dataset_id}/scan")
def trigger_catalog_scan(
    dataset_id: int,
    current_user: User = Depends(require_role(["ADMIN", "MANAGER"])),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    job = SyncJob(
        job_type="CATALOG_SCAN",
        status="QUEUED",
        payload={"dataset_id": ds.id},
    )
    db.add(job)
    ds.catalog_state = "SCANNING"
    db.commit()
    return {"message": "Catalog scan enqueued", "job_id": job.id}


@router.get("/{dataset_id}/directories", response_model=List[DatasetDirectoryOut])
def list_dataset_directories(
    dataset_id: int,
    parent_path: Optional[str] = None,
    current_user: User = Depends(require_role(["ADMIN", "MANAGER", "ANNOTATOR"])),
    db: Session = Depends(get_db),
):
    query = db.query(DatasetDirectory).filter(DatasetDirectory.dataset_id == dataset_id)
    if parent_path is not None:
        query = query.filter(DatasetDirectory.parent_path == parent_path)
    return query.order_by(DatasetDirectory.normalized_path.asc()).all()


@router.get("/{dataset_id}/files", response_model=List[DatasetFileOut])
def list_dataset_files(
    dataset_id: int,
    category: Optional[str] = None,
    state: Optional[str] = None,
    limit: int = Query(default=100, le=1000),
    offset: int = 0,
    current_user: User = Depends(require_role(["ADMIN", "MANAGER", "ANNOTATOR"])),
    db: Session = Depends(get_db),
):
    query = db.query(DatasetFile).filter(DatasetFile.dataset_id == dataset_id)
    if category:
        query = query.filter(DatasetFile.category == category.upper())
    if state:
        query = query.filter(DatasetFile.file_state == state)
    return query.order_by(DatasetFile.id.asc()).offset(offset).limit(limit).all()


@router.get("/{dataset_id}/files/{file_id}/file")
def get_dataset_file_content(
    dataset_id: int,
    file_id: int,
    current_user: User = Depends(require_role(["ADMIN", "MANAGER", "ANNOTATOR"])),
    db: Session = Depends(get_db),
):
    f = db.query(DatasetFile).filter(DatasetFile.dataset_id == dataset_id, DatasetFile.id == file_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")

    import mimetypes
    from pathlib import Path
    from fastapi.responses import FileResponse

    file_path = Path("/data/datasets") / ds.name / f.normalized_path
    if not file_path.exists():
        file_path = Path("/tmp/nas_annotation_mock/data/datasets") / ds.name / f.normalized_path
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on storage")

    media_type, _ = mimetypes.guess_type(f.basename)
    return FileResponse(file_path, media_type=media_type or "application/octet-stream")


@router.get("/{dataset_id}/eligible-count")
def get_eligible_count(
    dataset_id: int,
    scope: str = "",
    scope_type: str = "RECURSIVE",
    current_user: User = Depends(require_role(["ADMIN", "MANAGER"])),
    db: Session = Depends(get_db),
):
    norm_scope = scope.strip("/").strip()
    has_active_claim = exists().where(ActiveImageClaim.file_id == DatasetFile.id)
    is_already_complete = exists().where(
        and_(
            AssignmentItem.file_id == DatasetFile.id,
            AssignmentItem.item_state == "VERIFIED_COMPLETE",
        )
    )

    query = db.query(func.count(DatasetFile.id)).filter(
        DatasetFile.dataset_id == dataset_id,
        DatasetFile.category == "IMAGE",
        DatasetFile.file_state == "ELIGIBLE",
        ~has_active_claim,
        ~is_already_complete,
    )

    if norm_scope:
        if scope_type.upper() == "DIRECT":
            prefix = norm_scope + "/"
            query = query.filter(
                DatasetFile.normalized_path.startswith(prefix),
                ~DatasetFile.normalized_path.like(prefix + "%/%"),
            )
        else:
            query = query.filter(
                (DatasetFile.normalized_path == norm_scope) |
                (DatasetFile.normalized_path.startswith(norm_scope + "/"))
            )
    else:
        if scope_type.upper() == "DIRECT":
            query = query.filter(~DatasetFile.normalized_path.like("%/%"))

    available_count = query.scalar() or 0
    return {"dataset_id": dataset_id, "scope": norm_scope, "scope_type": scope_type, "eligible_count": available_count}


@router.post("/{dataset_id}/consolidate")
def consolidate_dataset_workspaces(
    dataset_id: int,
    current_user: User = Depends(require_role(["ADMIN", "MANAGER"])),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    from app.annotation.assignment_service import consolidate_dataset_completed_assignments
    res = consolidate_dataset_completed_assignments(db, dataset_id)
    return res

