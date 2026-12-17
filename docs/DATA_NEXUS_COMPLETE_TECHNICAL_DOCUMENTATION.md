# Data Nexus complete technical documentation

## Scope and verification

This is the primary end-to-end reference, audited on 16 December 2026. Evidence comes from the repository working tree, available Git history, the running Compose services, a captured deployed OpenAPI specification and a read-only PostgreSQL catalog query. The logical architecture is described from source. Release- or deployment-sensitive behavior is called out separately.

The requested installations `/home/easemyai/local-app` and `/home/easemyai/xanylabeling-venv-new` were absent on the inspected host. The repository copy at [local-app](../local-app/) was inspected. X-AnyLabeling 4.3.4, `x-anylabeling-cvhub` and Python 3.12.3, plus standalone client Python 3.14.7, remain requester-supplied installation details. No checkpoint wrapper or successful-open hooks could be verified. An existing unfinished video decoder change in the working tree remains separate from the documentation audit and was not deployed during it.

[Documentation navigation](README.md) · [Executive overview](01_EXECUTIVE_OVERVIEW.md)

## System and technology

Data Nexus organizes vision data work around a project and its taxonomy. A React web app handles management and review, and a Tkinter workstation client handles the annotator's active batch. FastAPI implements the domain APIs. PostgreSQL persists curated assets, project links, assignments and reviews. Redis carries asynchronous work and coordination, while Celery workers and a separate database-backed sync worker manage compute, NAS and annotation preparation. X-AnyLabeling reads and writes workstation files through a local process launched by the agent.

The audited server ran Python 3.13.18 and PostgreSQL 16.16. The frontend lock contains React 19.2.8 and TypeScript 6.0.3. GPU-backed SAM evaluation is provided by a worker consuming the filtering queue when enabled. Nginx serves the frontend and forwards API and WebSocket traffic.

[System architecture](02_SYSTEM_ARCHITECTURE.md) · [Technology stack and evidence](03_TECHNOLOGY_STACK.md) · [System diagram](diagrams/system_architecture.mmd)

## Project, collection and curation

1. **Define a project.** The user enters identity, task, taxonomy and storage. A collection job snapshots relevant project configuration and gets individual source tasks.
2. **Discover and process candidates.** Connectors use configured third-party sources or a NAS tree. Image imports preserve usable labels when possible. Video imports discover ordered clip shards, then sample and generate frame drafts. Candidate windows bound acquisition while asynchronous workers write and filter assets.
3. **Prepare the annotation pool.** Handoff registers source lineage, materializes image and JSON pairs, maps source classes, and creates SAM drafts for applicable unlabeled assets. Warnings can remain attached to ambiguous or unusable input labels.
4. **Allocate and stage.** A batch request selects eligible pool images and atomically claims each file. The server prepares an assignment workspace, a manifest and a delivery cache. The project overview reports images and assignments at different levels.
5. **Review and release.** Human review and status changes drive the available pool and reports. The project can freeze a version and store an archive and manifest on local storage and, for NAS-backed projects, in a versioned NAS directory.

[Feature inventory](04_FEATURES_AND_MODULES.md) · [User workflows](05_USER_WORKFLOWS.md) · [Data flow](diagrams/data_flow.mmd)

## Annotation and video recovery

The annotator downloads an authorized batch into `ROOT/current` on the workstation's disk. The editor reads images and sidecars there and writes JSON locally. The desktop agent manages the API session, submits saved labels, keeps relevant backups and reports observable sidecar activity. Server claims and generation values protect reassigned work. A workstation or editor restart can recover from local files and the assignment manifest, subject to ownership and folder state.

For video, a clip order, frame number, source identity and timestamp metadata tie the images back to the recording. The worker can reconstruct the adaptive selector on replay, then emit candidates beyond the stored checkpoint. Frame coverage and accepted image count measure different things. The audited HEVC incident showed why declared duration and last real decoder timestamp must be checked separately from ordinal-based timestamps.

[X-AnyLabeling integration](06_XANYLABELING_INTEGRATION.md) · [Annotation sequence](diagrams/annotation_workflow.mmd) · [Video sequence](diagrams/video_workflow.mmd)

## Storage and fault tolerance

NAS holds source and published files where selected. Server volumes hold staged candidates, locally materialized datasets, controller caches and local archive copies. The workstation holds the current batch and local state. PostgreSQL persists metadata and ownership, while Redis coordinates execution and health. Archive manifests record original size and SHA-256. Recovery should verify the stored copy against that manifest before replacing missing NAS content.

The system uses queue routing, active claims, candidate windows, retries, checkpoints and writer locks. Beat monitors windows, schedules runs and regularly refreshes NAS reachability. Reconnect recovery can reconcile pending transfers. Sync-worker jobs are durable database rows and must be inspected independently of Celery activity.

[NAS and storage](07_NAS_AND_STORAGE_ARCHITECTURE.md) · [Background processing](08_BACKGROUND_PROCESSING_AND_RECOVERY.md) · [Storage diagram](diagrams/storage_architecture.mmd)

## Interfaces, deployment and operations

The detailed data model includes live columns, types, primary and foreign keys, constraints, and indexes. The API reference inventories deployed HTTP operations, request and response schemas, and route-level authentication evidence. API clients should treat assignment ownership, leases and per-route permissions as runtime validation. Their behavior may be stricter than the OpenAPI shape alone.

Deploy the server using the repository's Compose definition and start script. Publish a built frontend through Nginx. Provision NAS access, secrets and persistent volumes, and use the GPU profile where inference is required. Install the workstation app and the editor in separate environments. Monitor API liveness, Redis readiness, database and NAS reachability, source heartbeats, transfer state and workstation sync. For security, protect deployed ports and secrets, verify NAS authentication and apply workstation disk and token controls.

[Database](09_DATABASE_AND_DATA_MODEL.md) · [API](10_API_REFERENCE.md) · [Deployment](11_DEPLOYMENT_AND_CONFIGURATION.md) · [Troubleshooting](12_MONITORING_AND_TROUBLESHOOTING.md) · [Security](13_SECURITY_AND_ACCESS_CONTROL.md)

## Evolution and remaining gaps

The development record includes unified project management, separate media intake, recursive label matching and reuse, lower model workload, ordered video frames, shared NAS monitoring, portable desktop setup, responsive UI, annotation activity and safer version consolidation. Successful image-open tracking and editor hooks are unverified. A deployed TCP health probe is distinct from an authenticated access test. Recovery scheduling, release integrity, proven clip coverage and environment parity remain useful areas for engineering follow-up.

[Improvements and source evidence](14_DEVELOPMENT_IMPROVEMENTS.md) · [Limitations and roadmap](15_KNOWN_LIMITATIONS_AND_ROADMAP.md)
