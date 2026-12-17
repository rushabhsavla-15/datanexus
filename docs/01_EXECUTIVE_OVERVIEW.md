# Executive overview

Data Nexus is a vision AI data operations platform. It brings source discovery, image curation, annotation preparation, assignment, human review, dataset versioning, and reporting into a project workspace. An administrator can see where a run or assignment stands, and an annotator can work in X-AnyLabeling with a locally downloaded batch.

## Why the system exists

Collection data arrives with inconsistent file formats, source layouts, labels, and permissions. The platform registers collection lineage, normalizes image and label data, manages ownership at the individual image level, and tracks review outcomes. It preserves dataset releases as versioned archives and separates day-to-day work from the release record.

## Operating model

| Stage | Main responsibility | Evidence available |
|---|---|---|
| Define | Administrator or data engineer sets project taxonomy, task, source, target, and storage | Project settings and collection-run history |
| Collect and prepare | Source connectors discover assets. Workers filter, stage, and prepare annotation-ready pairs | Source counts, job state, pool eligibility and preparation state |
| Assign and annotate | The server claims images. The desktop client downloads a batch and opens the local editor | Assignment manifest, ownership generation, workstation activity, submitted sidecars |
| Review | Reviewers accept, return, or dump individual items and review completion | Item state and audit records |
| Release and report | Administrators can freeze a dataset version and inspect operational reports | Version manifest and archive hash, daily summaries and exports |

## Architecture and trade-offs

A React site and a Python desktop client share the FastAPI backend. PostgreSQL keeps the project, asset, and assignment records. Redis coordinates Celery workers and caches operational state. NAS and server disk hold media, workspaces, and archives, while the editor works on the annotator's disk. This allows collection and annotation to run independently, but makes worker availability, NAS access, and consistency between catalog rows and physical files operational concerns.

The design is a modular application with multiple worker processes and one principal database. It supports a local storage path as well as NAS-backed paths. An observed deployment has a GPU filtering worker, while Compose makes that worker an explicit profile. The exact editor installation on the named workstation was inaccessible during this audit.

[Architecture](02_SYSTEM_ARCHITECTURE.md) · [Source entry point](../backend/app/main.py) · [Project workflow](../frontend/src/pages/projects/ProjectDetailPage.tsx) · [Desktop client](../local-app/README.md)
