# Deployment and configuration

These are repository-backed operating procedures. Installation and start commands are provided for deployment use and were not executed for this documentation audit.

## Server prerequisites

The observed server runs Ubuntu-family Linux packages and has Docker Engine and Compose. Use Node.js compatible with the locked Vite toolchain, and Python 3.13 with uv for backend work outside containers. Enable the NVIDIA container integration for the GPU profile. Confirm access to the selected NAS protocol and provision persistent PostgreSQL, Redis, media and staging storage before launch.

## Server procedure

1. From the repository root, create `.env` from `.env.example` if it does not exist. Supply site-specific values through the deployment's secret handling.
2. Configure NAS and any required rclone remote. Use a service account with the needed access to source and destination. The API Compose definition uses a separate secrets mount for rclone.
3. Build the frontend and start the stack.

   ```sh
   (cd frontend && npm ci && npm run build)
   ./scripts/start.sh
   ```

4. On the GPU host use the configured profile.

   ```sh
   COMPOSE_PROFILES=gpu ./scripts/start.sh
   ```

5. Check container state and service health.

   ```sh
   docker compose ps
   ./scripts/health.sh
   curl -fsS http://localhost:8082/health
   ```

The API startup command runs Alembic migrations and attempts initial admin provisioning. Inspect and secure that provisioning before exposing the environment. The gateway serves the browser on port 8082 and also listens via ports 8083 and 8084. Port 8083 is the desktop client default in the workstation guide. The API container listens on 8000. Compose's development database and Redis mappings are 5436 and 6378, and Flower maps 5555. The running inventory also showed an I/O slow worker with no matching service definition in the current Compose file. Treat it as deployment drift when reproducing the environment.

[Startup script](../scripts/start.sh) · [Compose](../docker-compose.yml) · [Health script](../scripts/health.sh) · [Gateway](../nginx/nginx.conf)

## Configuration map

| Scope | Key settings |
|---|---|
| Persistence | `DATABASE_URL`, `REDIS_URL`, Celery broker and result backend URLs |
| Sessions and API | `APP_SECRET_KEY`, token lifetime, API key configuration and CORS settings |
| Storage | `DATASET_ROOT`, `LOCAL_WORK_DIR`, `CONTROLLER_CACHE_DIR`, `STAGING_DIR`, `RCLONE_CONFIG_PATH`, NAS settings and storage activation |
| Operations | NAS probe and stale intervals, task time limits, worker queues, watchdog thresholds, reporting timezone and time |
| Local App | `SERVER_URL`, `ROOT`, client launchers and editor executable selection |

Use `.env.example`, the Compose environment map and the settings definitions for accepted names and defaults. Do not reuse example values as deployment secrets. Set the browser URL and desktop server URL to addresses reachable from the relevant networks.

[Environment template](../.env.example) · [Core settings](../backend/app/core/config.py) · [Desktop environment template](../local-app/.env.example)

## Workstation procedure

Install Python 3.10+ with Tkinter as required by the packaged client. Create a separate client virtual environment, install its requirements and set `SERVER_URL` in a local `.env`. On Linux use `./run_gui.sh`, and on Windows use `run_gui.bat`. The editor installation runs under its own interpreter to isolate Qt and inference dependencies. Validate the editor executable exists on the workstation, then use the client download and editor launch flow to verify a small assignment. The exact commands to reproduce the separately installed X-AnyLabeling environment were unavailable in the repository. The supplied workstation inventory is in [X-AnyLabeling integration](06_XANYLABELING_INTEGRATION.md).

[Workstation installation](../local-app/README.md) · [Desktop launcher](../local-app/run_gui.sh)

## Development and migration

Use `uv sync --locked` in `backend/` and the repository test commands against an isolated database for backend work. Use `npm run dev` in `frontend/` for the Vite proxy and `npm run build` for the gateway bundle. Migration scripts and the legacy migration guide describe schema transitions and checks. Review migrations against a staging copy before rollout and inspect the live Alembic head with a read-only query.

[Development commands](../README.md#develop-and-test) · [Migration guide](guides/DATABASE_MIGRATION.md) · [Migrations](../backend/alembic/versions/)
