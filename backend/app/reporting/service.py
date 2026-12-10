"""Read-only reporting queries over the annotation catalog and audit trail."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi.encoders import jsonable_encoder
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.reporting.models import DailyReport

ACTIVITY_EVENTS = """
WITH cutover AS (
    SELECT min(created_at) AS at FROM annotation.audit_events
    WHERE resource_type = 'REPORT_EVENT' AND action = 'TRACKING_STARTED'
), events AS (
    SELECT action, resource_id AS assignment_id, created_at,
           details->>'project_id' AS project_id,
           (details->>'annotator_id')::bigint AS annotator_id,
           (details->>'file_id')::bigint AS file_id, NULL::timestamptz AS received_at
    FROM annotation.audit_events
    WHERE resource_type = 'REPORT_EVENT' AND created_at >= :start AND created_at < :end
      AND action IN ('ALLOCATED','SUBMITTED','RESUBMITTED','VALIDATED','REJECTED','REWORK_DISPATCHED')
    UNION ALL
    SELECT 'ALLOCATED', a.id::text, a.created_at, d.project_id::text, a.annotator_id, i.file_id, NULL::timestamptz
    FROM annotation.assignments a
    JOIN annotation.assignment_items i ON i.assignment_id = a.id
    JOIN annotation.datasets d ON d.id = a.dataset_id
    WHERE a.created_at >= :start AND a.created_at < :end
    AND a.created_at < (SELECT at FROM cutover)
    UNION ALL
    SELECT 'SUBMITTED', s.assignment_id::text, s.created_at, d.project_id::text, s.annotator_id, s.file_id, NULL::timestamptz
    FROM annotation.annotation_submissions s
    JOIN annotation.assignments a ON a.id = s.assignment_id
    JOIN annotation.datasets d ON d.id = a.dataset_id
    WHERE s.created_at >= :start AND s.created_at < :end
      AND s.validation_state NOT IN ('INVALID_SYNTAX', 'INVALID_SCHEMA', 'CONFLICT', 'STALE_GENERATION')
      AND s.created_at < (SELECT at FROM cutover)
    UNION ALL
    SELECT event_type, assignment_id::text, event_at, project_id::text, annotator_id, file_id, received_at
    FROM annotation.annotation_activity WHERE event_at >= :start AND event_at < :end
    UNION ALL
    SELECT 'ANNOTATION_READY', assignment_id::text, event_at, project_id::text, annotator_id, file_id, received_at
    FROM annotation.annotation_activity WHERE ready AND event_at >= :start AND event_at < :end
), scoped AS (
    SELECT e.* FROM events e LEFT JOIN curation.projects p ON p.id = CAST(e.project_id AS uuid)
    WHERE (:project IS NULL OR e.project_id = :project)
      AND (:annotator IS NULL OR e.annotator_id = :annotator)
      AND (:owner IS NULL OR p.created_by = :owner)
      AND (CAST(:assignment AS bigint) IS NULL OR e.assignment_id::bigint = :assignment)
      AND (CAST(:current_status AS text) IS NULL OR EXISTS (
          SELECT 1 FROM annotation.assignment_items i WHERE i.assignment_id = e.assignment_id::bigint
              AND i.file_id = e.file_id AND i.item_state = :current_status
      ))
)
"""

ACTIVITY = (
    ACTIVITY_EVENTS
    + """
, grouped AS (
    SELECT project_id, annotator_id,
           CASE WHEN grouping(project_id) = 1 AND grouping(annotator_id) = 1 THEN 'total'
                WHEN grouping(project_id) = 1 THEN 'annotator'
                WHEN grouping(annotator_id) = 1 THEN 'project' ELSE 'contribution' END AS level,
           count(DISTINCT file_id) FILTER (WHERE action = 'ALLOCATED') AS allocated,
           count(DISTINCT file_id) FILTER (WHERE action IN ('SUBMITTED','RESUBMITTED')) AS submitted,
           count(DISTINCT file_id) FILTER (WHERE action = 'VALIDATED') AS validated,
           count(DISTINCT file_id) FILTER (WHERE action = 'REJECTED') AS rejected,
           count(DISTINCT file_id) FILTER (WHERE action = 'REWORK_DISPATCHED') AS sent_for_rework,
           count(DISTINCT file_id) FILTER (WHERE action = 'RESUBMITTED') AS resubmitted,
           count(DISTINCT file_id) FILTER (WHERE action = 'JSON_CREATED') AS json_created,
           count(DISTINCT file_id) FILTER (WHERE action = 'JSON_MODIFIED') AS json_modified,
           count(*) FILTER (WHERE action = 'JSON_MODIFIED') AS json_modifications,
           count(DISTINCT file_id) FILTER (WHERE action IN ('JSON_CREATED','JSON_MODIFIED')) AS images_worked_on,
           count(DISTINCT file_id) FILTER (WHERE action = 'ANNOTATION_READY') AS annotation_ready,
           max(received_at) AS last_synchronization,
           count(DISTINCT annotator_id) AS reporting_annotators,
           count(DISTINCT project_id) AS reporting_projects
    FROM scoped GROUP BY GROUPING SETS ((), (project_id), (annotator_id), (project_id, annotator_id))
), dimensions AS (
    SELECT project_id, annotator_id, level FROM grouped
    UNION
    SELECT p.id::text, NULL::bigint, 'project'
    FROM curation.projects p
    WHERE (:project IS NULL OR p.id::text = :project) AND (:owner IS NULL OR p.created_by = :owner)
      AND (:annotator IS NULL OR EXISTS (
          SELECT 1 FROM annotation.datasets d JOIN annotation.assignments a ON a.dataset_id = d.id
          WHERE d.project_id = p.id AND a.annotator_id = :annotator
      ))
    UNION
    SELECT NULL::text, u.id, 'annotator' FROM annotation.users u
    WHERE u.is_active AND u.role = 'ANNOTATOR' AND (:annotator IS NULL OR u.id = :annotator)
      AND ((:project IS NULL AND :owner IS NULL) OR EXISTS (
          SELECT 1 FROM annotation.assignments a JOIN annotation.datasets d ON d.id = a.dataset_id
          LEFT JOIN curation.projects p ON p.id = d.project_id
          WHERE a.annotator_id = u.id AND (:project IS NULL OR p.id::text = :project)
            AND (:owner IS NULL OR p.created_by = :owner)
      ))
)
SELECT d.project_id, d.annotator_id, d.level, p.name AS project_name, u.username AS annotator_name,
       coalesce(g.allocated, 0) AS allocated, coalesce(g.submitted, 0) AS submitted,
       coalesce(g.validated, 0) AS validated, coalesce(g.rejected, 0) AS rejected,
       coalesce(g.sent_for_rework, 0) AS sent_for_rework, coalesce(g.resubmitted, 0) AS resubmitted,
       coalesce(g.json_created, 0) AS json_created, coalesce(g.json_modified, 0) AS json_modified,
       coalesce(g.json_modifications, 0) AS json_modifications, coalesce(g.images_worked_on, 0) AS images_worked_on,
       coalesce(g.annotation_ready, 0) AS annotation_ready, g.last_synchronization,
       coalesce(g.reporting_annotators, 0) AS reporting_annotators,
       coalesce(g.reporting_projects, 0) AS reporting_projects
FROM dimensions d
LEFT JOIN grouped g ON g.level = d.level AND coalesce(g.project_id, '') = coalesce(d.project_id, '')
    AND coalesce(g.annotator_id, 0) = coalesce(d.annotator_id, 0)
LEFT JOIN curation.projects p ON p.id = d.project_id::uuid
LEFT JOIN annotation.users u ON u.id = d.annotator_id
ORDER BY level, project_name, annotator_name
"""
)

SNAPSHOT = """
WITH catalog AS (
    SELECT f.id, d.project_id, p.name AS project_name,
           CASE WHEN p.status IN ('ACTIVE', 'COLLECTION', 'CURATION', 'ANNOTATION', 'IN_PROGRESS') THEN p.id END AS active_project
    FROM annotation.dataset_files f
    JOIN annotation.datasets d ON d.id = f.dataset_id
    LEFT JOIN curation.projects p ON p.id = d.project_id
    WHERE f.category = 'IMAGE' AND f.file_state NOT IN ('MISSING', 'EXCLUDED')
      AND (:project IS NULL OR d.project_id::text = :project)
      AND (:owner IS NULL OR p.created_by = :owner)
), latest AS (
    SELECT DISTINCT ON (i.file_id) i.file_id, i.item_state, i.error, a.status, a.annotator_id, a.id AS assignment_id
    FROM annotation.assignment_items i JOIN catalog c ON c.id = i.file_id
    JOIN annotation.assignments a ON a.id = i.assignment_id
    WHERE a.status <> 'CANCELLED' AND i.item_state <> 'CANCELLED'
    ORDER BY i.file_id, a.id DESC
)
SELECT c.project_id::text AS project_id, c.project_name, l.annotator_id,
       CASE WHEN grouping(c.project_id) = 1 AND grouping(l.annotator_id) = 1 THEN 'total'
            WHEN grouping(c.project_id) = 1 THEN 'annotator'
            WHEN grouping(l.annotator_id) = 1 THEN 'project' ELSE 'contribution' END AS level,
       CASE WHEN grouping(c.project_id) = 1 AND grouping(l.annotator_id) = 1 THEN 1 ELSE 0 END AS is_total,
       count(*) AS eligible, count(l.file_id) AS allocated,
       count(*) FILTER (WHERE l.item_state IN ('VERIFIED_COMPLETE','COMPLETED')) AS validated,
       100.0 * count(*) FILTER (WHERE l.item_state IN ('VERIFIED_COMPLETE','COMPLETED')) / nullif(count(*), 0)
          AS completion_percentage,
       count(*) FILTER (WHERE l.item_state IN ('SUBMITTED','BACKGROUND_DECLARED','BACKGROUND_REVIEW')) AS pending_validation,
       count(*) FILTER (WHERE l.item_state = 'UPLOAD_PENDING') AS pending_transfer,
       count(*) FILTER (WHERE l.item_state = 'REJECTED' OR
                        (l.item_state = 'ANNOTATING' AND l.error IS NOT NULL)) AS pending_rework,
       count(*) FILTER (WHERE l.file_id IS NULL) AS unallocated,
       count(*) FILTER (WHERE (l.item_state IN ('PENDING','DOWNLOADING','FAILED')
                         OR (l.item_state = 'ANNOTATING' AND l.error IS NULL))) AS unfinished_allocated,
       count(*) FILTER (WHERE l.file_id IS NOT NULL AND observed.found IS NULL
                        AND l.item_state IN ('PENDING', 'DOWNLOADING', 'ANNOTATING', 'REJECTED', 'FAILED'))
           AS remaining_without_activity,
       count(DISTINCT l.annotator_id) FILTER (WHERE l.status IN ('READY','IN_PROGRESS','PREPARING','SUBMITTED_FOR_REVIEW')) AS active_annotators,
       count(DISTINCT l.annotator_id) FILTER (WHERE l.status = 'COMPLETED') AS completed_annotators,
       count(DISTINCT c.active_project) AS active_projects
FROM catalog c LEFT JOIN latest l ON l.file_id = c.id
LEFT JOIN LATERAL (
    SELECT true AS found FROM annotation.annotation_activity e
    WHERE e.assignment_id = l.assignment_id AND e.file_id = c.id AND e.annotator_id = l.annotator_id
    LIMIT 1
) observed ON l.file_id IS NOT NULL
WHERE (CAST(:assignment AS bigint) IS NULL OR l.assignment_id = :assignment)
  AND (CAST(:current_status AS text) IS NULL OR l.item_state = :current_status)
  AND (:annotator IS NULL OR l.annotator_id = :annotator) AND l.item_state IS DISTINCT FROM 'DUMPED'
GROUP BY GROUPING SETS ((), (c.project_id, c.project_name), (l.annotator_id),
                        (c.project_id, c.project_name, l.annotator_id))
HAVING grouping(l.annotator_id) = 1 OR l.annotator_id IS NOT NULL
"""

TASKS = """
WITH completed AS (
    SELECT DISTINCT ON (resource_id) resource_id, created_at AS finished,
           (details->>'annotator_id')::bigint AS annotator_id, (details->>'project_id')::uuid AS project_id
    FROM annotation.audit_events
    WHERE resource_type = 'REPORT_EVENT' AND action = 'COMPLETED'
      AND created_at >= :start AND created_at < :end
    ORDER BY resource_id, created_at DESC, id DESC
), timings AS (
    SELECT a.id AS task_id, c.project_id::text AS project_id, c.annotator_id,
           p.name AS project_name, u.username AS annotator_name, a.created_at,
           a.allocated_count, history.claimed_at, history.started_at, history.submitted_at,
           history.validated_at, c.finished AS completed_at,
           extract(epoch FROM c.finished - least(history.started_at, history.claimed_at)) AS elapsed_seconds,
           extract(epoch FROM history.submitted_at - least(history.started_at, history.claimed_at)) AS annotation_seconds,
           (c.finished AT TIME ZONE :zone)::date -
               (least(history.started_at, history.claimed_at) AT TIME ZONE :zone)::date AS calendar_days
    FROM completed c JOIN annotation.assignments a ON a.id = c.resource_id::bigint
    LEFT JOIN curation.projects p ON p.id = c.project_id
    LEFT JOIN annotation.users u ON u.id = c.annotator_id
    CROSS JOIN LATERAL (
        SELECT min(created_at) FILTER (WHERE action = 'CLAIMED') AS claimed_at,
               min(created_at) FILTER (WHERE action = 'STARTED') AS started_at,
               min(created_at) FILTER (WHERE action IN ('SUBMITTED','RESUBMITTED')) AS submitted_at,
               min(created_at) FILTER (WHERE action = 'VALIDATED') AS validated_at
        FROM annotation.audit_events
        WHERE resource_type = 'REPORT_EVENT' AND resource_id = c.resource_id AND created_at <= c.finished
    ) history
    WHERE (:project IS NULL OR p.id::text = :project)
      AND (:annotator IS NULL OR c.annotator_id = :annotator)
      AND (:owner IS NULL OR p.created_by = :owner)
)
"""

REVIEW = """
WITH decisions AS (
    SELECT e.id, e.resource_id AS assignment_id, e.details->>'file_id' AS file_id,
           e.action, e.created_at, e.details->>'reason' AS reason,
           (e.details->>'annotator_id')::bigint AS annotator_id, e.details->>'project_id' AS project_id,
           p.name AS project_name
    FROM annotation.audit_events e
    LEFT JOIN curation.projects p ON p.id = CAST(e.details->>'project_id' AS uuid)
    WHERE e.resource_type = 'REPORT_EVENT' AND e.action IN ('REJECTED','VALIDATED','RESUBMITTED')
      AND e.created_at >= :start AND e.created_at < :end
      AND (:project IS NULL OR e.details->>'project_id' = :project)
      AND (:annotator IS NULL OR (e.details->>'annotator_id')::bigint = :annotator)
      AND (:owner IS NULL OR p.created_by = :owner)
), timed AS (
    SELECT d.*, u.username AS annotator_name,
           extract(epoch FROM d.created_at - prior.created_at) AS turnaround_seconds,
           prior.action AS previous_action, prior.rejections AS earlier_rejections
    FROM decisions d LEFT JOIN annotation.users u ON u.id = d.annotator_id
    LEFT JOIN LATERAL (
        SELECT (array_agg(e.created_at ORDER BY e.created_at DESC, e.id DESC))[1] AS created_at,
               (array_agg(e.action ORDER BY e.created_at DESC, e.id DESC))[1] AS action,
               count(*) FILTER (WHERE e.action = 'REJECTED') AS rejections
        FROM annotation.audit_events e
        WHERE e.resource_type = 'REPORT_EVENT' AND e.resource_id = d.assignment_id
          AND e.details->>'file_id' = d.file_id AND (e.created_at, e.id) < (d.created_at, d.id)
          AND e.action IN ('SUBMITTED','RESUBMITTED','REJECTED','VALIDATED')
    ) prior ON true
)
"""


def reporting_zone() -> ZoneInfo:
    return ZoneInfo(get_settings().reporting_timezone)


def bounds(first: date, last: date) -> tuple[datetime, datetime]:
    zone = reporting_zone()
    return datetime.combine(first, time.min, zone), datetime.combine(
        last + timedelta(days=1), time.min, zone
    )


def rows(db, query, parameters):
    # SQLAlchemy/PostgreSQL need explicit parameter types for IS NULL.
    query = query.replace(":annotator IS NULL", "CAST(:annotator AS bigint) IS NULL")
    query = query.replace(":owner IS NULL", "CAST(:owner AS bigint) IS NULL")
    query = query.replace(":project IS NULL", "CAST(:project AS text) IS NULL")
    result = db.execute(
        text(query), {"assignment": None, "current_status": None, **parameters}
    ).mappings()
    return [jsonable_encoder(dict(row)) for row in result]


def build_report(
    db: Session,
    first: date,
    last: date,
    *,
    project=None,
    annotator=None,
    owner=None,
    cutoff=None,
    include_snapshot=True,
    trends=False,
):
    start, end = bounds(first, last)
    args = {
        "start": start,
        "end": min(end, cutoff) if cutoff else end,
        "project": str(project) if project else None,
        "annotator": annotator,
        "owner": owner,
        "zone": reporting_zone().key,
    }
    activity = rows(db, ACTIVITY, args)
    snapshot = rows(db, SNAPSHOT, args) if include_snapshot else None
    durations_by_scope = rows(
        db,
        TASKS
        + """
        SELECT project_id, annotator_id,
            CASE WHEN grouping(project_id) = 1 THEN 'annotator'
                 WHEN grouping(annotator_id) = 1 THEN 'project' ELSE 'contribution' END AS level,
            avg(elapsed_seconds) AS average_seconds
        FROM timings GROUP BY GROUPING SETS ((project_id), (annotator_id), (project_id, annotator_id))
    """,
        args,
    )
    timing_by_key = {
        (row["level"], row["project_id"], row["annotator_id"]): row["average_seconds"]
        for row in durations_by_scope
    }
    backlog_by_key = {
        (row["level"], row["project_id"], row["annotator_id"]): row
        for row in snapshot or []
    }
    for activity_row in activity:
        key = (
            activity_row["level"],
            activity_row["project_id"],
            activity_row["annotator_id"],
        )
        activity_row["average_seconds"] = timing_by_key.get(key)
        backlog_row = backlog_by_key.get(key, {})
        for metric in (
            "pending_validation",
            "pending_transfer",
            "pending_rework",
            "unfinished_allocated",
            "remaining_without_activity",
        ):
            activity_row[metric] = backlog_row.get(metric)
    duration = rows(
        db,
        TASKS
        + """SELECT count(*) AS completed, count(elapsed_seconds) AS timed,
        avg(elapsed_seconds) AS average_seconds,
        percentile_cont(0.5) WITHIN GROUP (ORDER BY elapsed_seconds) AS median_seconds,
        min(elapsed_seconds) AS fastest_seconds, max(elapsed_seconds) AS longest_seconds,
        sum(elapsed_seconds) / nullif(sum(allocated_count) FILTER (WHERE elapsed_seconds IS NOT NULL), 0)
        AS elapsed_seconds_per_image FROM timings""",
        args,
    )[0]
    quality = rows(
        db,
        REVIEW
        + """, latest_decisions AS (
        SELECT DISTINCT ON (file_id) action
        FROM decisions WHERE action IN ('VALIDATED','REJECTED')
        ORDER BY file_id, created_at DESC, id DESC
    ) SELECT
        (SELECT 100.0 * count(*) FILTER (WHERE action = 'VALIDATED') / nullif(count(*), 0)
         FROM latest_decisions) AS final_acceptance_percentage,
        avg(turnaround_seconds) FILTER (WHERE action IN ('VALIDATED','REJECTED') AND previous_action IN ('SUBMITTED','RESUBMITTED')) AS validation_seconds,
        avg(turnaround_seconds) FILTER (WHERE action = 'RESUBMITTED' AND previous_action = 'REJECTED') AS rework_seconds,
        count(DISTINCT file_id) FILTER (WHERE action = 'REJECTED' AND earlier_rejections > 0) AS repeatedly_rejected,
        count(*) FILTER (WHERE action = 'VALIDATED' AND earlier_rejections = 0 AND previous_action = 'SUBMITTED') AS first_pass_accepted,
        count(*) FILTER (WHERE action IN ('VALIDATED','REJECTED') AND earlier_rejections = 0 AND previous_action = 'SUBMITTED') AS first_pass_decisions
        FROM timed""",
        args,
    )[0]
    first_pass = quality["first_pass_decisions"]
    quality["first_pass_acceptance_percentage"] = (
        100 * quality["first_pass_accepted"] / first_pass if first_pass else None
    )
    trend = (
        rows(
            db,
            ACTIVITY_EVENTS
            + """
            SELECT (created_at AT TIME ZONE :zone)::date AS date, action, count(DISTINCT file_id) AS images
            FROM scoped GROUP BY 1, 2 ORDER BY 1, 2""",
            {**args, "zone": reporting_zone().key},
        )
        if trends
        else []
    )
    coverage_start = db.scalar(
        text("""SELECT min(created_at) FROM annotation.audit_events
        WHERE resource_type = 'REPORT_EVENT' AND action = 'TRACKING_STARTED'""")
    )
    return {
        "coverage_start": coverage_start.isoformat() if coverage_start else None,
        "detail_limit": 1000,
        "first": str(first),
        "last": str(last),
        "timezone": reporting_zone().key,
        "activity_through": args["end"].isoformat(),
        "activity": activity,
        "snapshot": snapshot,
        "duration": duration,
        "quality": quality,
        "trend": trend,
        "tasks": rows(
            db,
            TASKS
            + "SELECT * FROM timings ORDER BY completed_at DESC, task_id DESC LIMIT 1000",
            args,
        ),
        "decisions": rows(
            db,
            REVIEW + "SELECT * FROM timed ORDER BY created_at DESC, id DESC LIMIT 1000",
            args,
        ),
        "reasons": rows(
            db,
            REVIEW
            + """SELECT coalesce(nullif(reason, ''), 'Unspecified') AS reason,
                      count(*) AS attempts FROM decisions WHERE action = 'REJECTED'
                      GROUP BY 1 ORDER BY attempts DESC, reason LIMIT 100""",
            args,
        ),
    }


def save_daily_report(db: Session, day: date, *, regenerate=False, scheduled=False):
    db.execute(
        text("SELECT pg_advisory_xact_lock(445100, :day)"),
        {"day": day.toordinal()},
    )
    existing = db.get(DailyReport, day)
    already_scheduled = existing is not None and existing.payload.get(
        "scheduled", False
    )
    replace_early_preview = scheduled and existing is not None and not already_scheduled
    if existing and not regenerate and not replace_early_preview:
        return
    now = datetime.now(UTC)
    zone = reporting_zone()
    cutoff = min(now, bounds(day, day)[1])
    payload = build_report(
        db,
        day,
        day,
        cutoff=cutoff,
        include_snapshot=(not existing or replace_early_preview)
        and day == now.astimezone(zone).date(),
        trends=True,
    )
    payload["scheduled"] = scheduled or already_scheduled
    if existing and not replace_early_preview:
        payload["snapshot"] = existing.payload["snapshot"]
    statement = insert(DailyReport).values(report_date=day, payload=payload)
    if regenerate or replace_early_preview:
        statement = statement.on_conflict_do_update(
            index_elements=[DailyReport.report_date],
            set_={"payload": payload, "generated_at": now},
        )
    else:
        statement = statement.on_conflict_do_nothing(
            index_elements=[DailyReport.report_date]
        )
    db.execute(statement)
    db.commit()
