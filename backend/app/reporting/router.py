from datetime import date, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth.models import User
from app.core.config import get_settings
from app.core.permissions import get_current_user, normalize_role
from app.db.session import get_db
from app.project.models import Project
from app.reporting.export import render
from app.reporting.models import DailyReport
from app.reporting.service import build_report, reporting_zone

router = APIRouter(prefix="/api/v1/reports", tags=["Reports & Analytics"])
ADMIN_ROLES = {"SUPER_ADMIN", "ANNOTATION_MANAGER"}
ExportFormat = Literal["pdf", "xlsx", "csv"]
ReportType = Literal["management", "annotators", "projects", "summary"]
Comparison = Literal["previous_period", "week", "month"]


ReportDB = Annotated[Session, Depends(get_db)]
AuthenticatedUser = Annotated[User, Depends(get_current_user)]


def reporting_user(request: Request, user: AuthenticatedUser):
    # Private reports require an actual user session, not the shared legacy API key.
    if not (
        request.headers.get("Authorization", "").lower().strip().startswith("bearer ")
        or request.cookies.get(get_settings().session_cookie_name)
    ):
        raise HTTPException(401, "Sign in to view reports")
    return user


ReportUser = Annotated[User, Depends(reporting_user)]


def require_management(user: ReportUser):
    if normalize_role(user.role) not in ADMIN_ROLES:
        raise HTTPException(403, "Management report access required")
    return user


ManagementUser = Annotated[User, Depends(require_management)]


def scope(db, user, project_id, annotator_id):
    role = normalize_role(user.role)
    if role in ADMIN_ROLES:
        return {"project": project_id, "annotator": annotator_id}
    if role in {"DATA_ENGINEER", "PROJECT_MANAGER"}:
        if project_id and not db.scalar(
            select(Project.id).where(
                Project.id == project_id, Project.created_by == user.id
            )
        ):
            raise HTTPException(403, "Project report access denied")
        return {"project": project_id, "annotator": annotator_id, "owner": user.id}
    if annotator_id is not None and annotator_id != user.id:
        raise HTTPException(403, "Annotator report access denied")
    return {"project": project_id, "annotator": user.id}


def read_live(
    db,
    user,
    first,
    last,
    project_id,
    annotator_id,
    *,
    comparison: Comparison | None = None,
):
    now = datetime.now(reporting_zone())
    last = last or now.date()
    first = first or last
    if comparison == "week":
        last = now.date()
        first = last - timedelta(days=last.weekday())
    if comparison == "month":
        last = now.date()
        first = last.replace(day=1)
    if first > last or last > now.date() or (last - first).days > 365:
        raise HTTPException(
            422,
            "Choose a valid reporting period of at most 366 days ending today or earlier",
        )
    selected_scope = scope(db, user, project_id, annotator_id)
    report = build_report(db, first, last, **selected_scope, cutoff=now, trends=True)
    report["generated_at"] = now.isoformat()
    if comparison:
        from app.reporting.service import ACTIVITY, bounds, rows

        length = last - first + timedelta(days=1)
        previous_last = first - timedelta(days=1)
        previous_first = first - length
        if comparison == "week":
            previous_first = first - timedelta(days=7)
        if comparison == "month":
            previous_first = previous_last.replace(day=1)
        start, end = bounds(previous_first, previous_last)
        report["comparison_period"] = {
            "first": str(previous_first),
            "last": str(previous_last),
        }
        previous = rows(
            db,
            ACTIVITY,
            {
                "start": start,
                "end": end,
                "project": str(project_id) if project_id else None,
                "annotator": selected_scope.get("annotator"),
                "owner": selected_scope.get("owner"),
            },
        )
        report["previous_period"] = next(
            row for row in previous if row["level"] == "total"
        )
    return report


@router.get("/overview")
def overview(
    first: date | None = None,
    last: date | None = None,
    project_id: UUID | None = None,
    annotator_id: int | None = None,
    comparison: Comparison = "previous_period",
    *,
    db: ReportDB,
    user: ReportUser,
):
    return read_live(
        db, user, first, last, project_id, annotator_id, comparison=comparison
    )


def download(report, kind, report_type):
    body, mime = render(report, kind, report_type)
    return Response(
        body,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="datanexus-{report["first"]}-{report["last"]}.{kind}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/download")
def download_live(
    format: ExportFormat,
    report_type: ReportType = "management",
    first: date | None = None,
    last: date | None = None,
    project_id: UUID | None = None,
    annotator_id: int | None = None,
    *,
    db: ReportDB,
    user: ReportUser,
):
    return download(
        read_live(db, user, first, last, project_id, annotator_id), format, report_type
    )


@router.get("/history")
def history(
    before: date | None = None,
    limit: int = Query(30, ge=1, le=100),
    *,
    db: ReportDB,
    user: ManagementUser,
):
    result = db.execute(
        text("""
        SELECT report_date, generated_at, (totals.row->>'reporting_projects')::int AS projects,
               (totals.row->>'reporting_annotators')::int AS annotators
        FROM (
            SELECT report_date, generated_at, payload FROM annotation.daily_reports
            WHERE CAST(:before AS date) IS NULL OR report_date < :before
            ORDER BY report_date DESC LIMIT :limit
        ) page
        LEFT JOIN LATERAL (
            SELECT row FROM json_array_elements(page.payload->'activity') AS row
            WHERE row->>'level' = 'total'
        ) totals ON true
        ORDER BY report_date DESC
    """),
        {"before": before, "limit": limit},
    )
    return [dict(row) for row in result.mappings()]


class GenerateRequest(BaseModel):
    report_date: date
    regenerate: bool = False


@router.post("/generate", status_code=202)
def generate_report(body: GenerateRequest, user: ManagementUser):
    if body.report_date > datetime.now(reporting_zone()).date():
        raise HTTPException(422, "Report date cannot be in the future")
    from app.reporting.tasks import generate

    task = generate.delay(body.report_date.isoformat(), body.regenerate)
    return {"task_id": task.id, "report_date": body.report_date}


def stored_report(db, day, project_id=None, annotator_id=None):
    report = db.get(DailyReport, day)
    if not report:
        raise HTTPException(404, "Daily report is not available")
    payload = {**report.payload, "generated_at": report.generated_at.isoformat()}
    if not project_id and annotator_id is None:
        return payload

    project = str(project_id) if project_id else None

    def matches(row):
        return (not project or row.get("project_id") == project) and (
            annotator_id is None or row.get("annotator_id") == annotator_id
        )

    activity = [row for row in payload["activity"] if matches(row)]
    level = (
        "contribution"
        if project and annotator_id is not None
        else ("project" if project else "annotator")
    )
    totals = next((row for row in activity if row["level"] == level), None)
    if totals:
        activity.append({**totals, "level": "total"})
    snapshot = None
    if payload["snapshot"]:
        snapshot = [row for row in payload["snapshot"] if matches(row)]
        if snapshot:
            snapshot_total = next(
                (row for row in snapshot if row.get("level") == level), None
            )
            if snapshot_total is not None:
                snapshot.append({**snapshot_total, "is_total": 1, "level": "total"})
    return {
        **payload,
        "activity": activity,
        "snapshot": snapshot,
        "tasks": [row for row in payload["tasks"] if matches(row)],
        "decisions": [row for row in payload["decisions"] if matches(row)],
        "duration": {},
        "quality": {},
        "reasons": [],
        "trend": [],
    }


@router.get("/history/{day}")
def get_history(
    day: date,
    project_id: UUID | None = None,
    annotator_id: int | None = None,
    *,
    db: ReportDB,
    user: ManagementUser,
):
    return stored_report(db, day, project_id, annotator_id)


@router.get("/history/{day}/download")
def download_history(
    day: date,
    format: ExportFormat,
    report_type: ReportType = "management",
    project_id: UUID | None = None,
    annotator_id: int | None = None,
    *,
    db: ReportDB,
    user: ManagementUser,
):
    return download(
        stored_report(db, day, project_id, annotator_id), format, report_type
    )


@router.get("/filters")
def filter_choices(db: ReportDB, user: ReportUser):
    from app.annotation.models import Assignment, Dataset

    selected_scope = scope(db, user, None, None)
    projects = select(Project.id, Project.name).order_by(Project.name)
    annotators = select(User.id, User.username.label("name")).order_by(User.username)
    if "owner" in selected_scope:
        projects = projects.where(Project.created_by == user.id)
        allowed = (
            select(Assignment.annotator_id)
            .join(Dataset)
            .join(Project)
            .where(Project.created_by == user.id)
        )
        annotators = annotators.where(User.id.in_(allowed))
    elif normalize_role(user.role) not in ADMIN_ROLES:
        allowed = (
            select(Dataset.project_id)
            .join(Assignment)
            .where(Assignment.annotator_id == user.id)
        )
        projects = projects.where(Project.id.in_(allowed))
        annotators = annotators.where(User.id == user.id)
    else:
        annotators = annotators.where(User.role == "ANNOTATOR")
    return {
        "projects": [dict(row) for row in db.execute(projects).mappings()],
        "annotators": [dict(row) for row in db.execute(annotators).mappings()],
    }
