# Background processing and recovery

## Execution and coordination

| Processor | Queues or input | Work |
|---|---|---|
| I/O worker | discovery, download, standardize, cleanup, orchestration, export | Source work, staging and job fan-in, storage tasks and cleanup |
| Batch worker | batch_processing | Candidate-window and image-batch processing |
| GPU worker | filtering | Relevance, automatic annotation and configured downstream filtering/dedup work |
| Reporting worker | reporting | Scheduled annotation snapshots and related reporting work |
| Sync worker | PostgreSQL `annotation.sync_jobs` | Claim and process catalog, workspace and submission sync jobs |
| Celery Beat | Periodic schedule | Job watchdog and schedule scan, staging and transfer lifecycle reconciliation, NAS probes and reporting dispatch |
| Redis | Broker, worker result backend and coordination keys | Chords, progress, cancellation flags, dispatch fences, locks and health snapshots |

Celery delegates per-source download groups and uses completion callbacks to advance the source and job. Task admission, candidate reservations and windows prevent unbounded staging. Late acknowledgement and worker-loss rejection are configured on Celery. On pause or temporary capacity pressure, checkpointed work can be dispatched again. The sync worker has its own claiming, retry and terminal states, which should be inspected independently of the Celery queue.

[Processing diagram](diagrams/background_processing.mmd) · [Celery configuration](../backend/app/curation/tasks/celery_app.py) · [Orchestration](../backend/app/curation/tasks/orchestration_tasks.py) · [Candidate reservations](../backend/app/curation/services/candidate_reservation_service.py) · [Sync worker](../backend/app/workers/sync_worker/worker.py)

## Failure and recovery

| Failure | What persists | Recovery path |
|---|---|---|
| NAS disconnects | Job, asset and transfer rows, verified earlier files and any retained local staging | Restore connectivity. The monitor detects reconnect and schedules transfer reconciliation. Failed credentials and access need explicit checks |
| Worker exits while collecting | Database source checkpoint, prior accepted assets and unacknowledged task information where broker state survives | Celery redelivery and watchdog reconciliation may resume the work. Check queue ownership and heartbeat before redispatch |
| Worker exits during NAS upload | Transfer state and staged media until cleanup | Writer verifies and commits remote paths before cleanup. Reconciliation can re-drive incomplete transfers |
| API restarts | Database, shared volumes and external NAS data | Clients reconnect. Sessions are still usable when signing and auth configuration persist |
| Desktop app closes | On-disk images, local SQLite and any local sidecars | Reopen the assignment, fetch its manifest and resume with existing files or a fresh download if local contents were cleared |
| Editor image fails to load | Local copy and assignment identity where available | Inspect file existence and format and download it again if needed. The repository has no verified per-image successful-open hook |
| Label upload fails | Local sidecar and local backup where generated; durable server record only after acceptance | Retry from the client and inspect sync jobs. Returned work or changed ownership may require a fresh manifest |
| Video frame processing is interrupted | Per-shard clip and frame index, candidate reserve state and accepted asset IDs | Reacquire the active window and replay prior visual selection from the checkpoint. Check workdir and decoder logs for repeat failures |
| Archive appears missing | Version row, size and SHA-256 plus any copies that remain | Compare local archive with recorded NAS manifest path and validate the original hash before restoring |

Healthy TCP reachability can exist alongside missing permissions, failed credentials or missing files. Use the documented connection and path access checks when that distinction matters. Source exhaustion can legitimately stop a run below target. A decode failure and a fully scanned source are separate outcomes, and historical behavior has sometimes conflated them.

[Watchdog and source completion](../backend/app/curation/tasks/orchestration_tasks.py) · [NAS recovery](../backend/app/core/services/nas_health_service.py) · [Upload queue](../backend/app/curation/tasks/nas_tasks.py) · [Client recovery](../local-app/annotator_agent/agent.py)
