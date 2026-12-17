# System architecture

## Logical view

Administrators and reviewers use the React web app. Annotators use the Tkinter desktop app and X-AnyLabeling. Both clients call FastAPI. The editor opens files on the workstation, while the desktop agent manages the server session, downloads, sidecar submission, and activity reporting.

[System diagram](diagrams/system_architecture.mmd) · [Frontend router](../frontend/src/router.tsx) · [Desktop agent](../local-app/annotator_agent/agent.py)

## Application layers

| Layer | Source entry points | Responsibility |
|---|---|---|
| Web UI | [main.tsx](../frontend/src/main.tsx), [router.tsx](../frontend/src/router.tsx), [API client](../frontend/src/api/client.ts) | React Router layouts, feature pages, TanStack Query hooks, typed HTTP calls and job progress subscriptions |
| HTTP boundary | [FastAPI entry point](../backend/app/main.py), [permissions](../backend/app/core/permissions.py), [compatibility router](../backend/app/compat/router.py) | Request validation, auth, project and curation APIs, desktop aliases, reporting, and WebSocket registration |
| Business logic | [Projects](../backend/app/project/service.py), [curation](../backend/app/curation/services/), [handoff](../backend/app/handoff/service.py), [assignments](../backend/app/annotation/assignment_service.py) | State transitions, source planning, asset and dataset lineage, eligibility, exclusive allocation |
| Persistence | [Database session](../backend/app/db/session.py), [migrations](../backend/alembic/versions/) | SQLAlchemy models and PostgreSQL transactions across curation and annotation schemas |
| Asynchronous processing | [Celery configuration](../backend/app/curation/tasks/celery_app.py), [sync worker](../backend/app/workers/sync_worker/worker.py) | Celery processes CPU, GPU, storage, and reporting tasks. The sync worker polls database jobs for catalog and assignment workflows |
| Media and inference | [NAS adapters](../backend/app/curation/connectors/nas/), [SAM filter](../backend/app/curation/filtering/sam3_filter.py), [handoff inference](../backend/app/handoff/auto_annotate.py) | Remote access, media normalization, inference, draft sidecars, and materialization |
| Workstation | [Desktop UI](../local-app/desktop_app.py), [agent](../local-app/annotator_agent/agent.py), [API client](../local-app/annotator_agent/api_client.py) | Login, download and resume, file-based editor launch, uploads, local SQLite and filesystem state |

## Deployment and network

The gateway serves the built frontend and proxies API and WebSocket paths. The API, database, broker, Beat scheduler, queue workers, sync worker and Flower run in containers in the supplied deployment. Worker and API containers share selected Docker volumes. The GPU worker requires its Compose profile and NVIDIA device access. The desktop and editor run as separate local processes, with independent configuration and interpreter selection.

[Deployment diagram](diagrams/deployment_architecture.mmd) · [Compose](../docker-compose.yml) · [Gateway configuration](../nginx/nginx.conf)

## Flow and boundaries

1. The web app creates the project and run through FastAPI, which writes job and source metadata and dispatches work through Celery.
2. Source and curation workers read third-party sources or NAS, stage candidates and sidecars, and update asset state and paths. Accepted assets are delivered to configured storage.
3. Handoff prepares a project pool. The assignment API writes claims and queues a sync job. The sync worker materializes the exact files selected for the assignment.
4. The annotator downloads selected files through the API, launches the editor against the local folder and uploads sidecars back through the agent. Review and reports consume PostgreSQL records. X-AnyLabeling depends on those local files and has no verified direct connection to the database, NAS, or server.

[Data-flow diagram](diagrams/data_flow.mmd) · [Handoff service](../backend/app/handoff/service.py) · [Image delivery](../backend/app/annotation/routers/images.py) · [Submissions](../backend/app/annotation/routers/submissions.py)
