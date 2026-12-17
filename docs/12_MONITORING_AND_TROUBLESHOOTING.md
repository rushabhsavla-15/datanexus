# Monitoring and troubleshooting

## Monitoring matrix

| Component | Indicator | Mechanism and frequency | Failure behavior and recovery |
|---|---|---|---|
| API | Liveness and Redis readiness | `/health` and `/ready`. Compose issues its configured health checks | Liveness is a process signal. Readiness reports Redis state. Inspect database separately |
| PostgreSQL | Connection, migrations, persistent workflow state | Compose health and API startup connection test. Query via SQL when investigating | Compare DB-backed state with logs and storage. Verify Alembic revision |
| Redis | Connectivity and task coordination | Compose health, API readiness, broker monitoring | Loss affects task delivery, locks and cached status. Restore service and reconcile persistent jobs |
| NAS reachability | Connected, disconnected, unknown or stale | Celery Beat nominally every 15 seconds, Redis snapshot, browser polling when active | Reconnect can queue reconciliation. Run an authenticated access test for permissions |
| Celery workers | Active tasks, configured queues and heartbeats | Flower where reachable, Compose logs and Celery inspect | Verify queue consumers, task failures and lock conflicts. Use targeted recovery |
| Source progress | Discover, download and accepted counts, source status | Job detail, WebSocket and the database. Watchdog scan every 60 seconds by default | Check heartbeat, stage, last item and tasks before pause/resume or retry |
| Annotation | Workspace ready, item states and audit history | Project Review, assignments endpoints, workstation logs and reporting | A ready workspace and submitted sidecar are separate milestones |
| Sync | Sync job state, attempt and error details | Operations/sync endpoints, sync-worker logs and database rows | Confirm staging path and connectivity, then retry the failed unit through the supported workflow |
| Reports | Daily snapshots and downloadable summaries | Beat dispatch every 300 seconds, due-time evaluation in configured reporting timezone | Confirm reporting worker consumes its queue and inspect the snapshot date |

[API checks](../backend/app/main.py) · [Beat schedule](../backend/app/curation/tasks/celery_app.py) · [NAS status service](../backend/app/core/services/nas_health_service.py) · [Reporting](../backend/app/reporting/)

## NAS monitoring implementation

`run_health_probe()` writes a JSON snapshot to `nas:health:current` under the distributed `nas:health:lock`. Config revision and staleness are checked on reads. The configured staleness default is 60 seconds and the Redis storage TTL is at least 120 seconds. A connection transition can clear the offload cooldown and request reconciliation under `nas:health:recovery_lock`, a bounded single-dispatch guard. `/api/v1/nas/status` and `/api/v1/curation/nas/status` expose cached state through different routers. The frontend NAS pill polls through `useNasStatus` at 15 seconds while active. The main service is a module of functions with dictionary snapshots. A `CentralNasStatusService` class, a `NasStatusSnapshot` class and a scheduled authenticated probe at 180 seconds were not verified in this source. An explicit test route and the older annotation connection service are distinct from the periodic TCP sample.

[NAS monitor](diagrams/nas_health_monitoring.mmd) · [Annotation status endpoint](../backend/app/annotation/routers/nas.py) · [Curation status endpoint](../backend/app/curation/api/v1/nas.py) · [Frontend polling](../frontend/src/hooks/useNasStatus.ts)

## Diagnostic procedures

1. **Source appears stuck.** Compare accepted counts and timestamps across several reads. Check source heartbeat, current candidate window and active worker tasks. A static clip can advance through decoded frames without increasing accepted counts. If clip coverage appears short, compare source duration and decoder timestamps before retrying.
2. **NAS shows reachable but assignments fail.** Use the explicit connection and access tests, confirm source and destination paths, then read sync-worker logs. TCP health alone cannot verify credentials, write access or sidecars.
3. **Assignment shows ready but the desktop cannot download.** Check the manifest and controller cache readiness and verify the current owner and lease generation. If the local batch was cleared, request a fresh download. Preserve unsent local sidecars before a workstation reset.
4. **Frozen version appears missing.** Check the version row and manifest, local `storage_path` and NAS manifest path separately. Confirm the archive SHA-256 before restoring a copy.
5. **Reports are stale.** Check the actual reporting queue consumer, Beat scheduling, reporting timezone and latest snapshot date.

```sh
docker compose logs -f api worker-io worker-batch sync-worker
docker compose --profile gpu logs -f worker-gpu
docker compose logs -f worker-reporting
```

The API and workers use structured logging helpers with job/task context. PostgreSQL audit records cover application events such as login, assignment creation and review. The verified workstation activity service records observed local sidecar changes. An editor-level image-open dashboard and end-to-end trace correlation across every service were not established in this audit.

[Logging](../backend/app/core/logging.py) · [Source and job detail](../frontend/src/pages/curation/JobDetailPage.tsx) · [Workstation activity](../local-app/annotator_agent/activity.py)
