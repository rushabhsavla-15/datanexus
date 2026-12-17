# DataNexus — Complete Project, Architecture & Business Overview

> **Purpose:** Share-ready documentation for technical and non-technical audiences.
> **Repository:** `unified_platform`
> **As-is scope:** The implementation described here is based on the repository and current Docker Compose configuration. Older historical documents may contain superseded architecture or port information.

## 1. Executive Summary

**DataNexus** is an enterprise-style, end-to-end computer vision data platform. It connects the normally separate activities of finding data, collecting and filtering it, organizing a dataset, assigning human annotation work, reviewing results, producing dataset versions, and exporting training data.

The platform lets an organization:

1. Define a computer vision project, task type, target classes, and data goal.
2. Collect images or video-derived frames from public datasets, Kaggle, Roboflow, YouTube, web search, or a NAS.
3. Remove duplicates and low-relevance images using perceptual and AI similarity checks.
4. Convert collected images into a structured, searchable annotation dataset.
5. Automatically create draft annotations using SAM 3.1 or reuse existing labels.
6. Assign disjoint batches to annotators without double-assignment.
7. Annotate through X-AnyLabeling on dedicated workstations.
8. Review and approve or reject submissions.
9. Freeze project versions and export training-ready datasets.
10. Track users, devices, operational activity, synchronization status, and audit history.

Its core business value is **traceability and repeatability**: each image can be traced to its source, collection job, project, curation decision, assignment, annotator, submitted label, review decision, dataset version, and export.

## 2. Business Problem

Computer vision teams usually operate several disconnected tools:

- Data sourcing scripts or search tools
- Dataset download utilities
- Image filtering or deduplication notebooks
- Storage and NAS management
- Annotation applications
- Spreadsheet or ad-hoc work allocation
- Separate review and export tools
- Independent reporting and audit processes

This fragmentation creates operational problems:

- Duplicate work and accidental re-labeling
- Poor data provenance
- Unclear ownership of annotation batches
- Slow handoff from collection to annotation
- Hard-to-reproduce dataset versions
- Difficult quality control
- No unified view of project progress
- Manual synchronization with NAS storage

DataNexus brings these responsibilities into one system with shared projects and persistent database records.

## 3. Intended Users

### Super Admin
- Unrestricted system access
- User and role management
- Project and system administration
- Highest-level operational control

### Data Engineer
- Creates projects and taxonomies
- Configures collection sources and credentials
- Starts, pauses, resumes, or cancels collection runs
- Reviews curation output
- Initiates handoff to annotation
- Creates dataset versions and exports

### Annotation Manager
- Creates and manages annotation datasets
- Allocates work to annotators
- Reviews assignment status
- Reviews and approves or rejects annotations
- Handles rework and background declarations

### Annotator
- Uses the desktop workstation client
- Downloads an assigned batch
- Annotates images in X-AnyLabeling
- Submits annotations and synchronization status

## 4. Core Capabilities

### 4.1 Project Management

Projects act as the central organizational container. A project can define:

- Project name and description
- Project code
- Task type, such as object detection, segmentation, classification, OCR, or keypoint work
- Target class/label taxonomy
- Label names, synonyms, prompts, and IDs
- Target dataset size
- Source configuration
- AI configuration
- Storage destination
- NAS path
- Status and timestamps

Projects own collection jobs, datasets, AI predictions, review records, assignments, and frozen dataset versions.

### 4.2 Data Collection

The platform supports sources such as:

- Kaggle
- Roboflow
- YouTube videos
- DuckDuckGo web image search
- COCO
- Open Images
- Pascal VOC
- KITTI
- nuImages
- DAVIS
- SUN RGB-D
- Visual Genome
- NAS network shares

Collection jobs track discovery, download, standardization, filtering, accepted assets, rejected assets, duplicate assets, and source-level progress.

### 4.3 Curation and Filtering

Curation uses a mixture of traditional and AI techniques:

- Download validation and standardization
- Perceptual hash calculation
- CLIP image embeddings
- CLIP relevance filtering
- Semantic and perceptual deduplication
- Optional SAM 3.1 concept-based filtering
- Video scene/frame extraction
- Image-batch processing
- Progress and event reporting

This is intended to reduce irrelevant and repeated images before annotation, lowering labeling cost.

### 4.4 Sourcing-to-Annotation Handoff

A completed collection job can be converted into an annotation dataset.

The handoff is idempotent:

- If the job has already been handed off, the existing dataset is reused.
- Repeated handoff requests do not create duplicate datasets.

During handoff:

- Completed assets become dataset files.
- Existing sidecar labels can be reused and converted.
- Images without labels can receive SAM 3.1 concept-prompted draft annotations.
- AI predictions and human review records are persisted.
- X-AnyLabeling JSON and YOLO label files can be generated.
- The resulting dataset is marked ready for assignment.

### 4.5 NAS and Existing Dataset Scanning

The platform can browse NAS-backed folders and catalog existing images and labels.

Supported storage/transfer approaches include:

- Local filesystem storage
- rclone-backed remote storage
- SFTP
- SMB
- FTP
- WebDAV
- NFS
- Local adapters

The platform recognizes image files and matching sidecar labels, builds a directory/file catalog, and makes eligible files available for assignment.

### 4.6 Atomic Annotation Assignment

Annotation work is allocated at the database level so multiple managers cannot assign the same image twice.

Core safeguards include:

- `FOR UPDATE SKIP LOCKED` for concurrent allocation
- A primary-key claim record per image
- Assignment status and lease tracking
- Ownership generation numbers
- Idempotency keys
- Assignment pause, resume, cancel, approval, and denial workflows

A submission with a stale ownership generation is rejected if the assignment was reassigned or revoked.

### 4.7 Desktop Annotation

The desktop application is a Python Tkinter client that:

- Logs into the platform
- Retrieves assigned datasets and manifests
- Downloads image bundles
- Maintains a local work area and cache
- Opens X-AnyLabeling
- Tracks activity and synchronization
- Uploads completed labels in batches or individually
- Handles lease and submission conflict information

The workstation client is packaged and downloaded through the web API for Windows and Linux setup.

### 4.8 Review and Quality Assurance

Review functionality supports:

- Submission inspection
- Image and label visualization
- Annotation approval or rejection
- Rework reasons
- Revision tracking
- AI prediction review
- Background/no-object declarations
- Review summaries
- Assignment completion approval or denial

### 4.9 Reporting and Export

The platform provides:

- Dashboard metrics
- Project statistics
- Assignment overview
- Review summaries
- Historical reports
- Downloadable reports
- Dataset freezing and version records
- Dataset exports

Export formats include:

- YOLO
- COCO JSON
- Pascal VOC XML
- General JSON/data-archive workflows

## 5. Main User Journeys

### 5.1 Administrator Setup

1. Log in.
2. Create or manage users and roles.
3. Configure storage, NAS access, and API credentials.
4. Monitor health and activity.

### 5.2 Data Engineer Journey

1. Create a project.
2. Define task type and target classes.
3. Configure storage and source settings.
4. Launch a collection job.
5. Monitor discovery, downloading, filtering, and asset acceptance.
6. Review collected assets and duplicates.
7. Send accepted assets to annotation.
8. Freeze an approved dataset version.
9. Export it for model training.

### 5.3 Annotation Manager Journey

1. Open project data or dataset catalog.
2. Inspect eligible files.
3. Create an atomic assignment for an annotator.
4. Monitor preparation and assignment status.
5. Review submitted work.
6. Approve, reject, or return work for rework.

### 5.4 Annotator Journey

1. Open the desktop client.
2. Authenticate and synchronize assignments.
3. Download the assigned workspace.
4. Annotate images in X-AnyLabeling.
5. Submit work to the server.
6. Wait for acceptance or rework instructions.

## 6. High-Level Architecture

```mermaid
flowchart TB
    Browser[Browser / React 19] --> Nginx[Nginx Gateway]
    Desktop[Desktop Python Client + X-AnyLabeling] --> Nginx

    Nginx --> API[FastAPI API]

    API --> PostgreSQL[(PostgreSQL 16)]
    API --> Redis[(Redis 7)]

    Redis --> WorkerIO[Celery I/O Worker]
    Redis --> WorkerBatch[Celery Batch Worker]
    Redis --> WorkerGPU[Optional GPU Worker]
    Redis --> Reporting[Reporting Worker]
    Redis --> Beat[Celery Beat Scheduler]

    WorkerIO --> PostgreSQL
    WorkerBatch --> PostgreSQL
    WorkerGPU --> PostgreSQL
    Reporting --> PostgreSQL

    WorkerIO --> Storage[Local Work / Staging / NAS]
    WorkerBatch --> Storage
    WorkerGPU --> Storage

    External[Kaggle, Roboflow, YouTube, Web, Public Datasets] --> WorkerIO
    Storage --> SyncWorker[Durable Sync Worker]
    SyncWorker --> PostgreSQL
    SyncWorker --> Storage
```

### React Web Application

- React 19
- TypeScript
- Vite 8
- Tailwind CSS 4
- TanStack React Query
- React Router
- Radix UI
- React Hook Form and Zod
- Lucide icons
- Sonner notifications

Primary routes include Dashboard, Projects, Team, Activity, Reports, Settings, Curation Jobs, Datasets, Assignments, and Review.

### FastAPI Backend

The backend exposes REST APIs and WebSockets for:

- Authentication and users
- Projects and project dashboard metrics
- Curation jobs and assets
- NAS browsing and storage
- Datasets and dataset files
- Assignments and submissions
- AI predictions and review decisions
- Handoff
- Reporting
- Desktop compatibility
- Annotation activity
- Live job progress

### PostgreSQL

PostgreSQL 16 stores all persistent business records.

The database is partitioned into two schemas:

- `curation`: projects, collection jobs, sources, assets, credentials, exports, AI predictions, review records, and versions
- `annotation`: users, devices, datasets, files, assignments, claims, submissions, sync jobs, and audit events

### Redis

Redis provides:

- Celery broker and result backend
- Login rate limiting
- Progress and operational signaling
- Scheduled task coordination

### Celery Workers

- **I/O worker:** discovery, downloading, standardization, cleanup, orchestration, and export queues
- **Batch worker:** batch lifecycle and processing
- **GPU worker:** filtering and SAM 3.1 auto-annotation; optional Docker profile
- **Reporting worker:** report generation
- **Beat:** recurring scheduling and reconciliation
- **Sync worker:** durable PostgreSQL-backed NAS assignment, catalog, and upload operations
- **Flower:** Celery worker monitoring

### Storage

Three storage classes are used:

- `/app/work_data`: active downloads and frame extraction
- `/app/staging`: bounded temporary staging
- `/data` and `/app/nas_data`: datasets and network storage

## 7. Data Model Summary

### Curation Schema

Key entities:

- `projects`
- `jobs`
- `job_source_tasks`
- `assets`
- `image_batches`
- `candidate_windows`
- `candidate_reservations`
- `nas_transfer_batches`
- `credentials`
- `export_jobs`
- `nas_config`
- `ai_predictions`
- `annotation_reviews`
- `dataset_versions`

### Annotation Schema

Key entities:

- `users`
- `devices`
- `datasets`
- `dataset_sources`
- `dataset_directories`
- `dataset_files`
- `assignments`
- `assignment_items`
- `active_image_claims`
- `annotation_submissions`
- `background_declarations`
- `sync_jobs`
- `audit_events`

## 8. Security Model

The implemented security model includes:

- Argon2id password hashing
- HS256 JWT authentication
- HttpOnly session cookies
- CSRF double-submit protection for cookie-authenticated state changes
- Redis login throttling
- Role-based authorization
- Fernet encryption for third-party credentials
- Desktop API-key/device compatibility paths
- Deactivated-user rejection
- Assignment lease-generation validation
- Persistent authentication and operational audit events
- Data deletion safeguards for linked users and business records

Important production hardening actions should include:

- Replace all default application, database, bootstrap, encryption, and API-key secrets
- Remove or disable public API-key fallback in production
- Authenticate the Flower dashboard
- Restrict CORS origins
- Use TLS for external access
- Lock down Docker and NAS credentials
- Review `/ready` and health-check behavior
- Regularly test database and volume backups

## 9. Deployment

Docker Compose orchestrates PostgreSQL, Redis, API, I/O workers, batch worker, optional GPU worker, Beat, sync worker, reporting worker, Flower, and Nginx.

### Host Entry Points

- Web application and API gateway: `8082`
- Desktop compatibility gateway: `8083`
- Additional gateway listener: `8084`
- PostgreSQL: `5436`
- Redis: `6378`
- Flower: `5555`

The API and workers communicate internally on port `8000` and Docker network `unified_net`.

### GPU Operation

The GPU worker is behind the Docker Compose `gpu` profile. Start it with:

```bash
COMPOSE_PROFILES=gpu ./scripts/start.sh
```

Without the GPU worker, filtering or SAM 3.1 tasks may remain queued even though Redis is healthy.

### Typical Operations

- `./scripts/start.sh`
- `./scripts/stop.sh`
- `./scripts/health.sh`
- `docker compose ps`
- `docker compose logs -f api worker-io worker-batch sync-worker`
- `docker compose --profile gpu logs -f worker-gpu`

## 10. Development and Testing

### Backend

- Python 3.13
- FastAPI
- SQLAlchemy
- Alembic
- pytest
- uv dependency management
- Real PostgreSQL integration tests
- CSRF and RBAC tests
- Desktop compatibility tests
- Worker and concurrency tests
- Handoff tests
- Production-readiness tests

### Frontend

- TypeScript
- Vite build
- Vitest
- Testing Library
- MSW
- Playwright
- Oxlint

### Desktop

- Python Tkinter GUI
- HTTPX API client
- Local SQLite/filesystem cache
- X-AnyLabeling integration
- Linux and Windows setup scripts

## 11. Key Technical Differentiators

1. **Unified project model:** one project connects collection, datasets, assignments, reviews, versions, and exports.
2. **Persistent cross-domain lineage:** source jobs link to curated assets and annotation datasets.
3. **Database-backed concurrency control:** no double assignment under concurrent requests.
4. **Durable synchronization:** PostgreSQL sync jobs survive worker or service restarts.
5. **Lease protection:** stale submissions cannot overwrite reassigned work.
6. **NAS-first workflow:** network storage is a first-class source and destination.
7. **AI-assisted labeling:** SAM 3.1 can generate draft annotations from project concepts.
8. **Desktop compatibility:** the new unified backend supports the existing annotator client protocol.
9. **Task-aware output:** project task type influences dataset structure and export behavior.
10. **Full operational visibility:** dashboards, audit events, activity, sync jobs, Celery, and reports.

## 12. Current Risks and Caveats

These points should be understood when presenting or auditing the project:

- Some default secrets and bootstrap credentials must be replaced before public deployment.
- The API-key fallback can grant super-admin-equivalent access if not restricted or removed.
- Flower should be protected behind authentication or private networking.
- `/ready` currently emphasizes Redis health and should also verify PostgreSQL in production.
- Legacy standalone modules and directories remain in the repository for compatibility, but Compose does not use them.
- Older architecture documents contain earlier React, frontend port, or service descriptions; use Docker Compose and the main README as runtime truth.
- GPU and NAS operations require additional host configuration and dependency availability.
- A GPU worker absence does not necessarily stop API and Redis health from appearing normal; queued AI tasks can stall until the worker starts.
- The sync worker must remain running for durable assignment preparation and annotation upload jobs.
- Large datasets require storage, database, Redis, and NAS capacity planning.
- Backups must cover both PostgreSQL and persistent data volumes.

## 13. Repository Structure

- `backend/app/main.py`: FastAPI entry point
- `backend/app/auth/`: authentication, users, devices
- `backend/app/project/`: project management and project exports
- `backend/app/curation/`: source collection and filtering
- `backend/app/annotation/`: datasets, assignments, submissions, reviews
- `backend/app/handoff/`: collection-to-annotation bridge
- `backend/app/reporting/`: reporting and downloads
- `backend/app/compat/`: desktop compatibility
- `backend/app/workers/`: Celery and durable sync worker
- `backend/alembic/`: database migrations
- `backend/tests/`: backend test suites
- `backend/sam3/`: editable SAM 3 package
- `frontend/src/`: React application
- `local-app/`: desktop annotator client
- `nginx/`: gateway configuration
- `docker-compose.yml`: service orchestration
- `scripts/`: startup, health, migration, and maintenance helpers
- `docs/`: architecture and operational guides
- `secrets/rclone.conf`: NAS transfer configuration

## 14. Executive Presentations

### One-Minute Explanation

> DataNexus is an end-to-end platform for building computer vision datasets. It collects images from public sources, AI hubs, videos, and NAS storage; removes duplicates and irrelevant content; creates AI-assisted draft labels; assigns clean batches to annotators; reviews and validates submissions; and exports versioned datasets for training. It replaces disconnected sourcing, labeling, NAS, review, and reporting tools with one project-centered workflow.

### Technical Explanation

> DataNexus combines a React/TypeScript management interface with a FastAPI backend, PostgreSQL dual-schema data model, Redis/Celery distributed processing, optional GPU SAM 3.1 workers, a durable PostgreSQL-backed sync worker, NAS/rclone storage integration, and a Tkinter desktop annotation client for X-AnyLabeling. It provides atomic image assignment, lease generations, idempotent handoffs, source lineage, dataset versions, exports, RBAC, CSRF protection, and audit records.

### Value Proposition

- Shorter data sourcing-to-training cycle
- Less duplicate and irrelevant data
- Controlled and traceable annotation work
- Zero double-assignment of images
- Central review and quality management
- Reproducible dataset versions
- Easier support for distributed annotators
- NAS-compatible enterprise storage workflows

## 15. Suggested Client Outline

1. **Introduction:** What DataNexus does
2. **Current Client Challenges:** Data discovery, storage, assignment, QA, exports
3. **Platform Overview:** Project-centered lifecycle
4. **Collection and Curation:** Sources, filtering, deduplication
5. **AI-Assisted Handoff:** SAM 3.1 drafts and existing label reuse
6. **Human Annotation:** Desktop workflow and batch control
7. **Review and Governance:** Roles, approvals, audit trail
8. **Dataset Outputs:** Versioning and exports
9. **Architecture:** Web, API, database, workers, GPU, storage
10. **Deployment:** Docker, on-premises/NAS, operational controls
11. **Security and Reliability:** RBAC, concurrency, backup, recovery
12. **Implementation Status:** Available capabilities, GPU requirements, operational caveats
13. **Next Steps:** Environment, pilot project, data sources, annotator onboarding, success metrics
