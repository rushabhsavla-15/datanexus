# NAS and storage architecture

## Select an adapter

NAS settings persist a connection record with protocol, host, port, share, source base path, destination and the storage toggle. The configuration service decrypts saved credentials only when building connection parameters. Adapter calls use root-relative paths, path normalization and protocol-specific errors. SFTP, SMB, FTP, WebDAV, optional user-space NFS and mounted local paths share the same connector interface. Annotation staging also has a legacy rclone branch using the deployment's configured remote. The discovered source directory is distinct from the destination used to publish accepted output.

[Configuration service](../backend/app/curation/services/nas_config_service.py) · [NAS adapters](../backend/app/curation/connectors/nas/) · [Path rules](../backend/app/curation/connectors/nas/base.py) · [Workspace staging](../backend/app/workers/sync_worker/staging.py)

## Data placement

| Location | Contents | Durability and purpose |
|---|---|---|
| NAS source | Original uploaded images, videos and sidecars | External source of truth for intake. Discovery itself reads the selected tree |
| NAS destination | Project assets, run staging, canonical images and annotations, dumps, and `versions/<tag>/dataset.zip` plus manifest | Durable media storage subject to NAS retention and permissions |
| Server `/data/datasets` | Materialized annotation catalogs and local-backed workspaces | Docker data volume. A project can have NAS source or output and still prepare its annotation assignment on this local branch |
| Server `/app/staging` | Candidate windows, image and JSON drafts, and upload manifests | Short-lived disk staging until verified transfer and cleanup |
| Server `/app/work_data` | Task scratch, shared caches, controller assignment media and local export archives | Shared Docker work volume. Retention varies by directory and task |
| Workstation `ROOT/current` | Active downloaded batch and editable JSON files | Persistent local disk. The client can clear this temporary working folder |
| Workstation `ROOT/state` and `ROOT/backups` | SQLite cache/activity outbox, token state and label backups | Local persistence across restart. Protect these directories and distinguish local edits from accepted submissions |
| PostgreSQL | Catalog metadata, ownership, file paths, status, progress and archive manifests | Durable transactional records |
| Redis | Broker tasks and results, cache, pause/cancellation keys, locks and live progress | Coordination state. PostgreSQL holds the business records used for recovery |

The default controller assignment cache is `/app/work_data/controller_cache/assignment_<id>/images`. For a local-backed dataset the assignment workspace is a copy on server disk. NAS-backed staging can move files into an annotator workspace, and also keeps server-side copies for delivery. A download bundle lets one workstation request fetch multiple staged files. The workstation tracks downloaded items and supports single-file retrieval when needed.

[Storage diagram](diagrams/storage_architecture.mmd) · [Assignment cache](../backend/app/workers/sync_worker/staging.py) · [Desktop cache](../local-app/annotator_agent/local_cache.py) · [Volumes](../docker-compose.yml)

## Transfers, safety and cleanup

Downloads publish via a temporary part file. The NAS writer stages and verifies uploads, uses a Redis writer lock and updates database pointers after verified transfer. Missing or unreachable files produce errors or retryable outcomes according to the connector and phase. NAS connectivity checks and shared sessions keep UI refresh and repeated staging operations from opening a connection for each view or file.

Collection consolidation folds verified staging into the destination. In the inspected source, a recognized batch/window directory is processed selectively and removed only when empty, protecting project folders such as `versions`. NAS and local archive files are distinct. For the current project code, version download resolves the local stored archive path, while the NAS version path also lives in the manifest. Verify both locations when diagnosing a missing version.

[NAS writer](../backend/app/curation/storage/nas_writer.py) · [Consolidation](../backend/app/curation/tasks/nas_tasks.py) · [Scratch cleanup](../backend/app/curation/tasks/cleanup_tasks.py) · [Version download](../backend/app/project/router.py)
