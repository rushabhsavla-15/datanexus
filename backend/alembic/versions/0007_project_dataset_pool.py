"""Allow project runs to append to a shared annotation dataset."""

import sqlalchemy as sa

from alembic import op

revision = "0007_project_dataset_pool"
down_revision = "0006_annotation_activity"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index("ix_annotation_dataset_sources_dataset_id", table_name="dataset_sources", schema="annotation")
    op.create_index("ix_annotation_dataset_sources_dataset_id", "dataset_sources", ["dataset_id"], schema="annotation")
    op.add_column(
        "dataset_sources",
        sa.Column("preparation_status", sa.String(16), nullable=False, server_default="QUEUED"),
        schema="annotation",
    )
    op.execute("""
        UPDATE annotation.dataset_sources AS source
        SET preparation_status = CASE WHEN dataset.catalog_state = 'READY' THEN 'READY' ELSE 'ERROR' END
        FROM annotation.datasets AS dataset
        WHERE source.dataset_id = dataset.id
    """)


def downgrade():
    op.create_index(
        "ix_annotation_dataset_sources_dataset_id_legacy", "dataset_sources", ["dataset_id"],
        unique=True, schema="annotation",
    )
    op.drop_index("ix_annotation_dataset_sources_dataset_id", table_name="dataset_sources", schema="annotation")
    op.execute("ALTER INDEX annotation.ix_annotation_dataset_sources_dataset_id_legacy "
               "RENAME TO ix_annotation_dataset_sources_dataset_id")
    op.drop_column("dataset_sources", "preparation_status", schema="annotation")
