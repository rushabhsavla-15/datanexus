# User workflows

## Launching and assigning data

1. Open **New Project**, enter a project name and target labels, choose a supported task and choose NAS or local storage.
2. Open the project's **Sources** and choose a source. For NAS, open the share, choose Images or Videos, and choose the intended folder. Recursive discovery includes eligible subfolders.
3. Launch the run. Use the run page to track discovery, candidate admission, filtering, and accepted figures. The curated image target can end acquisition when reached. Otherwise, exhaustion can produce a partial result.
4. Wait for annotation preparation. Open **Dataset Pool** to inspect ready assets and warnings.
5. Choose **Assign Batch**, select an annotator, and enter the desired batch parameters. PostgreSQL holds the claims while the sync worker prepares the manifest and files.
6. Use **Review** and the dashboard to follow assignment progress, completion requests and item review.

[Project view](../frontend/src/pages/projects/ProjectDetailPage.tsx) · [Allocation and lifecycle](../backend/app/annotation/assignment_service.py) · [Job scheduling](../backend/app/curation/services/job_service.py)

## Desktop assignment and review

1. The annotator signs in to the local app and chooses an assignment. The agent fetches a manifest scoped to that account and assignment generation.
2. The agent saves a batch under `ROOT/current`. It can download a bundle or fall back to individual files. It records file IDs and hashes in local SQLite so resumed downloads can skip locally available items.
3. X-AnyLabeling reads and writes files in that folder. Existing and generated JSON sidecars are delivered when available.
4. The annotator submits local sidecars. The server records submissions, validates expected file ownership and generations where applicable, and queues follow-up work. The workstation can preserve local backups of submitted labels.
5. A reviewer accepts, rejects or dumps an item. Rejected items can be sent back with comments and a new work generation, so an older downloaded state cannot silently supersede the current one.
6. The annotator brings the next batch into the active workspace. The client can clear the previous working files, so unsent local labels and durable server submissions have different recovery paths.

[Annotation sequence](diagrams/annotation_workflow.mmd) · [Desktop agent](../local-app/annotator_agent/agent.py) · [Download and bundles](../backend/app/annotation/routers/images.py) · [Submissions and rework](../backend/app/annotation/routers/submissions.py)

## Video collection and recovery

Each NAS clip gets a stable source identity and ordered shard. The worker retains the frame ordinal across temporary files, normalizes filenames to include job/video/frame and asset IDs, and sorts the gallery and annotation candidates by video order and frame. Checkpoints store a shard, clip index and frame index. When a candidate window fills, the next invocation replays the sequence to reconstruct selector state before producing further frames. Long runs can stop on job targets, cancellation or backpressure. The desktop consumes images in assignment order and uses normal editor navigation.

The inspected deployed run exposed a decoder discrepancy on two HEVC sources. Both clips produced accepted images, and the first OpenCV pass reported fewer frames than the source metadata. The stored timestamps were derived from the decoded ordinal, so missing frames compressed the displayed timeline. A system FFmpeg comparison reached the first clip's actual end with substantially more decoded frames. An in-progress working-tree change addresses the decoder and overlapping shard attempts. Deployment and recovery of those changes were outside this documentation audit.

[Video sequence](diagrams/video_workflow.mmd) · [NAS decoder path](../backend/app/curation/connectors/nas_share_connector.py) · [Frame model and sorting](../backend/app/curation/domain/nas_video_sequence.py)

## Freeze a dataset version

Choose **Versions → Freeze New Version**, supply a unique tag and an output format from the current UI. Keep the version manifest with the archive for validation and retrieval. The current archive engine routes project exports through unified X-AnyLabeling sidecar packaging, so verify the archive contents against downstream expectations. The API has a version download endpoint and the current project page exposes the version manifest viewer.

[Version creation and download](../backend/app/project/router.py) · [Archive packaging](../backend/app/project/export_engine.py)
