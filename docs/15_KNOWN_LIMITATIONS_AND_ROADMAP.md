# Known limitations and roadmap

## Implemented and verified in source

- Project-centered collection, NAS image and video intake, catalog eligibility, atomic assignment and a separate desktop annotation workflow.
- Recursive sidecar matching, taxonomy-aware reuse, SAM drafts, review dispositions and report snapshots.
- Frame naming and ordering, checkpoint-based resumption, version archives and cached NAS reachability.
- Responsive project layouts and a project version manifest viewer. The project Export tab is removed, while the direct archive API and job asset exports remain available on their respective surfaces.

[Projects](../frontend/src/pages/projects/ProjectDetailPage.tsx) · [Curation and handoff](../backend/app/handoff/auto_annotate.py) · [Desktop client](../local-app/annotator_agent/agent.py) · [NAS health](../backend/app/core/services/nas_health_service.py)

## Partially implemented or under development

| Area | What remains |
|---|---|
| HEVC decode coverage | The deployed run showed frame losses and synthetic timestamp compression in the legacy extraction sequence. A worktree-only FFmpeg reader and duplicate-shard guard were identified. This documentation audit did not deploy or validate that work end to end |
| Coverage versus target | A curated-image target can end collection early. Adaptive selection can reject unchanged images even during a complete scan. A visible accepted count does not establish clip coverage |
| Archive portability | NAS versions hold ZIPs and manifests, but the inspected download endpoint opens the stored local path. NAS fallback and recovery behavior should be tested explicitly |
| Editor workstation integration | The installed X-AnyLabeling package, its separate Python runtime and the proposed `xany_checkpoint.py` wrapper were inaccessible. Only the repository's executable launch and local-file workflow are verified |
| Secure operation | The Compose bootstrap and published service ports require deployment review. SFTP host-key pinning and legacy API-key access are areas for improvement |
| Deployment parity | The running inventory included a legacy I/O-slow worker and did not list a separate reporting worker. Validate intended queue coverage when rebuilding the stack |

[Existing download implementation](../backend/app/project/router.py) · [Queue configuration](../backend/app/curation/tasks/celery_app.py) · [Security details](13_SECURITY_AND_ACCESS_CONTROL.md)

## Planned or recommended

1. Record and expose per-clip expected duration, decoded frames, last source timestamp and explicit early-decoder termination, independently of accepted image totals.
2. Validate a portable editor installation procedure and add tests for the launch command on both operating systems. Document checkpoint hooks once the standalone code is available.
3. Add an explicit successful-open event and independent indicator state after confirming the editor extension and local persistence model.
4. Add authenticated NAS health visibility separately from TCP reachability. Keep scheduling and UI interpretations explicit.
5. Test version restore regularly, decide whether downloads should stream a verified NAS copy when the local archive is absent, and monitor storage retention.
6. Review the state-machine boundaries and deployment process for duplicate worker dispatches, stale job ownership and deployed/source differences.
