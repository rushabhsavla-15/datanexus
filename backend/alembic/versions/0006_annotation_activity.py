"""Store workstation annotation revisions without duplicating workflow transitions."""

import sqlalchemy as sa

from alembic import op

revision = "0006_annotation_activity"
down_revision = "0005_daily_reports"
branch_labels = None
depends_on = None


def upgrade():
    # Attribution is intentionally retained even if a source device or project is retired.
    op.create_table(
        "annotation_activity",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("device_id", sa.BigInteger(), nullable=False),
        sa.Column("annotator_id", sa.BigInteger(), nullable=False),
        sa.Column("project_id", sa.Uuid()),
        sa.Column("assignment_id", sa.BigInteger(), nullable=False),
        sa.Column("file_id", sa.BigInteger(), nullable=False),
        sa.Column("lease_generation", sa.BigInteger(), nullable=False),
        sa.Column("version", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(20), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("event_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("ready", sa.Boolean(), nullable=False),
        sa.Column("annotation_metadata", sa.JSON(), nullable=False),
        sa.UniqueConstraint(
            "device_id",
            "assignment_id",
            "file_id",
            "lease_generation",
            "version",
            name="uq_annotation_activity_revision",
        ),
        sa.CheckConstraint(
            "version > 0 AND lease_generation > 0",
            name="ck_annotation_activity_version",
        ),
        schema="annotation",
    )
    op.execute("""CREATE INDEX ix_activity_audit_file ON annotation.audit_events
        ((details->>'file_id'), created_at, id) WHERE resource_type = 'REPORT_EVENT'""")
    op.create_index(
        "ix_activity_submission_file",
        "annotation_submissions",
        ["file_id", "created_at", "id"],
        schema="annotation",
    )
    for name, columns in INDEXES:
        op.create_index(name, "annotation_activity", columns, schema="annotation")


INDEXES = (
    ("ix_activity_time", ["event_at"]),
    ("ix_activity_project_time", ["project_id", "event_at"]),
    ("ix_activity_annotator_time", ["annotator_id", "event_at"]),
    ("ix_activity_image_time", ["file_id", "event_at", "id"]),
    ("ix_activity_assignment_image", ["assignment_id", "file_id", "annotator_id"]),
    ("ix_activity_received_cursor", ["received_at", "id"]),
)


def downgrade():
    op.drop_index(
        "ix_activity_submission_file",
        table_name="annotation_submissions",
        schema="annotation",
    )
    op.drop_index(
        "ix_activity_audit_file", table_name="audit_events", schema="annotation"
    )
    op.drop_table("annotation_activity", schema="annotation")
