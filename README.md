# DataNexus

DataNexus collects images, prepares annotation datasets, assigns work, and records reviews and reports. The admin interface is a React application served by Nginx. FastAPI handles requests, PostgreSQL stores job and annotation records, Redis brokers Celery tasks, and workers handle downloads, filtering, cataloging, and other background work.

## End-to-end workflow

1. **Create a project and start collection.** An admin creates a project, configures a collection job, selects sources, and sets a target or deadline. The [project API](backend/app/project/router.py) links jobs to the project. [Curation connectors](backend/app/curation/connectors/) discover candidates, and [Celery tasks](backend/app/curation/tasks/) download, standardize, filter, and export assets. The job detail screen shows status and counters. Source tasks track individual source progress.
2. **Prepare an annotation dataset.** From a collected job, **Send to Annotation** creates the dataset and its lineage link to the job. The [handoff service](backend/app/handoff/service.py) queues [auto-annotation](backend/app/handoff/auto_annotate.py) on the filtering worker to prepare assets and populate the catalog. For images already on NAS, **Manual Assignment** creates an annotation project from an existing folder and queues a catalog scan through the [dataset API](backend/app/annotation/routers/datasets.py) and [sync worker](backend/app/workers/sync_worker/worker.py).
3. **Assign images.** An admin opens the project or the [Manual Assignment screen](frontend/src/pages/annotation/ManualAssignmentsPage.tsx), selects an annotator, and sets the image allocation. Manual NAS assignments can target a folder directly or include its descendants. The [assignment API](backend/app/annotation/routers/assignments.py) manages allocation, manifests, pause, resume, and cancellation.
4. **Annotate and submit.** The workstation client fetches its assignment manifest, downloads images, and launches X-AnyLabeling. The [desktop agent](local-app/annotator_agent/) manages local files and submits the annotation results through the [desktop API routes](backend/app/compat/router.py).
5. **Review and report.** Admins can inspect assignments and approve completion or return work for rework. The [dashboard](frontend/src/pages/DashboardPage.tsx) shows assignment and review activity. [Reports & Analytics](frontend/src/pages/ReportsPage.tsx) uses the [reporting API](backend/app/reporting/router.py) for summaries, historical reports, and downloads.

## Repository layout

| Path | Responsibility |
| --- | --- |
| [backend/app/main.py](backend/app/main.py) | FastAPI entry point. Registers project, curation, annotation, auth, reporting, desktop compatibility, and WebSocket routes. |
| [backend/app/project/](backend/app/project/) and [backend/app/curation/](backend/app/curation/) | Project management, collection jobs, source connectors, assets, filtering, and exports. |
| [backend/app/annotation/](backend/app/annotation/) and [backend/app/handoff/](backend/app/handoff/) | NAS-backed datasets, assignments, review, and collection-to-annotation lineage. |
| [backend/app/workers/](backend/app/workers/) | Celery configuration and the standalone sync worker. |
| [backend/alembic/](backend/alembic/) and [backend/tests/](backend/tests/) | Database migrations and backend tests. |
| [frontend/src/](frontend/src/) | React admin UI. Start with [router.tsx](frontend/src/router.tsx), then follow the page and its [API client](frontend/src/api/). |
| [local-app/](local-app/README.md) | Annotator workstation client, launchers, and dependencies. |
| [docker-compose.yml](docker-compose.yml), [nginx/](nginx/), and [scripts/](scripts/) | Service definitions, gateway routing, and operational commands. |
| [docs/](docs/) | Deployment, user and migration guides, architecture reference, and archived project notes. |

PostgreSQL keeps sourcing records in the `curation` schema and annotation records in the `annotation` schema. The `annotation.dataset_sources` table links a dataset to its collection job. Image and annotation files live in NAS or configured platform storage. Database rows track their paths, catalog entries, assignments, and review state.

## Is `local-app/` required?

Keep it if the deployment offers **Team → Desktop App → Download** or if you maintain the annotator client in this repository. The API mounts `./local-app` at `/app/local-app` and packages that directory on demand for `GET /api/v1/users/desktop-client/download`. The handler needs the client files in that mount to produce a usable ZIP. See the [download handler](backend/app/auth/users_router.py#L396) and the [Team screen](frontend/src/pages/TeamPage.tsx).

The desktop GUI and X-AnyLabeling run on annotator workstations. The web app, curation workers, and annotation API run on the server. A server-only deployment can omit the desktop package after removing its download option and Compose mount. Workstations that already have the client installed communicate through the API.

## Run the stack

### Prerequisites

- Docker Engine with Compose v2 and Node.js 22.12 or later with npm.
- Python 3.13 and uv for backend development outside Docker.
- NAS access and the configured rclone remote for NAS-backed workflows. In the supplied Compose setup, the container reads `/app/secrets/rclone.conf` from the local `secrets/` mount.
- NVIDIA GPU and NVIDIA Container Toolkit when enabling the `gpu` profile. That profile starts the worker for the `filtering` queue, including candidate evaluation and automatic annotation.

### Configure and start

From the repository root, create `.env` from [.env.example](.env.example) if it does not exist:

```bash
test -f .env || cp .env.example .env
```

Set the application secret, storage configuration, and credentials for the collection sources you use. Review the Compose API startup command before exposing the service. It applies Alembic migrations, attempts to provision an admin account, and starts Uvicorn.

```bash
(cd frontend && npm ci && npm run build)
./scripts/start.sh
```

On a configured GPU host, start with `COMPOSE_PROFILES=gpu ./scripts/start.sh` to process filtering and automatic annotation. Install the desktop client separately on each annotator workstation using the [client setup guide](local-app/README.md).

| Service | Default address |
| --- | --- |
| Admin web app | `http://localhost:8082/` |
| OpenAPI documentation | `http://localhost:8082/api/docs` |
| Gateway health | `http://localhost:8082/health` |
| Desktop client server URL | `http://localhost:8083` |
| Additional gateway listener | `http://localhost:8084/` |
| Celery Flower | `http://localhost:5555/flower/` |

### Operations

```bash
./scripts/health.sh
docker compose ps
docker compose logs -f api worker-io sync-worker
docker compose --profile gpu logs -f worker-gpu
docker compose logs -f worker-reporting
```

For a collection job, compare its download and accepted counters over time and check its source-task activity. For an NAS project in **Scanning**, follow `sync-worker`. For a collected job handed off to annotation, follow `worker-gpu`. Celery Beat schedules recurring work, and the reporting worker handles jobs on the `reporting` queue.

## Develop and test

- **Backend.** Run `uv sync --locked` inside `backend/` to install the locked dependencies into its local `.venv`. Use `uv run pytest tests/test_workstation_activity.py` for a local desktop activity smoke test. Run database-backed integration tests against an isolated test database.
- **Frontend.** Run `npm ci`, `npx vitest run`, and `npm run build` from `frontend/`. For live development, `npm run dev` proxies `/api` and `/ws` to a backend listening on host port `8000` according to [vite.config.ts](frontend/vite.config.ts). The default Compose API listens on port `8000` inside the container and is accessed from the host through Nginx.
- **Desktop client.** Use the [workstation setup guide](local-app/README.md). The client has its own lightweight dependency file and virtual environment.

For operational details, see the [deployment runbook](docs/guides/DEPLOYMENT.md), [user guide](docs/guides/USER_GUIDE.md), and [database migration guide](docs/guides/DATABASE_MIGRATION.md).
