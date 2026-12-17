# Database and data model

The deployed PostgreSQL catalog was inspected in a read-only transaction on 16 December 2026. This chapter inventories every table in the application schemas and the public Alembic revision table. Types, constraints and indexes below describe the deployed database. Python-side enums and state transitions can impose additional rules that PostgreSQL represents as strings.

[ER diagram](diagrams/database_erd.mmd) · [SQLAlchemy registry](../backend/app/db/registry.py) · [Project models](../backend/app/project/models.py) · [Annotation models](../backend/app/annotation/models.py) · [Curation models](../backend/app/curation/db/models/) · [Migrations](../backend/alembic/versions/)

## Domain relationships

- **Collection.** Projects group jobs. Jobs own source tasks and assets. Candidate windows scope reservations and image batches. Transfer batches record NAS publication and verification state.
- **Handoff.** The dataset source table joins annotation datasets to collection jobs. A dataset can receive several source runs. Catalog entries identify media, sidecars, inclusion state and directory scope.
- **Annotation.** Assignments bind users to a dataset. Items reference assigned catalog files. An active image claim is keyed by file ID to enforce exclusive current allocation. Submissions and background declarations reference the assignment and file. The pairing is a workflow relationship with the corresponding assignment item.
- **Versions and review.** Project dataset versions keep a storage path and manifest. Project predictions and reviews track curation decisions. The annotation domain keeps submission, activity and audit records independently of curation predictions.

## State and indexes

| Entity | State and data to inspect |
|---|---|
| Job | `status`, `completion_reason`, progress counters, timestamps and JSONB configuration |
| Job source task | `status`, `checkpoint`, counters, heartbeat and errors |
| Asset | `status`, source identity, duplicate link, annotation format and stored file paths |
| Candidate window and reservation | `status`, candidate limit and job, batch and source links |
| NAS transfer | `transfer_status`, verification status, counters, cleanup state and remote path |
| Assignment and item | `status`, `item_state`, catalog version, ownership fields and ordinals |
| Dataset file | Catalog category, normalized path and file state |
| Submission and sync job | Validation state or processing status, retry metadata and audit links |

The catalog below includes unique constraints and indexes used for lookup, exclusivity and scheduling. For programmatic lifecycle rules, use [curation enums](../backend/app/curation/domain/enums.py), [assignment logic](../backend/app/annotation/assignment_service.py) and [batch orchestration](../backend/app/curation/tasks/batch_orchestration.py).

## Catalog snapshot


Revision `0007_project_dataset_pool`. 30 tables, 369 columns, 100 constraints and 106 indexes.

### annotation.active_image_claims

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `file_id` | `bigint` | No |
| `assignment_id` | `bigint` | No |
| `annotator_id` | `bigint` | No |
| `claim_generation` | `bigint` | No |
| `claimed_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_active_image_claims_annotator_id_users` `FOREIGN KEY (annotator_id) REFERENCES annotation.users(id) ON DELETE RESTRICT`
- `fk_active_image_claims_assignment_id_assignments` `FOREIGN KEY (assignment_id) REFERENCES annotation.assignments(id) ON DELETE CASCADE`
- `fk_active_image_claims_file_id_dataset_files` `FOREIGN KEY (file_id) REFERENCES annotation.dataset_files(id) ON DELETE CASCADE`
- `pk_active_image_claims` `PRIMARY KEY (file_id)`

**Indexes**

- `CREATE UNIQUE INDEX pk_active_image_claims ON annotation.active_image_claims USING btree (file_id)`

### annotation.annotation_activity

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `device_id` | `bigint` | No |
| `annotator_id` | `bigint` | No |
| `project_id` | `uuid` | Yes |
| `assignment_id` | `bigint` | No |
| `file_id` | `bigint` | No |
| `lease_generation` | `bigint` | No |
| `version` | `bigint` | No |
| `event_type` | `character varying(20)` | No |
| `checksum` | `character varying(64)` | No |
| `event_at` | `timestamp with time zone` | No |
| `received_at` | `timestamp with time zone` | No |
| `ready` | `boolean` | No |
| `annotation_metadata` | `json` | No |

**Constraints**

- `ck_annotation_activity_ck_annotation_activity_version` `CHECK (((version > 0) AND (lease_generation > 0)))`
- `pk_annotation_activity` `PRIMARY KEY (id)`
- `uq_annotation_activity_revision` `UNIQUE (device_id, assignment_id, file_id, lease_generation, version)`

**Indexes**

- `CREATE INDEX ix_activity_annotator_time ON annotation.annotation_activity USING btree (annotator_id, event_at)`
- `CREATE INDEX ix_activity_assignment_image ON annotation.annotation_activity USING btree (assignment_id, file_id, annotator_id)`
- `CREATE INDEX ix_activity_image_time ON annotation.annotation_activity USING btree (file_id, event_at, id)`
- `CREATE INDEX ix_activity_project_time ON annotation.annotation_activity USING btree (project_id, event_at)`
- `CREATE INDEX ix_activity_received_cursor ON annotation.annotation_activity USING btree (received_at, id)`
- `CREATE INDEX ix_activity_time ON annotation.annotation_activity USING btree (event_at)`
- `CREATE UNIQUE INDEX pk_annotation_activity ON annotation.annotation_activity USING btree (id)`
- `CREATE UNIQUE INDEX uq_annotation_activity_revision ON annotation.annotation_activity USING btree (device_id, assignment_id, file_id, lease_generation, version)`

### annotation.annotation_submissions

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `assignment_id` | `bigint` | No |
| `file_id` | `bigint` | No |
| `annotator_id` | `bigint` | No |
| `ownership_generation` | `bigint` | No |
| `idempotency_key` | `character varying(128)` | No |
| `content_hash` | `character varying(64)` | No |
| `raw_content` | `text` | Yes |
| `validation_state` | `character varying(32)` | No |
| `error` | `text` | Yes |
| `created_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_annotation_submissions_annotator_id_users` `FOREIGN KEY (annotator_id) REFERENCES annotation.users(id) ON DELETE RESTRICT`
- `fk_annotation_submissions_assignment_id_assignments` `FOREIGN KEY (assignment_id) REFERENCES annotation.assignments(id) ON DELETE RESTRICT`
- `fk_annotation_submissions_file_id_dataset_files` `FOREIGN KEY (file_id) REFERENCES annotation.dataset_files(id) ON DELETE RESTRICT`
- `pk_annotation_submissions` `PRIMARY KEY (id)`
- `uq_annotation_submissions_idempotency_key` `UNIQUE (idempotency_key)`

**Indexes**

- `CREATE INDEX ix_activity_submission_file ON annotation.annotation_submissions USING btree (file_id, created_at, id)`
- `CREATE INDEX ix_report_submissions_created ON annotation.annotation_submissions USING btree (created_at)`
- `CREATE UNIQUE INDEX pk_annotation_submissions ON annotation.annotation_submissions USING btree (id)`
- `CREATE UNIQUE INDEX uq_annotation_submissions_idempotency_key ON annotation.annotation_submissions USING btree (idempotency_key)`

### annotation.assignment_items

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `assignment_id` | `bigint` | No |
| `file_id` | `bigint` | No |
| `ordinal` | `integer` | No |
| `item_state` | `character varying(32)` | No |
| `error` | `text` | Yes |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_assignment_items_assignment_id_assignments` `FOREIGN KEY (assignment_id) REFERENCES annotation.assignments(id) ON DELETE CASCADE`
- `fk_assignment_items_file_id_dataset_files` `FOREIGN KEY (file_id) REFERENCES annotation.dataset_files(id) ON DELETE RESTRICT`
- `pk_assignment_items` `PRIMARY KEY (id)`
- `uq_assignment_item_file` `UNIQUE (assignment_id, file_id)`
- `uq_assignment_item_ordinal` `UNIQUE (assignment_id, ordinal)`

**Indexes**

- `CREATE INDEX idx_assignment_items_state ON annotation.assignment_items USING btree (assignment_id, item_state)`
- `CREATE UNIQUE INDEX pk_assignment_items ON annotation.assignment_items USING btree (id)`
- `CREATE UNIQUE INDEX uq_assignment_item_file ON annotation.assignment_items USING btree (assignment_id, file_id)`
- `CREATE UNIQUE INDEX uq_assignment_item_ordinal ON annotation.assignment_items USING btree (assignment_id, ordinal)`

### annotation.assignments

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `dataset_id` | `bigint` | No |
| `directory_scope` | `text` | No |
| `scope_type` | `character varying(16)` | No |
| `annotator_id` | `bigint` | No |
| `creator_id` | `bigint` | No |
| `requested_count` | `integer` | No |
| `allocated_count` | `integer` | No |
| `batch_size` | `integer` | Yes |
| `status` | `character varying(32)` | No |
| `catalog_version` | `character varying(64)` | No |
| `workspace_path` | `text` | Yes |
| `lease_generation` | `bigint` | No |
| `lease_expires_at` | `timestamp with time zone` | Yes |
| `idempotency_key` | `character varying(128)` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_assignments_annotator_id_users` `FOREIGN KEY (annotator_id) REFERENCES annotation.users(id) ON DELETE RESTRICT`
- `fk_assignments_creator_id_users` `FOREIGN KEY (creator_id) REFERENCES annotation.users(id) ON DELETE RESTRICT`
- `fk_assignments_dataset_id_datasets` `FOREIGN KEY (dataset_id) REFERENCES annotation.datasets(id) ON DELETE RESTRICT`
- `pk_assignments` `PRIMARY KEY (id)`
- `uq_assignments_idempotency_key` `UNIQUE (idempotency_key)`

**Indexes**

- `CREATE INDEX ix_report_assignments_annotator_dataset ON annotation.assignments USING btree (annotator_id, dataset_id)`
- `CREATE UNIQUE INDEX pk_assignments ON annotation.assignments USING btree (id)`
- `CREATE UNIQUE INDEX uq_assignments_idempotency_key ON annotation.assignments USING btree (idempotency_key)`

### annotation.audit_events

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `user_id` | `bigint` | Yes |
| `action` | `character varying(64)` | No |
| `resource_type` | `character varying(64)` | No |
| `resource_id` | `character varying(64)` | No |
| `details` | `json` | No |
| `ip_address` | `character varying(45)` | Yes |
| `created_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_audit_events_user_id_users` `FOREIGN KEY (user_id) REFERENCES annotation.users(id) ON DELETE SET NULL`
- `pk_audit_events` `PRIMARY KEY (id)`

**Indexes**

- `CREATE INDEX ix_activity_audit_file ON annotation.audit_events USING btree (((details ->> 'file_id'::text)), created_at, id) WHERE ((resource_type)::text = 'REPORT_EVENT'::text)`
- `CREATE INDEX ix_reporting_event_image ON annotation.audit_events USING btree (resource_id, ((details ->> 'file_id'::text)), created_at, id) WHERE ((resource_type)::text = 'REPORT_EVENT'::text)`
- `CREATE INDEX ix_reporting_event_task ON annotation.audit_events USING btree (resource_id, created_at, id) WHERE ((resource_type)::text = 'REPORT_EVENT'::text)`
- `CREATE INDEX ix_reporting_event_time ON annotation.audit_events USING btree (created_at) WHERE ((resource_type)::text = 'REPORT_EVENT'::text)`
- `CREATE UNIQUE INDEX pk_audit_events ON annotation.audit_events USING btree (id)`

### annotation.background_declarations

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `assignment_id` | `bigint` | No |
| `file_id` | `bigint` | No |
| `annotator_id` | `bigint` | No |
| `reason` | `text` | Yes |
| `approval_state` | `character varying(32)` | No |
| `approved_by` | `bigint` | Yes |
| `approved_at` | `timestamp with time zone` | Yes |
| `created_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_background_declarations_annotator_id_users` `FOREIGN KEY (annotator_id) REFERENCES annotation.users(id) ON DELETE RESTRICT`
- `fk_background_declarations_approved_by_users` `FOREIGN KEY (approved_by) REFERENCES annotation.users(id) ON DELETE SET NULL`
- `fk_background_declarations_assignment_id_assignments` `FOREIGN KEY (assignment_id) REFERENCES annotation.assignments(id) ON DELETE RESTRICT`
- `fk_background_declarations_file_id_dataset_files` `FOREIGN KEY (file_id) REFERENCES annotation.dataset_files(id) ON DELETE RESTRICT`
- `pk_background_declarations` `PRIMARY KEY (id)`

**Indexes**

- `CREATE UNIQUE INDEX pk_background_declarations ON annotation.background_declarations USING btree (id)`

### annotation.daily_reports

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `report_date` | `date` | No |
| `generated_at` | `timestamp with time zone` | No |
| `payload` | `json` | No |

**Constraints**

- `pk_daily_reports` `PRIMARY KEY (report_date)`

**Indexes**

- `CREATE UNIQUE INDEX pk_daily_reports ON annotation.daily_reports USING btree (report_date)`

### annotation.dataset_directories

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `dataset_id` | `bigint` | No |
| `normalized_path` | `text` | No |
| `parent_path` | `text` | Yes |
| `direct_image_count` | `integer` | No |
| `direct_json_count` | `integer` | No |
| `direct_txt_count` | `integer` | No |
| `direct_other_count` | `integer` | No |
| `recursive_image_count` | `integer` | No |
| `recursive_json_count` | `integer` | No |
| `recursive_txt_count` | `integer` | No |
| `recursive_other_count` | `integer` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_dataset_directories_dataset_id_datasets` `FOREIGN KEY (dataset_id) REFERENCES annotation.datasets(id) ON DELETE CASCADE`
- `pk_dataset_directories` `PRIMARY KEY (id)`
- `uq_dataset_dir_path` `UNIQUE (dataset_id, normalized_path)`

**Indexes**

- `CREATE INDEX idx_dataset_dir_parent ON annotation.dataset_directories USING btree (dataset_id, parent_path)`
- `CREATE UNIQUE INDEX pk_dataset_directories ON annotation.dataset_directories USING btree (id)`
- `CREATE UNIQUE INDEX uq_dataset_dir_path ON annotation.dataset_directories USING btree (dataset_id, normalized_path)`

### annotation.dataset_files

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `dataset_id` | `bigint` | No |
| `normalized_path` | `text` | No |
| `basename` | `character varying(255)` | No |
| `extension` | `character varying(32)` | No |
| `category` | `character varying(32)` | No |
| `size` | `bigint` | No |
| `remote_mtime` | `timestamp with time zone` | Yes |
| `fingerprint` | `character varying(64)` | Yes |
| `catalog_version` | `character varying(64)` | No |
| `file_state` | `character varying(32)` | No |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_dataset_files_dataset_id_datasets` `FOREIGN KEY (dataset_id) REFERENCES annotation.datasets(id) ON DELETE CASCADE`
- `pk_dataset_files` `PRIMARY KEY (id)`
- `uq_dataset_file_path` `UNIQUE (dataset_id, normalized_path)`

**Indexes**

- `CREATE INDEX idx_dataset_file_cat_ver ON annotation.dataset_files USING btree (dataset_id, catalog_version)`
- `CREATE INDEX idx_dataset_file_lookup ON annotation.dataset_files USING btree (dataset_id, category, file_state)`
- `CREATE UNIQUE INDEX pk_dataset_files ON annotation.dataset_files USING btree (id)`
- `CREATE UNIQUE INDEX uq_dataset_file_path ON annotation.dataset_files USING btree (dataset_id, normalized_path)`

### annotation.dataset_sources

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `dataset_id` | `bigint` | No |
| `job_id` | `uuid` | No |
| `created_at` | `timestamp with time zone` | No |
| `created_by` | `bigint` | Yes |
| `preparation_status` | `character varying(16)` | No |

**Constraints**

- `fk_dataset_sources_created_by_users` `FOREIGN KEY (created_by) REFERENCES annotation.users(id) ON DELETE SET NULL`
- `fk_dataset_sources_dataset_id_datasets` `FOREIGN KEY (dataset_id) REFERENCES annotation.datasets(id) ON DELETE CASCADE`
- `fk_dataset_sources_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `pk_dataset_sources` `PRIMARY KEY (id)`

**Indexes**

- `CREATE INDEX ix_annotation_dataset_sources_dataset_id ON annotation.dataset_sources USING btree (dataset_id)`
- `CREATE INDEX ix_annotation_dataset_sources_job_id ON annotation.dataset_sources USING btree (job_id)`
- `CREATE UNIQUE INDEX pk_dataset_sources ON annotation.dataset_sources USING btree (id)`

### annotation.datasets

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `title` | `character varying(255)` | Yes |
| `name` | `character varying(128)` | No |
| `description` | `text` | Yes |
| `assigned_under` | `character varying(128)` | Yes |
| `project_status` | `character varying(32)` | No |
| `remote_name` | `character varying(64)` | No |
| `remote_path` | `text` | No |
| `catalog_state` | `character varying(32)` | No |
| `current_catalog_version` | `character varying(64)` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |
| `project_id` | `uuid` | Yes |

**Constraints**

- `fk_datasets_project_id` `FOREIGN KEY (project_id) REFERENCES curation.projects(id) ON DELETE SET NULL`
- `pk_datasets` `PRIMARY KEY (id)`
- `uq_datasets_name` `UNIQUE (name)`

**Indexes**

- `CREATE INDEX idx_datasets_project_id ON annotation.datasets USING btree (project_id)`
- `CREATE UNIQUE INDEX pk_datasets ON annotation.datasets USING btree (id)`
- `CREATE UNIQUE INDEX uq_datasets_name ON annotation.datasets USING btree (name)`

### annotation.devices

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `user_id` | `bigint` | No |
| `device_identifier` | `character varying(128)` | No |
| `name` | `character varying(128)` | No |
| `token_hash` | `character varying(255)` | No |
| `is_active` | `boolean` | No |
| `last_seen_at` | `timestamp with time zone` | Yes |
| `created_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_devices_user_id_users` `FOREIGN KEY (user_id) REFERENCES annotation.users(id) ON DELETE RESTRICT`
- `pk_devices` `PRIMARY KEY (id)`

**Indexes**

- `CREATE UNIQUE INDEX ix_annotation_devices_device_identifier ON annotation.devices USING btree (device_identifier)`
- `CREATE UNIQUE INDEX pk_devices ON annotation.devices USING btree (id)`

### annotation.sync_jobs

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `job_type` | `character varying(64)` | No |
| `status` | `character varying(32)` | No |
| `payload` | `json` | No |
| `attempts` | `integer` | No |
| `max_retries` | `integer` | No |
| `error` | `text` | Yes |
| `next_attempt_at` | `timestamp with time zone` | No |
| `claimed_worker` | `character varying(64)` | Yes |
| `claimed_at` | `timestamp with time zone` | Yes |
| `idempotency_key` | `character varying(128)` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `pk_sync_jobs` `PRIMARY KEY (id)`
- `uq_sync_jobs_idempotency_key` `UNIQUE (idempotency_key)`

**Indexes**

- `CREATE INDEX idx_sync_jobs_queue ON annotation.sync_jobs USING btree (status, next_attempt_at)`
- `CREATE UNIQUE INDEX pk_sync_jobs ON annotation.sync_jobs USING btree (id)`
- `CREATE UNIQUE INDEX uq_sync_jobs_idempotency_key ON annotation.sync_jobs USING btree (idempotency_key)`

### annotation.users

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `bigint` | No |
| `username` | `character varying(64)` | No |
| `password_hash` | `character varying(255)` | No |
| `role` | `character varying(32)` | No |
| `is_active` | `boolean` | No |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `pk_users` `PRIMARY KEY (id)`

**Indexes**

- `CREATE UNIQUE INDEX ix_annotation_users_username ON annotation.users USING btree (username)`
- `CREATE UNIQUE INDEX pk_users ON annotation.users USING btree (id)`

### curation.ai_predictions

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `project_id` | `uuid` | Yes |
| `job_id` | `uuid` | Yes |
| `asset_id` | `uuid` | No |
| `model_name` | `character varying(64)` | No |
| `model_version` | `character varying(64)` | Yes |
| `class_id` | `integer` | Yes |
| `class_name` | `character varying(128)` | No |
| `confidence` | `double precision` | No |
| `image_width` | `integer` | Yes |
| `image_height` | `integer` | Yes |
| `bbox_xyxy` | `jsonb` | Yes |
| `mask_polygon` | `jsonb` | Yes |
| `segmentation_format` | `character varying(32)` | No |
| `status` | `character varying(32)` | No |
| `prediction_metadata` | `jsonb` | No |
| `created_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_ai_predictions_asset_id_assets` `FOREIGN KEY (asset_id) REFERENCES curation.assets(id) ON DELETE CASCADE`
- `fk_ai_predictions_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `fk_ai_predictions_project_id_projects` `FOREIGN KEY (project_id) REFERENCES curation.projects(id) ON DELETE CASCADE`
- `pk_ai_predictions` `PRIMARY KEY (id)`

**Indexes**

- `CREATE INDEX idx_ai_predictions_asset ON curation.ai_predictions USING btree (asset_id)`
- `CREATE INDEX idx_ai_predictions_job ON curation.ai_predictions USING btree (job_id)`
- `CREATE INDEX idx_ai_predictions_project ON curation.ai_predictions USING btree (project_id)`
- `CREATE INDEX idx_ai_predictions_status ON curation.ai_predictions USING btree (status)`
- `CREATE INDEX ix_ai_predictions_asset_id ON curation.ai_predictions USING btree (asset_id)`
- `CREATE UNIQUE INDEX pk_ai_predictions ON curation.ai_predictions USING btree (id)`

### curation.annotation_reviews

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `project_id` | `uuid` | No |
| `asset_id` | `uuid` | No |
| `prediction_id` | `uuid` | Yes |
| `task_type` | `character varying(64)` | No |
| `annotation_data` | `jsonb` | No |
| `review_status` | `character varying(32)` | No |
| `reviewed_by` | `bigint` | Yes |
| `revision_number` | `integer` | No |
| `comments` | `text` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_annotation_reviews_asset_id_assets` `FOREIGN KEY (asset_id) REFERENCES curation.assets(id) ON DELETE CASCADE`
- `fk_annotation_reviews_prediction_id_ai_predictions` `FOREIGN KEY (prediction_id) REFERENCES curation.ai_predictions(id) ON DELETE SET NULL`
- `fk_annotation_reviews_project_id_projects` `FOREIGN KEY (project_id) REFERENCES curation.projects(id) ON DELETE CASCADE`
- `fk_annotation_reviews_reviewed_by_users` `FOREIGN KEY (reviewed_by) REFERENCES annotation.users(id) ON DELETE SET NULL`
- `pk_annotation_reviews` `PRIMARY KEY (id)`

**Indexes**

- `CREATE INDEX idx_annotation_reviews_asset ON curation.annotation_reviews USING btree (asset_id)`
- `CREATE INDEX idx_annotation_reviews_project ON curation.annotation_reviews USING btree (project_id)`
- `CREATE INDEX idx_annotation_reviews_status ON curation.annotation_reviews USING btree (review_status)`
- `CREATE INDEX ix_annotation_reviews_asset_id ON curation.annotation_reviews USING btree (asset_id)`
- `CREATE UNIQUE INDEX pk_annotation_reviews ON curation.annotation_reviews USING btree (id)`

### curation.assets

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `job_id` | `uuid` | No |
| `job_source_task_id` | `uuid` | No |
| `source_type` | `character varying(32)` | No |
| `source_item_id` | `character varying(512)` | No |
| `source_url` | `text` | Yes |
| `dataset_identifier` | `character varying(255)` | Yes |
| `license` | `character varying(255)` | Yes |
| `original_name` | `character varying(500)` | Yes |
| `width` | `integer` | Yes |
| `height` | `integer` | Yes |
| `file_format` | `character varying(16)` | Yes |
| `checksum_sha256` | `character varying(64)` | Yes |
| `phash` | `character varying(16)` | Yes |
| `embedding` | `jsonb` | Yes |
| `nas_path` | `text` | Yes |
| `annotation_format` | `character varying(16)` | No |
| `annotation_nas_path` | `text` | Yes |
| `classes` | `jsonb` | No |
| `batch_id` | `uuid` | Yes |
| `window_id` | `uuid` | Yes |
| `status` | `character varying(32)` | No |
| `relevance_score` | `double precision` | Yes |
| `is_duplicate_of` | `uuid` | Yes |
| `asset_metadata` | `jsonb` | No |
| `discovered_at` | `timestamp with time zone` | No |
| `promoted_at` | `timestamp with time zone` | Yes |

**Constraints**

- `fk_assets_batch_id_image_batches` `FOREIGN KEY (batch_id) REFERENCES curation.image_batches(id) ON DELETE SET NULL`
- `fk_assets_is_duplicate_of_assets` `FOREIGN KEY (is_duplicate_of) REFERENCES curation.assets(id) ON DELETE SET NULL`
- `fk_assets_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `fk_assets_job_source_task_id_job_source_tasks` `FOREIGN KEY (job_source_task_id) REFERENCES curation.job_source_tasks(id) ON DELETE CASCADE`
- `fk_assets_window_id_candidate_windows` `FOREIGN KEY (window_id) REFERENCES curation.candidate_windows(id) ON DELETE SET NULL`
- `pk_assets` `PRIMARY KEY (id)`
- `uq_assets_job_id_source_type_source_item_id` `UNIQUE (job_id, source_type, source_item_id)`

**Indexes**

- `CREATE INDEX ix_assets_batch_id ON curation.assets USING btree (batch_id)`
- `CREATE INDEX ix_assets_checksum_sha256 ON curation.assets USING btree (checksum_sha256)`
- `CREATE INDEX ix_assets_is_duplicate_of ON curation.assets USING btree (is_duplicate_of)`
- `CREATE INDEX ix_assets_job_id_status ON curation.assets USING btree (job_id, status)`
- `CREATE INDEX ix_assets_phash ON curation.assets USING btree (phash)`
- `CREATE INDEX ix_assets_source_type_item_id ON curation.assets USING btree (source_type, source_item_id)`
- `CREATE INDEX ix_assets_status ON curation.assets USING btree (status)`
- `CREATE INDEX ix_assets_window_id ON curation.assets USING btree (window_id)`
- `CREATE UNIQUE INDEX pk_assets ON curation.assets USING btree (id)`
- `CREATE UNIQUE INDEX uq_assets_job_id_source_type_source_item_id ON curation.assets USING btree (job_id, source_type, source_item_id)`

### curation.candidate_reservations

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `window_id` | `uuid` | No |
| `batch_id` | `uuid` | No |
| `job_id` | `uuid` | No |
| `job_source_task_id` | `uuid` | No |
| `source_type` | `character varying(32)` | No |
| `source_item_id` | `character varying(512)` | No |
| `status` | `character varying(16)` | No |
| `asset_id` | `uuid` | Yes |
| `lease_expires_at` | `timestamp with time zone` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_candidate_reservations_asset_id_assets` `FOREIGN KEY (asset_id) REFERENCES curation.assets(id) ON DELETE SET NULL`
- `fk_candidate_reservations_batch_id_image_batches` `FOREIGN KEY (batch_id) REFERENCES curation.image_batches(id) ON DELETE CASCADE`
- `fk_candidate_reservations_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `fk_candidate_reservations_job_source_task_id_job_source_tasks` `FOREIGN KEY (job_source_task_id) REFERENCES curation.job_source_tasks(id) ON DELETE CASCADE`
- `fk_candidate_reservations_window_id_candidate_windows` `FOREIGN KEY (window_id) REFERENCES curation.candidate_windows(id) ON DELETE CASCADE`
- `pk_candidate_reservations` `PRIMARY KEY (id)`
- `uq_candidate_reservation_batch_source_item` `UNIQUE (batch_id, source_type, source_item_id)`

**Indexes**

- `CREATE INDEX ix_candidate_reservations_asset_id ON curation.candidate_reservations USING btree (asset_id)`
- `CREATE INDEX ix_candidate_reservations_batch_status ON curation.candidate_reservations USING btree (batch_id, status)`
- `CREATE INDEX ix_candidate_reservations_owner ON curation.candidate_reservations USING btree (job_source_task_id, status)`
- `CREATE INDEX ix_candidate_reservations_window_status ON curation.candidate_reservations USING btree (window_id, status)`
- `CREATE UNIQUE INDEX pk_candidate_reservations ON curation.candidate_reservations USING btree (id)`
- `CREATE UNIQUE INDEX uq_candidate_reservation_batch_source_item ON curation.candidate_reservations USING btree (batch_id, source_type, source_item_id)`

### curation.candidate_windows

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `batch_id` | `uuid` | No |
| `job_id` | `uuid` | No |
| `window_index` | `integer` | No |
| `candidate_limit` | `integer` | No |
| `status` | `character varying(16)` | No |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |
| `completed_at` | `timestamp with time zone` | Yes |

**Constraints**

- `fk_candidate_windows_batch_id_image_batches` `FOREIGN KEY (batch_id) REFERENCES curation.image_batches(id) ON DELETE CASCADE`
- `fk_candidate_windows_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `pk_candidate_windows` `PRIMARY KEY (id)`
- `uq_candidate_windows_batch_index` `UNIQUE (batch_id, window_index)`

**Indexes**

- `CREATE INDEX ix_candidate_windows_batch_status ON curation.candidate_windows USING btree (batch_id, status)`
- `CREATE INDEX ix_candidate_windows_job_status ON curation.candidate_windows USING btree (job_id, status)`
- `CREATE UNIQUE INDEX pk_candidate_windows ON curation.candidate_windows USING btree (id)`
- `CREATE UNIQUE INDEX uq_candidate_windows_batch_index ON curation.candidate_windows USING btree (batch_id, window_index)`

### curation.credentials

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `source_type` | `character varying(32)` | No |
| `label` | `character varying(255)` | No |
| `key_name` | `character varying(128)` | No |
| `encrypted_value` | `bytea` | No |
| `is_active` | `boolean` | No |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |
| `last_used_at` | `timestamp with time zone` | Yes |

**Constraints**

- `pk_credentials` `PRIMARY KEY (id)`

**Indexes**

- `CREATE UNIQUE INDEX pk_credentials ON curation.credentials USING btree (id)`

### curation.dataset_versions

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `project_id` | `uuid` | No |
| `version_tag` | `character varying(32)` | No |
| `task_type` | `character varying(64)` | No |
| `total_images` | `integer` | No |
| `total_annotations` | `integer` | No |
| `export_format` | `character varying(64)` | No |
| `storage_path` | `text` | No |
| `manifest` | `jsonb` | No |
| `created_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_dataset_versions_project_id_projects` `FOREIGN KEY (project_id) REFERENCES curation.projects(id) ON DELETE CASCADE`
- `pk_dataset_versions` `PRIMARY KEY (id)`
- `uq_project_version_tag` `UNIQUE (project_id, version_tag)`

**Indexes**

- `CREATE INDEX idx_dataset_versions_project ON curation.dataset_versions USING btree (project_id)`
- `CREATE UNIQUE INDEX pk_dataset_versions ON curation.dataset_versions USING btree (id)`
- `CREATE UNIQUE INDEX uq_project_version_tag ON curation.dataset_versions USING btree (project_id, version_tag)`

### curation.export_jobs

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `job_id` | `uuid` | No |
| `status` | `character varying(16)` | No |
| `format` | `character varying(16)` | No |
| `filter` | `jsonb` | No |
| `file_path` | `text` | Yes |
| `file_size_bytes` | `bigint` | Yes |
| `asset_count` | `integer` | Yes |
| `processed_count` | `integer` | No |
| `requested_at` | `timestamp with time zone` | No |
| `completed_at` | `timestamp with time zone` | Yes |
| `error_message` | `text` | Yes |

**Constraints**

- `fk_export_jobs_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `pk_export_jobs` `PRIMARY KEY (id)`

**Indexes**

- `CREATE UNIQUE INDEX pk_export_jobs ON curation.export_jobs USING btree (id)`

### curation.image_batches

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `job_id` | `uuid` | No |
| `batch_index` | `integer` | No |
| `target_image_count` | `integer` | No |
| `accepted_image_count` | `integer` | No |
| `rejected_image_count` | `integer` | No |
| `duplicate_image_count` | `integer` | No |
| `uncertain_image_count` | `integer` | No |
| `error_image_count` | `integer` | No |
| `local_staging_path` | `text` | Yes |
| `manifest_path` | `text` | Yes |
| `status` | `character varying(32)` | No |
| `batch_metadata` | `jsonb` | No |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |
| `completed_at` | `timestamp with time zone` | Yes |

**Constraints**

- `fk_image_batches_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `pk_image_batches` `PRIMARY KEY (id)`
- `uq_image_batches_job_id_batch_index` `UNIQUE (job_id, batch_index)`

**Indexes**

- `CREATE INDEX ix_image_batches_job_id ON curation.image_batches USING btree (job_id)`
- `CREATE INDEX ix_image_batches_status ON curation.image_batches USING btree (status)`
- `CREATE UNIQUE INDEX pk_image_batches ON curation.image_batches USING btree (id)`
- `CREATE UNIQUE INDEX uq_image_batches_job_id_batch_index ON curation.image_batches USING btree (job_id, batch_index)`

### curation.job_source_tasks

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `job_id` | `uuid` | No |
| `source_type` | `character varying(32)` | No |
| `status` | `character varying(32)` | No |
| `checkpoint` | `jsonb` | No |
| `discovered_count` | `integer` | No |
| `downloaded_count` | `integer` | No |
| `accepted_count` | `integer` | No |
| `rejected_count` | `integer` | No |
| `error_count` | `integer` | No |
| `last_heartbeat_at` | `timestamp with time zone` | Yes |
| `retries` | `integer` | No |
| `error_message` | `text` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `started_at` | `timestamp with time zone` | Yes |
| `completed_at` | `timestamp with time zone` | Yes |

**Constraints**

- `fk_job_source_tasks_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `pk_job_source_tasks` `PRIMARY KEY (id)`
- `uq_job_source_tasks_job_id_source_type` `UNIQUE (job_id, source_type)`

**Indexes**

- `CREATE UNIQUE INDEX pk_job_source_tasks ON curation.job_source_tasks USING btree (id)`
- `CREATE UNIQUE INDEX uq_job_source_tasks_job_id_source_type ON curation.job_source_tasks USING btree (job_id, source_type)`

### curation.jobs

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `name` | `character varying(255)` | Yes |
| `query` | `text` | No |
| `sources` | `jsonb` | No |
| `target_count` | `integer` | Yes |
| `deadline_at` | `timestamp with time zone` | Yes |
| `scheduled_start_at` | `timestamp with time zone` | Yes |
| `schedule_cron` | `character varying(128)` | Yes |
| `schedule_timezone` | `character varying(64)` | No |
| `next_run_at` | `timestamp with time zone` | Yes |
| `last_run_at` | `timestamp with time zone` | Yes |
| `parent_job_id` | `uuid` | Yes |
| `status` | `character varying(32)` | No |
| `completion_reason` | `character varying(32)` | Yes |
| `config` | `jsonb` | No |
| `discovered_count` | `integer` | No |
| `downloaded_count` | `integer` | No |
| `accepted_count` | `integer` | No |
| `rejected_count` | `integer` | No |
| `duplicate_count` | `integer` | No |
| `error_message` | `text` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |
| `started_at` | `timestamp with time zone` | Yes |
| `completed_at` | `timestamp with time zone` | Yes |
| `project_id` | `uuid` | Yes |

**Constraints**

- `fk_jobs_parent_job_id_jobs` `FOREIGN KEY (parent_job_id) REFERENCES curation.jobs(id) ON DELETE SET NULL`
- `fk_jobs_project_id` `FOREIGN KEY (project_id) REFERENCES curation.projects(id) ON DELETE SET NULL`
- `pk_jobs` `PRIMARY KEY (id)`

**Indexes**

- `CREATE INDEX idx_jobs_project_id ON curation.jobs USING btree (project_id)`
- `CREATE INDEX ix_jobs_status ON curation.jobs USING btree (status)`
- `CREATE INDEX ix_jobs_status_next_run_at ON curation.jobs USING btree (status, next_run_at)`
- `CREATE INDEX ix_jobs_status_scheduled_start_at ON curation.jobs USING btree (status, scheduled_start_at)`
- `CREATE UNIQUE INDEX pk_jobs ON curation.jobs USING btree (id)`

### curation.nas_config

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `integer` | No |
| `protocol` | `character varying(16)` | No |
| `host` | `character varying(255)` | No |
| `port` | `integer` | Yes |
| `share` | `character varying(512)` | No |
| `base_path` | `character varying(1024)` | No |
| `storage_path` | `character varying(1024)` | No |
| `use_as_storage` | `boolean` | No |
| `auth_mode` | `character varying(16)` | No |
| `username` | `character varying(255)` | No |
| `domain` | `character varying(255)` | No |
| `encrypted_password` | `bytea` | Yes |
| `use_tls` | `boolean` | No |
| `verify_tls` | `boolean` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `ck_nas_config_singleton` `CHECK ((id = 1))`
- `pk_nas_config` `PRIMARY KEY (id)`

**Indexes**

- `CREATE UNIQUE INDEX pk_nas_config ON curation.nas_config USING btree (id)`

### curation.nas_transfer_batches

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `batch_id` | `uuid` | No |
| `job_id` | `uuid` | No |
| `window_id` | `uuid` | Yes |
| `remote_path` | `text` | No |
| `transfer_status` | `character varying(32)` | No |
| `attempt_count` | `integer` | No |
| `total_files` | `integer` | No |
| `uploaded_files` | `integer` | No |
| `failed_files` | `integer` | No |
| `pending_files` | `integer` | No |
| `bytes_transferred` | `bigint` | No |
| `started_at` | `timestamp with time zone` | Yes |
| `completed_at` | `timestamp with time zone` | Yes |
| `verification_status` | `character varying(32)` | Yes |
| `transfer_metadata` | `jsonb` | No |
| `staging_cleanup_status` | `character varying(32)` | No |
| `staging_cleaned_at` | `timestamp with time zone` | Yes |
| `last_error` | `text` | Yes |
| `checksum` | `character varying(64)` | Yes |
| `verified_at` | `timestamp with time zone` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |

**Constraints**

- `fk_nas_transfer_batches_batch_id_image_batches` `FOREIGN KEY (batch_id) REFERENCES curation.image_batches(id) ON DELETE CASCADE`
- `fk_nas_transfer_batches_job_id_jobs` `FOREIGN KEY (job_id) REFERENCES curation.jobs(id) ON DELETE CASCADE`
- `fk_nas_transfer_batches_window_id_candidate_windows` `FOREIGN KEY (window_id) REFERENCES curation.candidate_windows(id) ON DELETE SET NULL`
- `pk_nas_transfer_batches` `PRIMARY KEY (id)`

**Indexes**

- `CREATE INDEX ix_nas_transfer_batches_batch_id ON curation.nas_transfer_batches USING btree (batch_id)`
- `CREATE INDEX ix_nas_transfer_batches_job_id ON curation.nas_transfer_batches USING btree (job_id)`
- `CREATE INDEX ix_nas_transfer_batches_staging_cleanup_status ON curation.nas_transfer_batches USING btree (staging_cleanup_status)`
- `CREATE INDEX ix_nas_transfer_batches_transfer_status ON curation.nas_transfer_batches USING btree (transfer_status)`
- `CREATE UNIQUE INDEX ix_nas_transfer_batches_window_id ON curation.nas_transfer_batches USING btree (window_id)`
- `CREATE UNIQUE INDEX pk_nas_transfer_batches ON curation.nas_transfer_batches USING btree (id)`

### curation.projects

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `id` | `uuid` | No |
| `project_code` | `character varying(32)` | No |
| `name` | `character varying(255)` | No |
| `description` | `text` | Yes |
| `task_type` | `character varying(64)` | No |
| `target_labels` | `jsonb` | No |
| `target_count` | `integer` | No |
| `status` | `character varying(32)` | No |
| `created_by` | `bigint` | Yes |
| `created_at` | `timestamp with time zone` | No |
| `updated_at` | `timestamp with time zone` | No |
| `storage_destination` | `character varying(32)` | No |
| `nas_path` | `text` | Yes |
| `label_taxonomy` | `jsonb` | No |
| `ai_config` | `jsonb` | No |
| `source_config` | `jsonb` | No |
| `dataset_goal` | `jsonb` | No |

**Constraints**

- `fk_projects_created_by_users` `FOREIGN KEY (created_by) REFERENCES annotation.users(id) ON DELETE SET NULL`
- `pk_projects` `PRIMARY KEY (id)`
- `uq_projects_project_code` `UNIQUE (project_code)`

**Indexes**

- `CREATE INDEX idx_projects_code ON curation.projects USING btree (project_code)`
- `CREATE INDEX idx_projects_status ON curation.projects USING btree (status)`
- `CREATE UNIQUE INDEX pk_projects ON curation.projects USING btree (id)`
- `CREATE UNIQUE INDEX uq_projects_project_code ON curation.projects USING btree (project_code)`

### public.alembic_version

| Column | PostgreSQL type | Nullable |
|---|---|---|
| `version_num` | `character varying(32)` | No |

**Constraints**

- `alembic_version_pkc` `PRIMARY KEY (version_num)`

**Indexes**

- `CREATE UNIQUE INDEX alembic_version_pkc ON public.alembic_version USING btree (version_num)`
