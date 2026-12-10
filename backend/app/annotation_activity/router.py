"""Authenticated ingestion and scoped views for workstation revisions."""

from datetime import UTC, date, datetime, timedelta
from math import isfinite
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import AwareDatetime, BaseModel, Field, ValidationError
from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app.annotation.models import Assignment, AssignmentItem, Dataset
from app.annotation_activity.models import AnnotationActivity
from app.auth.models import Device
from app.core.security import verify_password
from app.project.models import Project
from app.reporting.router import ReportDB, ReportUser, scope
from app.reporting.service import bounds, reporting_zone, rows
from app.workers.sync_worker.transfer import validate_xanylabeling_schema

router = APIRouter(prefix="/api/v1/annotation-activity", tags=["Annotation activity"])


DatabaseID = Annotated[int, Field(gt=0, le=2**63 - 1)]


class Revision(BaseModel):
    event_id: UUID
    event_type: Literal["JSON_CREATED", "JSON_MODIFIED"]
    annotator_id: DatabaseID
    device_id: str = Field(min_length=1, max_length=128)
    project_id: UUID | None = None
    assignment_id: DatabaseID
    image_id: DatabaseID
    lease_generation: DatabaseID
    annotation_version: DatabaseID
    file_checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    annotation_metadata: dict = Field(default_factory=dict)
    event_timestamp: AwareDatetime


class SyncRequest(BaseModel):
    events: list[Revision] = Field(min_length=1, max_length=50)


def valid_shape(shape, task_type):
    if not isinstance(shape, dict):
        return False
    points = shape.get("points")
    if not isinstance(points, list) or not all(
        isinstance(point, list)
        and len(point) == 2
        and all(
            type(value) in (float, int) and abs(value) <= 1e9 and isfinite(value)
            for value in point
        )
        for point in points
    ):
        return False
    shape_type = shape.get("shape_type")
    if task_type == "OBJECT_DETECTION":
        return (
            shape_type == "rectangle"
            and len(points) == 2
            and all(a != b for a, b in zip(*points, strict=True))
        )
    if task_type in ("INSTANCE_SEGMENTATION", "SEMANTIC_SEGMENTATION"):
        return shape_type == "polygon" and len({tuple(point) for point in points}) >= 3
    if task_type == "KEYPOINT_POSE":
        return shape_type == "point" and len(points) == 1
    if task_type == "OCR":
        flags = shape.get("flags")
        transcription = shape.get("description") or (
            flags.get("text") if isinstance(flags, dict) else None
        )
        return (
            len(points) >= 2
            and isinstance(transcription, str)
            and bool(transcription.strip())
        )
    return bool(points)


def validate_metadata(metadata, task_type, target_labels):
    """Validate the submitted shape summary and leave final review to the workflow."""
    shapes = metadata.get("shapes")
    flags = metadata.get("flags")
    if not isinstance(shapes, list) or not isinstance(flags, dict):
        return False, {"shape_count": None, "validation": "metadata_unavailable"}
    try:
        valid, _ = validate_xanylabeling_schema(
            {"shapes": shapes, "flags": flags}, task_type
        )
    except (TypeError, ValueError, AttributeError):
        valid = False
    if task_type == "IMAGE_CLASSIFICATION":
        positive = any(
            value is True
            and (key in target_labels if target_labels else key != "task_type")
            for key, value in flags.items()
        )
    else:
        positive = bool(shapes) and all(
            valid_shape(shape, task_type) for shape in shapes
        )
    ready = valid and positive
    return ready, {
        "shape_count": len(shapes),
        "task_type": task_type,
        "validation": "ready" if ready else "needs_review",
    }


class EventReceipt(BaseModel):
    event_id: UUID
    status: Literal["accepted", "duplicate", "rejected"]
    reason: str | None
    expected_version: int | None


class ActivityReceipt(BaseModel):
    results: list[EventReceipt]


@router.post(
    "/sync",
    response_model=ActivityReceipt,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["events"],
                        "properties": {
                            "events": {
                                "type": "array",
                                "minItems": 1,
                                "maxItems": 50,
                                "items": Revision.model_json_schema(),
                            }
                        },
                    }
                }
            },
        }
    },
    responses={
        403: {"description": "Unverified device or another annotator"},
        409: {"description": "Concurrent conflict. Retry the batch"},
        413: {"description": "Request exceeds 512 KiB"},
        422: {"description": "Invalid event schema"},
    },
)
async def sync(
    request: Request,
    db: ReportDB,
    user: ReportUser,
    device_token: Annotated[str, Header(alias="X-Device-Token", max_length=128)],
):
    """Ingest one enrolled workstation's revisions. Versions start at one per device,
    assignment, image, and lease. A version gap returns the expected version.
    Partial success is reported per event. Retry with the original event IDs.
    """
    # Bound the request while reading it, including chunked uploads.
    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > 512 * 1024:
            raise HTTPException(413, "Activity batch exceeds 512 KiB")
    try:
        body = SyncRequest.model_validate_json(chunks)
    except ValidationError as exc:
        raise HTTPException(422, "Invalid activity batch") from exc
    return await run_in_threadpool(ingest, db, user.id, device_token, body.events)


def ingest(db, user_id, device_token, events):
    identifiers = {event.device_id for event in events}
    if len(identifiers) != 1 or any(event.annotator_id != user_id for event in events):
        raise HTTPException(
            403,
            "Activity must belong to the authenticated annotator and one enrolled device",
        )
    device = db.scalar(
        select(Device)
        .where(
            Device.device_identifier == next(iter(identifiers)),
            Device.user_id == user_id,
            Device.is_active.is_(True),
        )
        .with_for_update()
    )
    if not device or not verify_password(device_token, device.token_hash):
        raise HTTPException(403, "Device enrollment could not be verified")

    pairs = {(event.assignment_id, event.image_id) for event in events}
    assignments = {
        (item.assignment_id, item.file_id): (
            assignment,
            dataset,
            task_type,
            target_labels,
        )
        for item, assignment, dataset, task_type, target_labels in db.execute(
            select(
                AssignmentItem,
                Assignment,
                Dataset,
                Project.task_type,
                Project.target_labels,
            )
            .join(Assignment, Assignment.id == AssignmentItem.assignment_id)
            .join(Dataset, Dataset.id == Assignment.dataset_id)
            .outerjoin(Project, Project.id == Dataset.project_id)
            .where(
                tuple_(AssignmentItem.assignment_id, AssignmentItem.file_id).in_(pairs),
                Assignment.annotator_id == user_id,
            )
            .with_for_update(read=True, of=Assignment)
            .order_by(Assignment.id, AssignmentItem.file_id)
        )
    }
    keys = {(e.assignment_id, e.image_id, e.lease_generation) for e in events}
    stream = (
        AnnotationActivity.assignment_id,
        AnnotationActivity.file_id,
        AnnotationActivity.lease_generation,
    )
    latest = {
        (row.assignment_id, row.file_id, row.lease_generation): row
        for row in db.scalars(
            select(AnnotationActivity)
            .where(AnnotationActivity.device_id == device.id, tuple_(*stream).in_(keys))
            .distinct(*stream)
            .order_by(*stream, AnnotationActivity.version.desc())
        )
    }
    known = {
        row.id: row
        for row in db.scalars(
            select(AnnotationActivity).where(
                AnnotationActivity.id.in_([event.event_id for event in events])
            )
        )
    }
    result = []
    pending = []
    now = datetime.now(UTC)
    for event in sorted(
        events,
        key=lambda row: (
            row.assignment_id,
            row.image_id,
            row.lease_generation,
            row.annotation_version,
        ),
    ):
        status = "rejected"
        reason = None
        previous = known.get(event.event_id)
        context = assignments.get((event.assignment_id, event.image_id))
        key = (event.assignment_id, event.image_id, event.lease_generation)
        head = latest.get(key)
        expected = head.version + 1 if head else 1
        if previous:
            status = (
                "duplicate"
                if (
                    previous.device_id == device.id
                    and previous.annotator_id == user_id
                    and previous.assignment_id == event.assignment_id
                    and previous.file_id == event.image_id
                    and previous.project_id == event.project_id
                    and previous.lease_generation == event.lease_generation
                    and previous.version == event.annotation_version
                    and previous.event_type == event.event_type
                    and previous.event_at == event.event_timestamp
                    and previous.checksum == event.file_checksum
                )
                else "rejected"
            )
            reason = "event_id_conflict" if status == "rejected" else None
        elif not context or context[1].project_id != event.project_id:
            reason = "assignment_image_or_project_mismatch"
        elif (
            context[0].lease_generation != event.lease_generation
            or context[0].status == "CANCELLED"
        ):
            reason = "stale_assignment"
        elif event.event_timestamp > now + timedelta(minutes=5) or (
            event.event_timestamp < context[0].created_at - timedelta(minutes=5)
            or (head and event.event_timestamp < head.event_at)
        ):
            reason = "invalid_timestamp"
        elif event.annotation_version != expected:
            reason = (
                "version_gap"
                if event.annotation_version > expected
                else "stale_version"
            )
        elif (head and head.checksum == event.file_checksum) or (
            head and event.event_type == "JSON_CREATED"
        ):
            reason = "unchanged_revision"
        else:
            ready, metadata = validate_metadata(
                event.annotation_metadata, context[2], context[3]
            )
            revision = AnnotationActivity(
                id=event.event_id,
                device_id=device.id,
                annotator_id=user_id,
                project_id=context[1].project_id,
                assignment_id=event.assignment_id,
                file_id=event.image_id,
                lease_generation=event.lease_generation,
                version=event.annotation_version,
                event_type=event.event_type,
                checksum=event.file_checksum,
                event_at=event.event_timestamp,
                received_at=now,
                ready=ready,
                annotation_metadata=metadata,
            )
            values = {
                column.name: getattr(revision, column.name)
                for column in AnnotationActivity.__table__.columns
            }
            pending.append(values)
            status = "accepted"
            known[revision.id] = revision
            latest[key] = revision
        result.append(
            {
                "event_id": str(event.event_id),
                "status": status,
                "reason": reason,
                "expected_version": expected if reason == "version_gap" else None,
            }
        )
    try:
        if pending:
            db.execute(insert(AnnotationActivity.__table__), pending)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            409, "Concurrent activity conflict. Retry the original batch"
        ) from exc
    return {"results": result}


FILTER = """
    AND (:project IS NULL OR p.id = CAST(:project AS uuid))
    AND (:annotator IS NULL OR e.annotator_id = :annotator)
    AND (:owner IS NULL OR p.created_by = :owner)
"""


@router.get("")
def activity_feed(
    db: ReportDB,
    user: ReportUser,
    project_id: UUID | None = None,
    annotator_id: int | None = None,
    assignment_id: int | None = None,
    first: date | None = None,
    last: date | None = None,
    current_status: Annotated[str | None, Query(max_length=32)] = None,
    before: AwareDatetime | None = None,
    before_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    last = last or datetime.now(reporting_zone()).date()
    first = first or last
    if (
        first > last
        or (last - first).days > 365
        or (before is None) != (before_id is None)
    ):
        raise HTTPException(422, "Invalid activity period or pagination cursor")
    selected = scope(db, user, project_id, annotator_id)
    start, end = bounds(first, last)
    result = rows(
        db,
        """
        SELECT e.id, e.event_type, e.event_at, e.received_at, e.file_id AS image_id, e.assignment_id,
               e.version, e.ready, p.name AS project_name, u.username AS annotator_name,
               i.item_state AS current_status
        FROM annotation.annotation_activity e
        LEFT JOIN curation.projects p ON p.id = e.project_id
        LEFT JOIN annotation.users u ON u.id = e.annotator_id
        LEFT JOIN annotation.assignment_items i ON i.assignment_id = e.assignment_id AND i.file_id = e.file_id
        WHERE e.event_at >= :start AND e.event_at < :end
          AND (CAST(:assignment AS bigint) IS NULL OR e.assignment_id = :assignment)
          AND (CAST(:status AS text) IS NULL OR i.item_state = :status)
          AND (CAST(:before AS timestamptz) IS NULL OR (e.received_at,e.id) < (:before,CAST(:before_id AS uuid)))
    """
        + FILTER
        + " ORDER BY e.received_at DESC, e.id DESC LIMIT :limit",
        {
            **selected,
            "project": str(project_id) if project_id else None,
            "owner": selected.get("owner"),
            "assignment": assignment_id,
            "start": start,
            "end": end,
            "status": current_status,
            "before": before,
            "before_id": before_id,
            "limit": limit + 1,
        },
    )
    return {"events": result[:limit], "has_more": len(result) > limit}


@router.get("/images/{image_id}")
def timeline(
    image_id: int,
    db: ReportDB,
    user: ReportUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    selected = scope(db, user, None, None)
    args = {
        **selected,
        "owner": selected.get("owner"),
        "image": image_id,
        "limit": limit + 1,
        "offset": offset,
    }
    result = rows(
        db,
        """
        WITH lifecycle AS (
            SELECT e.id::text AS id, e.event_type, e.event_at, e.received_at, e.project_id,
                   e.assignment_id, e.annotator_id, e.version, e.checksum, e.ready,
                   e.annotation_metadata AS metadata
            FROM annotation.annotation_activity e WHERE e.file_id = :image
            UNION ALL
            SELECT 'audit-' || a.id, a.action, a.created_at, a.created_at,
                   CAST(a.details->>'project_id' AS uuid), a.resource_id::bigint,
                   (a.details->>'annotator_id')::bigint, NULL, NULL, NULL, a.details
            FROM annotation.audit_events a
            WHERE a.resource_type = 'REPORT_EVENT' AND a.details->>'file_id' = CAST(:image AS text)
            UNION ALL
            SELECT 'submission-' || s.id, 'SUBMITTED', s.created_at, s.created_at, d.project_id,
                   s.assignment_id, s.annotator_id, NULL, s.content_hash, NULL,
                   json_build_object('validation_state', s.validation_state)
            FROM annotation.annotation_submissions s
            JOIN annotation.assignments a ON a.id = s.assignment_id
            JOIN annotation.datasets d ON d.id = a.dataset_id
            WHERE s.file_id = :image AND s.created_at < (
                SELECT min(created_at) FROM annotation.audit_events
                WHERE resource_type = 'REPORT_EVENT' AND action = 'TRACKING_STARTED'
            )
        )
        SELECT e.*, p.name AS project_name, u.username AS annotator_name, i.item_state AS current_status
        FROM lifecycle e
        LEFT JOIN curation.projects p ON p.id = e.project_id
        LEFT JOIN annotation.users u ON u.id = e.annotator_id
        LEFT JOIN annotation.assignment_items i ON i.assignment_id = e.assignment_id AND i.file_id = :image
        WHERE true
    """
        + FILTER
        + " ORDER BY e.event_at DESC, e.version DESC NULLS LAST, e.id DESC LIMIT :limit OFFSET :offset",
        args,
    )
    return {
        "image_id": image_id,
        "events": result[:limit],
        "has_more": len(result) > limit,
    }


@router.get("/summary")
def summary(
    db: ReportDB,
    user: ReportUser,
    project_id: UUID | None = None,
    annotator_id: int | None = None,
    assignment_id: int | None = None,
    first: date | None = None,
    last: date | None = None,
    current_status: Annotated[str | None, Query(max_length=32)] = None,
):
    from app.reporting.service import ACTIVITY, SNAPSHOT

    last = last or datetime.now(reporting_zone()).date()
    first = first or last
    if first > last or (last - first).days > 365:
        raise HTTPException(422, "Invalid activity period")
    start, end = bounds(first, last)
    selected = scope(db, user, project_id, annotator_id)
    args = {
        **selected,
        "project": str(project_id) if project_id else None,
        "owner": selected.get("owner"),
        "start": start,
        "end": end,
        "assignment": assignment_id,
        "current_status": current_status,
    }
    return {"activity": rows(db, ACTIVITY, args), "snapshot": rows(db, SNAPSHOT, args)}
