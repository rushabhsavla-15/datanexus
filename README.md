# DataNexus

DataNexus collects and filters images, assigns them to annotators, and tracks review and completion. Admins work in the web app. Annotators use the desktop client and X-AnyLabeling.

## Follow the workflow

1. **Collect images.** Start from [Projects](frontend/src/pages/projects) or open a [collection job](frontend/src/pages/curation). The [curation backend](backend/app/curation) discovers, downloads, and filters images through [Celery workers](backend/app/workers/celery_app.py).
2. **Prepare a dataset.** Use **Send to Annotation** on a completed collection job to [register its output](backend/app/handoff/service.py), or create an annotation project from an existing NAS folder in [Manual Assignment](frontend/src/pages/annotation/ManualAssignmentsPage.tsx). Both paths use the [sync worker](backend/app/workers/sync_worker/worker.py) to catalog files.
3. **Assign, annotate, and review.** Admins assign cataloged images through the [annotation API](backend/app/annotation/api.py). The [desktop client](local-app/desktop_app.py) downloads its assignments, opens X-AnyLabeling, and submits results. Admins can inspect assignments from the [dashboard](frontend/src/pages/DashboardPage.tsx) or Manual Assignment. The [reporting API](backend/app/reporting/router.py) drives Reports & Analytics.

## Where to make changes

| Area | Start here |
| --- | --- |
| Admin web UI | [React routes](frontend/src/router.tsx), [screens](frontend/src/pages), [API clients](frontend/src/api) |
| API and database | [FastAPI entry point](backend/app/main.py), [domain modules](backend/app), [database migrations](backend/alembic) |
| Desktop annotator | [Workstation setup](local-app/README.md), [client entry point](local-app/desktop_app.py), [annotation agent](local-app/annotator_agent), [desktop API routes](backend/app/compat/router.py) |
| Deployment and operations | [Compose services](docker-compose.yml), [gateway configuration](nginx/nginx.conf), [operations scripts](scripts) |
| Documentation | [Deployment](docs/guides/DEPLOYMENT.md), [user guide](docs/guides/USER_GUIDE.md), [database migration](docs/guides/DATABASE_MIGRATION.md), [architecture reference](docs/architecture/platform/reference), [historical reports and plans](docs/archive) |

## Run locally

Install Docker with Compose v2 and Node.js 22.12 or later. For host-side backend development, use Python 3.13 and uv.

From the repository root, configure `.env` using [.env.example](.env.example), then run:

```bash
(cd frontend && npm ci && npm run build)
./scripts/start.sh
```

With the default Compose configuration:

| Service | URL |
| --- | --- |
| Admin web UI | http://localhost:8082 |
| FastAPI documentation | http://localhost:8082/api/docs |
| Desktop client gateway | http://localhost:8083 |
| Celery Flower | http://localhost:5555/flower/ |

Run `./scripts/health.sh` to check the running stack.

For host-side backend development, run `uv sync --locked` inside `backend/` to create its local `.venv`. Run `uv run pytest` from the same directory for backend tests. The desktop client uses its own Python environment on each workstation.
