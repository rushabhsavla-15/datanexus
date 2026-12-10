"""Persist daily reports and extend the annotation audit trail."""

import sqlalchemy as sa

from alembic import op

revision = "0005_daily_reports"
down_revision = "0004_production_hardening"
branch_labels = None
depends_on = None

FUNCTION = """
CREATE FUNCTION annotation.capture_reporting_event() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    event_name text;
    assignment_key bigint;
    image_key bigint;
    worker_key bigint;
    project_key uuid;
    event_time timestamptz := statement_timestamp();
    reason text;
BEGIN
    IF TG_TABLE_NAME = 'assignments' THEN
        assignment_key := NEW.id;
        IF NEW.annotator_id IS DISTINCT FROM OLD.annotator_id THEN
            INSERT INTO annotation.audit_events (action, resource_type, resource_id, details, created_at)
            SELECT 'ALLOCATED', 'REPORT_EVENT', NEW.id::text,
                   json_build_object('file_id', i.file_id, 'annotator_id', NEW.annotator_id,
                                     'project_id', d.project_id), event_time
            FROM annotation.assignment_items i JOIN annotation.datasets d ON d.id = NEW.dataset_id
            WHERE i.assignment_id = NEW.id AND i.item_state NOT IN ('CANCELLED', 'DUMPED', 'COMPLETED', 'VERIFIED_COMPLETE');
        END IF;
        IF NEW.lease_generation > OLD.lease_generation THEN
            INSERT INTO annotation.audit_events (action, resource_type, resource_id, details, created_at)
            SELECT 'REWORK_DISPATCHED', 'REPORT_EVENT', NEW.id::text,
                   json_build_object('file_id', i.file_id, 'annotator_id', NEW.annotator_id,
                                     'project_id', d.project_id), event_time
            FROM annotation.assignment_items i
            JOIN annotation.datasets d ON d.id = NEW.dataset_id
            WHERE i.assignment_id = NEW.id
              AND (i.item_state = 'REJECTED' OR (i.item_state = 'ANNOTATING' AND i.error IS NOT NULL));
        END IF;
        IF NEW.status = 'COMPLETED' AND OLD.status IS DISTINCT FROM NEW.status THEN
            event_name := 'COMPLETED';
        END IF;
    ELSE
        assignment_key := NEW.assignment_id;
        image_key := NEW.file_id;
        IF TG_TABLE_NAME = 'assignment_items' THEN
            IF TG_OP = 'INSERT' THEN
                event_name := 'ALLOCATED';
            ELSIF OLD.item_state IS DISTINCT FROM NEW.item_state THEN
                CASE
                    WHEN NEW.item_state IN ('VERIFIED_COMPLETE', 'COMPLETED')
                        AND OLD.item_state NOT IN ('VERIFIED_COMPLETE', 'COMPLETED')
                        THEN event_name := 'VALIDATED';
                    WHEN NEW.item_state = 'DUMPED' THEN event_name := 'DUMPED';
                    WHEN NEW.item_state = 'REJECTED' THEN
                        event_name := 'REJECTED'; reason := NEW.error;
                    WHEN NEW.item_state IN ('UPLOAD_PENDING', 'BACKGROUND_DECLARED') THEN
                        event_name := CASE WHEN OLD.item_state = 'REJECTED'
                            OR (OLD.item_state = 'ANNOTATING' AND OLD.error IS NOT NULL)
                            THEN 'RESUBMITTED' ELSE 'SUBMITTED' END;
                    WHEN NEW.item_state = 'ANNOTATING' AND OLD.item_state IN ('PENDING', 'DOWNLOADING')
                        THEN event_name := 'STARTED';
                    ELSE NULL;
                END CASE;
            END IF;
        ELSIF TG_TABLE_NAME = 'active_image_claims' THEN
            event_name := 'CLAIMED';
            worker_key := NEW.annotator_id;
            event_time := NEW.claimed_at;
        END IF;
    END IF;
    IF event_name IS NOT NULL THEN
        SELECT COALESCE(worker_key, a.annotator_id), d.project_id INTO worker_key, project_key
        FROM annotation.assignments a JOIN annotation.datasets d ON d.id = a.dataset_id
        WHERE a.id = assignment_key;
        INSERT INTO annotation.audit_events (action, resource_type, resource_id, details, created_at)
        VALUES (event_name, 'REPORT_EVENT', assignment_key::text,
                json_build_object('file_id', image_key, 'annotator_id', worker_key,
                                  'project_id', project_key, 'reason', reason), event_time);
    END IF;
    RETURN NEW;
END;
$$
"""


def upgrade():
    op.create_table(
        "daily_reports",
        sa.Column("report_date", sa.Date(), primary_key=True),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("payload", sa.JSON(), nullable=False),
        schema="annotation",
    )
    op.execute("""
        INSERT INTO annotation.audit_events (action, resource_type, resource_id, details, created_at)
        VALUES ('TRACKING_STARTED', 'REPORT_EVENT', 'reporting', '{}', statement_timestamp())
    """)
    op.execute(FUNCTION)
    for table, action in (
        ("assignment_items", "INSERT OR UPDATE OF item_state"),
        ("assignments", "UPDATE OF status, lease_generation, annotator_id"),
        ("active_image_claims", "INSERT"),
    ):
        op.execute(
            f"CREATE TRIGGER reporting_event AFTER {action} ON annotation.{table} "
            "FOR EACH ROW EXECUTE FUNCTION annotation.capture_reporting_event()"
        )
    op.execute("""
        CREATE INDEX ix_reporting_event_time ON annotation.audit_events (created_at)
        WHERE resource_type = 'REPORT_EVENT'
    """)
    op.execute("""
        CREATE INDEX ix_reporting_event_task ON annotation.audit_events (resource_id, created_at, id)
        WHERE resource_type = 'REPORT_EVENT'
    """)
    op.execute("""
        CREATE INDEX ix_reporting_event_image ON annotation.audit_events
        (resource_id, (details->>'file_id'), created_at, id)
        WHERE resource_type = 'REPORT_EVENT'
    """)
    op.create_index(
        "ix_report_assignments_annotator_dataset",
        "assignments",
        ["annotator_id", "dataset_id"],
        schema="annotation",
    )
    op.create_index(
        "ix_report_submissions_created",
        "annotation_submissions",
        ["created_at"],
        schema="annotation",
    )


def downgrade():
    op.drop_index(
        "ix_report_assignments_annotator_dataset",
        table_name="assignments",
        schema="annotation",
    )
    op.drop_index(
        "ix_report_submissions_created",
        table_name="annotation_submissions",
        schema="annotation",
    )
    op.drop_index(
        "ix_reporting_event_image", table_name="audit_events", schema="annotation"
    )
    op.drop_index(
        "ix_reporting_event_task", table_name="audit_events", schema="annotation"
    )
    op.drop_index(
        "ix_reporting_event_time", table_name="audit_events", schema="annotation"
    )
    for table in ("assignment_items", "assignments", "active_image_claims"):
        op.execute(f"DROP TRIGGER reporting_event ON annotation.{table}")
    op.execute("DROP FUNCTION annotation.capture_reporting_event()")
    op.execute(
        "DELETE FROM annotation.audit_events WHERE resource_type = 'REPORT_EVENT' AND action = 'TRACKING_STARTED'"
    )
    op.drop_table("daily_reports", schema="annotation")
