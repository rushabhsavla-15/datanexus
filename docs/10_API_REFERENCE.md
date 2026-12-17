# API reference

This inventory was generated from the deployed FastAPI OpenAPI document on 16 December 2026 and matched against the working router dependency graph. The deployed and inspected application each exposed the same 181 documented HTTP operations across 159 paths. The local gateway serves the machine-readable specification at `/api/openapi.json` and interactive documentation at `/api/docs`.

[FastAPI entry point](../backend/app/main.py) · [Core authentication and CSRF](../backend/app/core/permissions.py) · [Compatibility API](../backend/app/compat/router.py)

## Authentication and error behavior

User-session entries accept the route's configured bearer or cookie flow. Role columns show direct declared dependencies and normalized role names. Some API-key guards are conditional on configured keys. A blank dedicated auth dependency means the matching handler and its middleware must be inspected for inline policy. Ownership, assignment generation, NAS access and file checks can add restrictions beyond the graph. These rows are not a substitute for server-side authorization checks.

OpenAPI commonly lists 200, 201, 204 or 422. Handlers can also return 400 for invalid domain decisions, 401 for authentication, 403 for permissions or CSRF, 404 for an unknown resource, 409 for conflict and 503 when a workspace or storage dependency is unavailable. Exact codes vary by route.

## Common calls

The login body requires a username and password. Use placeholders in examples and never put an actual password in a command history. A project collection POST accepts a `ProjectJobCreateRequest`, and assignment manifests are returned through `GET /api/v1/assignments/{assignment_id}/manifest` for the authorized caller. See the corresponding schemas below for required fields.

```json
{"username":"<user>","password":"<password>"}
```

A video collection request to `POST /api/v1/projects/{project_id}/jobs` can supply a run target, an explicit NAS connector, and extraction configuration. The project service inherits the taxonomy query if the request omits it.

```json
{
  "target_count": 500,
  "sources": ["nas_share"],
  "config": {
    "nas_share": {
      "source_folder": "incoming/videos",
      "media_type": "videos",
      "video_fps": 5,
      "adaptive_selection": true,
      "max_frames_per_video": null
    }
  }
}
```

To allocate up to 100 eligible images in batches of 50, submit to `POST /api/v1/projects/{project_id}/batches`. The annotator ID below is illustrative. Use the account ID authorized for the actual assignment. The response includes the number of batches and the individual assignment IDs.

```json
{
  "annotator_user_id": 42,
  "images_per_batch": 50,
  "max_images": 100,
  "select_all_matching": true
}
```

[Project request models](../backend/app/project/schemas.py) · [Project routes](../backend/app/project/router.py) · [NAS worker configuration](../backend/app/curation/tasks/ingest_tasks.py)

Job progress also uses WebSocket endpoints `/ws/v1/jobs/{job_id}` and `/ws/jobs/{job_id}/progress`. WebSocket routes fall outside HTTP OpenAPI. The gateway proxies the `/ws/` prefix. See the [WebSocket handler](../backend/app/curation/api/ws/job_progress_ws.py).

## HTTP operations

Content types, documented status codes and structural schema references are shown below. The handler links identify implementation ownership when the path is also imported through the desktop compatibility router.


### Authentication

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| POST | `/api/v1/auth/login` | Login [login](../backend/app/auth/router.py) | No dedicated auth dependency declared | application/json LoginRequest | 200 application/json TokenResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/auth/logout` | Logout [logout](../backend/app/auth/router.py) | User session | — | 200 application/json unspecified |
| GET | `/api/v1/auth/me` | Get Me [get_me](../backend/app/auth/router.py) | User session | — | 200 application/json UserOut |
| POST | `/api/v1/auth/change-password` | Change Password [change_password](../backend/app/auth/router.py) | User session | application/json ChangePasswordRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |

### User Administration & Devices

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/users` | List Users [list_users](../backend/app/auth/users_router.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query role (string / null) | 200 application/json array of UserOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/users` | Create User [create_user](../backend/app/auth/users_router.py) | User roles SUPER_ADMIN | application/json UserCreate | 201 application/json UserOut; 422 application/json HTTPValidationError |
| PATCH | `/api/v1/users/{user_id}` | Update User [update_user](../backend/app/auth/users_router.py) | User roles SUPER_ADMIN | path user_id (integer, required); application/json UserUpdate | 200 application/json UserOut; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/users/{user_id}` | Delete User [delete_user](../backend/app/auth/users_router.py) | User roles SUPER_ADMIN | path user_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/users/devices/list` | List Devices [list_devices](../backend/app/auth/users_router.py) | User roles ANNOTATION_MANAGER, DATA_ENGINEER, SUPER_ADMIN | — | 200 application/json unspecified |
| POST | `/api/v1/users/devices/enroll` | Enroll Device [enroll_device](../backend/app/auth/users_router.py) | User session | application/json DeviceEnrollRequest | 200 application/json DeviceEnrollResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/users/heartbeat` | Heartbeat [heartbeat](../backend/app/auth/users_router.py) | User session | application/json HeartbeatRequest | 200 application/json HeartbeatResponse; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/users/devices/{device_id}` | Delete Device [delete_device](../backend/app/auth/users_router.py) | User session | path device_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/users/desktop-client/download` | Download Desktop Client [download_desktop_client](../backend/app/auth/users_router.py) | User session | — | 200 application/json unspecified |

### Project Management

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/projects/dashboard/metrics` | Get Dashboard Metrics [get_dashboard_metrics](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | — | 200 application/json DashboardGlobalMetricsResponse |
| GET | `/api/v1/projects/dashboard/assignment-overview` | Get Global Assignment Overview [get_global_assignment_overview](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | — | 200 application/json unspecified |
| GET | `/api/v1/projects/{project_id}/assignment-overview` | Get Project Assignment Overview [get_project_assignment_overview](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects` | Create Project [create_project](../backend/app/project/router.py) | User roles DATA_ENGINEER, SUPER_ADMIN | application/json ProjectCreateRequest | 201 application/json ProjectResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects` | List Projects [list_projects](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | query skip (integer); query limit (integer) | 200 application/json array of ProjectResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}` | Get Project [get_project](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required) | 200 application/json ProjectResponse; 422 application/json HTTPValidationError |
| PATCH | `/api/v1/projects/{project_id}` | Update Project [update_project](../backend/app/project/router.py) | User roles DATA_ENGINEER, SUPER_ADMIN | path project_id (string, required); application/json ProjectUpdateRequest | 200 application/json ProjectResponse; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/projects/{project_id}` | Delete Project [delete_project](../backend/app/project/router.py) | User roles SUPER_ADMIN | path project_id (string, required) | 204 Successful Response; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/statistics` | Get Project Statistics [get_project_statistics](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required) | 200 application/json ProjectStatisticsResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/assets/eligibility` | Get Project Asset Eligibility [get_project_asset_eligibility](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); query status (string / null); query source_type (string / null); query search (string / null) | 200 application/json ProjectAssetEligibilitySummary; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/batches` | Create Dynamic Project Batches [create_dynamic_project_batches](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); application/json ProjectBatchCreateRequest | 200 application/json ProjectBatchCreateResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/images` | Get Project Images [get_project_images](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); query page (integer); query page_size (integer); query status (string / null); query source_type (string / null); query search (string / null); query pool_only (boolean) | 200 application/json ProjectImagesResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/assignments` | Create Project Assignment [create_project_assignment](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); application/json ProjectAssignmentCreateRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/assignments` | List Project Assignments [list_project_assignments](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required) | 200 application/json array of ProjectAssignmentSummary; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/jobs` | Create Project Job [create_project_job](../backend/app/project/router.py) | User roles DATA_ENGINEER, SUPER_ADMIN | path project_id (string, required); application/json ProjectJobCreateRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/jobs` | List Project Jobs [list_project_jobs](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required) | 200 application/json array of ProjectJobSummary; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/jobs/{job_id}/start` | Start Project Job [start_project_job](../backend/app/project/router.py) | User roles DATA_ENGINEER, SUPER_ADMIN | path project_id (string, required); path job_id (string, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/jobs/{job_id}/pause` | Pause Project Job [pause_project_job](../backend/app/project/router.py) | User roles DATA_ENGINEER, SUPER_ADMIN | path project_id (string, required); path job_id (string, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/jobs/{job_id}/resume` | Resume Project Job [resume_project_job](../backend/app/project/router.py) | User roles DATA_ENGINEER, SUPER_ADMIN | path project_id (string, required); path job_id (string, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/jobs/{job_id}/cancel` | Cancel Project Job [cancel_project_job](../backend/app/project/router.py) | User roles DATA_ENGINEER, SUPER_ADMIN | path project_id (string, required); path job_id (string, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/datasets` | List Project Datasets [list_project_datasets](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required) | 200 application/json array of ProjectDatasetSummary; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/reviews` | List Project Reviews [list_project_reviews](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); query status (string / null) | 200 application/json array of ProjectReviewItemSummary; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/reviews/{item_id}` | Review Project Item [review_project_item](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); path item_id (integer, required); application/json ProjectReviewActionRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/predictions` | List Project Predictions [list_project_predictions](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); query limit (integer); query offset (integer) | 200 application/json array of AiPredictionResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/annotation-reviews` | List Annotation Reviews [list_annotation_reviews](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); query status (string / null); query limit (integer); query offset (integer) | 200 application/json array of AnnotationReviewResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/annotation-reviews/{review_id}/action` | Review Action [review_action](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); path review_id (string, required); application/json AnnotationReviewActionRequest | 200 application/json AnnotationReviewResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/versions` | List Project Versions [list_project_versions](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required) | 200 application/json array of DatasetVersionResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/versions` | Create Project Version [create_project_version](../backend/app/project/router.py) | User roles DATA_ENGINEER, SUPER_ADMIN | path project_id (string, required); application/json DatasetVersionCreateRequest | 201 application/json DatasetVersionResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/export` | Export Project [export_project](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); query export_format (string) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/xanylabeling-export` | Download Xanylabeling Verification Export [download_xanylabeling_verification_export](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); query strict (boolean) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/projects/{project_id}/xanylabeling/repair` | Repair Project Xanylabeling Annotations [repair_project_xanylabeling_annotations](../backend/app/project/router.py) | User roles DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); query source_dir (string / null); query update_remote_annotations (boolean) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/projects/{project_id}/versions/{version_id}/download` | Download Project Version [download_project_version](../backend/app/project/router.py) | User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path project_id (string, required); path version_id (string, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### jobs

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| POST | `/api/v1/curation/jobs` | Create Job [create_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null); application/json JobCreateRequest | 201 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/jobs` | List Jobs [list_jobs](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | query status (JobStatus / null); query source (string / null); query search (string / null); query limit (integer); query offset (integer); header x-api-key (string / null) | 200 application/json PageResponse_JobResponse_; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/jobs/{job_id}` | Get Job [get_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null) | 200 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| PATCH | `/api/v1/curation/jobs/{job_id}` | Update Job [update_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null); application/json JobUpdateRequest | 200 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/curation/jobs/{job_id}` | Delete Job [delete_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null) | 204 Successful Response; 422 application/json HTTPValidationError |
| PATCH | `/api/v1/curation/jobs/{job_id}/storage` | Update Job Storage [update_job_storage](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null); application/json JobStorageUpdateRequest | 200 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/jobs/{job_id}/start` | Start Job [start_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null) | 200 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/jobs/{job_id}/pause` | Pause Job [pause_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null) | 200 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/jobs/{job_id}/resume` | Resume Job [resume_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null) | 200 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/jobs/{job_id}/cancel` | Cancel Job [cancel_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null) | 200 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/jobs/{job_id}/reopen` | Reopen Job [reopen_job](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null) | 200 application/json JobDetailResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/jobs/{job_id}/progress` | Get Job Progress [get_job_progress](../backend/app/curation/api/v1/jobs.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null) | 200 application/json JobProgressResponse; 422 application/json HTTPValidationError |

### assets

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/curation/jobs/{job_id}/assets` | List Assets [list_assets](../backend/app/curation/api/v1/assets.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); query status (AssetStatus / null); query source_type (SourceType / null); query search (string / null); query limit (integer); query offset (integer); header x-api-key (string / null) | 200 application/json PageResponse_AssetResponse_; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/assets/{asset_id}` | Get Asset [get_asset](../backend/app/curation/api/v1/assets.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path asset_id (string, required); header x-api-key (string / null) | 200 application/json AssetResponse; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/curation/assets/{asset_id}` | Delete Asset [delete_asset](../backend/app/curation/api/v1/assets.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path asset_id (string, required); header x-api-key (string / null) | 204 Successful Response; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/assets/{asset_id}/file` | Get Asset File [get_asset_file](../backend/app/curation/api/v1/assets.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path asset_id (string, required); header x-api-key (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/assets/{asset_id}/thumbnail` | Get Asset Thumbnail [get_asset_thumbnail](../backend/app/curation/api/v1/assets.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path asset_id (string, required); header x-api-key (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### credentials

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/curation/credentials` | List Credentials [list_credentials](../backend/app/curation/api/v1/credentials.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | query source_type (SourceType / null); header x-api-key (string / null) | 200 application/json array of CredentialResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/credentials` | Create Credential [create_credential](../backend/app/curation/api/v1/credentials.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null); application/json CredentialCreateRequest | 201 application/json CredentialResponse; 422 application/json HTTPValidationError |
| PATCH | `/api/v1/curation/credentials/{credential_id}` | Update Credential [update_credential](../backend/app/curation/api/v1/credentials.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path credential_id (string, required); header x-api-key (string / null); application/json CredentialUpdateRequest | 200 application/json CredentialResponse; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/curation/credentials/{credential_id}` | Delete Credential [delete_credential](../backend/app/curation/api/v1/credentials.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path credential_id (string, required); header x-api-key (string / null) | 204 Successful Response; 422 application/json HTTPValidationError |

### sources

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/curation/sources` | List Sources [list_sources](../backend/app/curation/api/v1/sources.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### stats

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/curation/stats/overview` | Overview [overview](../backend/app/curation/api/v1/stats.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### exports

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| POST | `/api/v1/curation/jobs/{job_id}/export` | Create Export [create_export](../backend/app/curation/api/v1/exports.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path job_id (string, required); header x-api-key (string / null); application/json ExportCreateRequest | 202 application/json ExportResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/exports/{export_id}` | Get Export [get_export](../backend/app/curation/api/v1/exports.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path export_id (string, required); header x-api-key (string / null) | 200 application/json ExportResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/exports/{export_id}/download` | Download Export [download_export](../backend/app/curation/api/v1/exports.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | path export_id (string, required); header x-api-key (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### nas

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/curation/nas/status` | Get Nas Status [get_nas_status](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null) | 200 application/json NasStatusResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/nas/config` | Get Nas Config [get_nas_config](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null) | 200 application/json NasConfigResponse; 422 application/json HTTPValidationError |
| PUT | `/api/v1/curation/nas/config` | Save Nas Config [save_nas_config](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null); application/json NasConfigInput | 200 application/json NasConfigResponse; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/curation/nas/config` | Delete Nas Config [delete_nas_config](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null) | 204 Successful Response; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/nas/test` | Test Nas Connection [test_nas_connection](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null); application/json NasConfigInput / null | 200 application/json NasTestResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/nas/transfer` | Transfer Nas Images [transfer_nas_images](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null); application/json NasTransferInput | 200 application/json NasTransferResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/curation/nas/folders` | List Nas Folders [list_nas_folders](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | query path (string); query max_depth (integer); header x-api-key (string / null) | 200 application/json NasFoldersResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/nas/verify-folder` | Verify Nas Folder [verify_nas_folder](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null); application/json NasVerifyFolderRequest | 200 application/json NasVerifyFolderResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/nas/create-folder` | Create Nas Folder [create_nas_folder](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null); application/json NasCreateFolderRequest | 200 application/json NasCreateFolderResponse; 422 application/json HTTPValidationError |
| POST | `/api/v1/curation/nas/test-access` | Test Nas Access [test_nas_access](../backend/app/curation/api/v1/nas.py) | API-key guard; User roles ANNOTATOR, DATA_ENGINEER, REVIEWER, SUPER_ADMIN | header x-api-key (string / null); application/json NasTestAccessRequest | 200 application/json NasTestAccessResponse; 422 application/json HTTPValidationError |

### Assignments

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/annotation/assignments` | List Assignments [list_assignments](../backend/app/annotation/routers/assignments.py) | User session | query annotator_id (integer / null); query status_filter (string / null) | 200 application/json array of AssignmentOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/assignments` | Create Assignment [create_assignment](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | application/json AssignmentCreate | 201 application/json AssignmentOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/assignments/{assignment_id}` | Get Assignment [get_assignment](../backend/app/annotation/routers/assignments.py) | User session | path assignment_id (integer, required) | 200 application/json AssignmentOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/assignments/{assignment_id}/items` | Get Assignment Items [get_assignment_items](../backend/app/annotation/routers/assignments.py) | User session | path assignment_id (integer, required) | 200 application/json array of AssignmentItemOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/assignments/{assignment_id}/manifest` | Get Assignment Manifest [get_assignment_manifest](../backend/app/annotation/routers/assignments.py) | User session | path assignment_id (integer, required) | 200 application/json AssignmentManifest; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/assignments/{assignment_id}/pause` | Pause [pause](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json AssignmentOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/assignments/{assignment_id}/resume` | Resume [resume](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json AssignmentOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/assignments/{assignment_id}/cancel` | Cancel [cancel](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json AssignmentOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/assignments/{assignment_id}/submit-completion` | Submit Completion [submit_completion](../backend/app/annotation/routers/assignments.py) | User session | path assignment_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/assignments/{assignment_id}/approve-completion` | Approve Completion [approve_completion](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/assignments/{assignment_id}/deny-completion` | Deny Completion [deny_completion](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required); query reason (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/assignments` | List Assignments [list_assignments](../backend/app/annotation/routers/assignments.py) | User session | query annotator_id (integer / null); query status_filter (string / null) | 200 application/json array of AssignmentOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/assignments` | Create Assignment [create_assignment](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | application/json AssignmentCreate | 201 application/json AssignmentOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/assignments/{assignment_id}` | Get Assignment [get_assignment](../backend/app/annotation/routers/assignments.py) | User session | path assignment_id (integer, required) | 200 application/json AssignmentOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/assignments/{assignment_id}/items` | Get Assignment Items [get_assignment_items](../backend/app/annotation/routers/assignments.py) | User session | path assignment_id (integer, required) | 200 application/json array of AssignmentItemOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/assignments/{assignment_id}/manifest` | Get Assignment Manifest [get_assignment_manifest](../backend/app/annotation/routers/assignments.py) | User session | path assignment_id (integer, required) | 200 application/json AssignmentManifest; 422 application/json HTTPValidationError |
| POST | `/api/v1/assignments/{assignment_id}/pause` | Pause [pause](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json AssignmentOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/assignments/{assignment_id}/resume` | Resume [resume](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json AssignmentOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/assignments/{assignment_id}/cancel` | Cancel [cancel](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json AssignmentOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/assignments/{assignment_id}/submit-completion` | Submit Completion [submit_completion](../backend/app/annotation/routers/assignments.py) | User session | path assignment_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/assignments/{assignment_id}/approve-completion` | Approve Completion [approve_completion](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/assignments/{assignment_id}/deny-completion` | Deny Completion [deny_completion](../backend/app/annotation/routers/assignments.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required); query reason (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### Image Delivery

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/annotation/assignments/{assignment_id}/images/{file_id}` | Download Assigned Image [download_assigned_image](../backend/app/annotation/routers/images.py) | User session | path assignment_id (integer, required); path file_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/assignments/{assignment_id}/items/{item_id}/annotation` | Get Assigned Item Annotation [get_assigned_item_annotation](../backend/app/annotation/routers/images.py) | User session | path assignment_id (integer, required); path item_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/assignments/{assignment_id}/bundle` | Download Assignment Bundle [download_assignment_bundle](../backend/app/annotation/routers/images.py) | User session | path assignment_id (integer, required); query limit (integer / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/assignments/{assignment_id}/images/{file_id}` | Download Assigned Image [download_assigned_image](../backend/app/annotation/routers/images.py) | User session | path assignment_id (integer, required); path file_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/assignments/{assignment_id}/items/{item_id}/annotation` | Get Assigned Item Annotation [get_assigned_item_annotation](../backend/app/annotation/routers/images.py) | User session | path assignment_id (integer, required); path item_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/assignments/{assignment_id}/bundle` | Download Assignment Bundle [download_assignment_bundle](../backend/app/annotation/routers/images.py) | User session | path assignment_id (integer, required); query limit (integer / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### Datasets & Catalog

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/annotation/datasets/overview` | Get Datasets Overview [get_datasets_overview](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query project_id (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/datasets` | List Datasets [list_datasets](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | — | 200 application/json array of DatasetOut |
| POST | `/api/v1/annotation/datasets` | Register Dataset [register_dataset](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | application/json DatasetCreate | 201 application/json DatasetOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/datasets/{dataset_id}` | Get Dataset [get_dataset](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | path dataset_id (integer, required) | 200 application/json DatasetOut; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/annotation/datasets/{dataset_id}` | Delete Dataset [delete_dataset](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path dataset_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/datasets/{dataset_id}/scan` | Trigger Catalog Scan [trigger_catalog_scan](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path dataset_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/datasets/{dataset_id}/directories` | List Dataset Directories [list_dataset_directories](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | path dataset_id (integer, required); query parent_path (string / null) | 200 application/json array of DatasetDirectoryOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/datasets/{dataset_id}/files` | List Dataset Files [list_dataset_files](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | path dataset_id (integer, required); query category (string / null); query state (string / null); query limit (integer); query offset (integer) | 200 application/json array of DatasetFileOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/datasets/{dataset_id}/files/{file_id}/file` | Get Dataset File Content [get_dataset_file_content](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | path dataset_id (integer, required); path file_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/datasets/{dataset_id}/eligible-count` | Get Eligible Count [get_eligible_count](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path dataset_id (integer, required); query scope (string); query scope_type (string) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/datasets/{dataset_id}/consolidate` | Consolidate Dataset Workspaces [consolidate_dataset_workspaces](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path dataset_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/datasets/overview` | Get Datasets Overview [get_datasets_overview](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query project_id (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/datasets` | List Datasets [list_datasets](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | — | 200 application/json array of DatasetOut |
| POST | `/api/v1/datasets` | Register Dataset [register_dataset](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | application/json DatasetCreate | 201 application/json DatasetOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/datasets/{dataset_id}` | Get Dataset [get_dataset](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | path dataset_id (integer, required) | 200 application/json DatasetOut; 422 application/json HTTPValidationError |
| DELETE | `/api/v1/datasets/{dataset_id}` | Delete Dataset [delete_dataset](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path dataset_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/datasets/{dataset_id}/scan` | Trigger Catalog Scan [trigger_catalog_scan](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path dataset_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/datasets/{dataset_id}/directories` | List Dataset Directories [list_dataset_directories](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | path dataset_id (integer, required); query parent_path (string / null) | 200 application/json array of DatasetDirectoryOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/datasets/{dataset_id}/files` | List Dataset Files [list_dataset_files](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | path dataset_id (integer, required); query category (string / null); query state (string / null); query limit (integer); query offset (integer) | 200 application/json array of DatasetFileOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/datasets/{dataset_id}/files/{file_id}/file` | Get Dataset File Content [get_dataset_file_content](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, SUPER_ADMIN | path dataset_id (integer, required); path file_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/datasets/{dataset_id}/eligible-count` | Get Eligible Count [get_eligible_count](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path dataset_id (integer, required); query scope (string); query scope_type (string) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/datasets/{dataset_id}/consolidate` | Consolidate Dataset Workspaces [consolidate_dataset_workspaces](../backend/app/annotation/routers/datasets.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path dataset_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### Submissions & Validation

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| POST | `/api/v1/annotation/submissions` | Submit Annotation [submit_annotation](../backend/app/annotation/routers/submissions.py) | User session | application/json AnnotationSubmissionRequest | 200 application/json AnnotationSubmissionOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/submissions/bulk` | Submit Annotations Bulk [submit_annotations_bulk](../backend/app/annotation/routers/submissions.py) | User session | application/json BulkAnnotationSubmissionRequest | 200 application/json BulkAnnotationSubmissionOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/submissions/background` | Declare Background Image [declare_background_image](../backend/app/annotation/routers/submissions.py) | User session | application/json BackgroundDeclarationRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/submissions/background/bulk` | Declare Bulk Background [declare_bulk_background](../backend/app/annotation/routers/submissions.py) | User session | application/json BulkBackgroundDeclarationRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/submissions/reviews` | List Review Queue [list_review_queue](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | — | 200 application/json unspecified |
| POST | `/api/v1/annotation/submissions/reviews/{item_id}/approve-background` | Approve Background [approve_background](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path item_id (integer, required); application/json BackgroundApprovalRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/submissions/review-summary` | Get Review Summary [get_review_summary](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query assignment_id (integer / null); query state_filter (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/submissions/reviews/{item_id}/decide` | Decide Item Review [decide_item_review](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path item_id (integer, required); application/json ItemReviewDecisionRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/submissions/assignments/{assignment_id}/dispatch-rejected` | Dispatch Rejected To Annotator [dispatch_rejected_to_annotator](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/submissions` | Submit Annotation [submit_annotation](../backend/app/annotation/routers/submissions.py) | User session | application/json AnnotationSubmissionRequest | 200 application/json AnnotationSubmissionOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/submissions/bulk` | Submit Annotations Bulk [submit_annotations_bulk](../backend/app/annotation/routers/submissions.py) | User session | application/json BulkAnnotationSubmissionRequest | 200 application/json BulkAnnotationSubmissionOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/submissions/background` | Declare Background Image [declare_background_image](../backend/app/annotation/routers/submissions.py) | User session | application/json BackgroundDeclarationRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/submissions/background/bulk` | Declare Bulk Background [declare_bulk_background](../backend/app/annotation/routers/submissions.py) | User session | application/json BulkBackgroundDeclarationRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/submissions/reviews` | List Review Queue [list_review_queue](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | — | 200 application/json unspecified |
| POST | `/api/v1/submissions/reviews/{item_id}/approve-background` | Approve Background [approve_background](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path item_id (integer, required); application/json BackgroundApprovalRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/submissions/review-summary` | Get Review Summary [get_review_summary](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query assignment_id (integer / null); query state_filter (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/submissions/reviews/{item_id}/decide` | Decide Item Review [decide_item_review](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path item_id (integer, required); application/json ItemReviewDecisionRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/submissions/assignments/{assignment_id}/dispatch-rejected` | Dispatch Rejected To Annotator [dispatch_rejected_to_annotator](../backend/app/annotation/routers/submissions.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path assignment_id (integer, required) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### NAS Explorer & Storage

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/annotation/nas/browse` | Browse Nas [browse_nas](../backend/app/annotation/routers/nas.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query path (string); query remote (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/nas/directory-summary` | Directory Summary [directory_summary](../backend/app/annotation/routers/nas.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query path (string); query remote (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/nas/test` | Test Connection [test_connection](../backend/app/annotation/routers/nas.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query remote (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation/nas/status` | Get Nas Status [get_nas_status](../backend/app/annotation/routers/nas.py) | No dedicated auth dependency declared | — | 200 application/json unspecified |
| GET | `/api/v1/nas/browse` | Browse Nas [browse_nas](../backend/app/annotation/routers/nas.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query path (string); query remote (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/nas/directory-summary` | Directory Summary [directory_summary](../backend/app/annotation/routers/nas.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query path (string); query remote (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/nas/test` | Test Connection [test_connection](../backend/app/annotation/routers/nas.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query remote (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/nas/status` | Get Nas Status [get_nas_status](../backend/app/annotation/routers/nas.py) | No dedicated auth dependency declared | — | 200 application/json unspecified |

### Sync Jobs

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/annotation/jobs` | List Jobs [list_jobs](../backend/app/annotation/routers/sync_jobs.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query status_filter (string / null); query job_type (string / null) | 200 application/json array of SyncJobOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/annotation/jobs/{job_id}/retry` | Retry Job [retry_job](../backend/app/annotation/routers/sync_jobs.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path job_id (integer, required) | 200 application/json SyncJobOut; 422 application/json HTTPValidationError |
| GET | `/api/v1/jobs` | List Jobs [list_jobs](../backend/app/annotation/routers/sync_jobs.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | query status_filter (string / null); query job_type (string / null) | 200 application/json array of SyncJobOut; 422 application/json HTTPValidationError |
| POST | `/api/v1/jobs/{job_id}/retry` | Retry Job [retry_job](../backend/app/annotation/routers/sync_jobs.py) | User roles ANNOTATION_MANAGER, SUPER_ADMIN | path job_id (integer, required) | 200 application/json SyncJobOut; 422 application/json HTTPValidationError |

### Health & Readiness

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/annotation/health/liveness` | Liveness [liveness](../backend/app/annotation/routers/health.py) | No dedicated auth dependency declared | — | 200 application/json HealthStatus |
| GET | `/api/v1/annotation/health/readiness` | Readiness [readiness](../backend/app/annotation/routers/health.py) | No dedicated auth dependency declared | — | 200 application/json ReadinessStatus |

### Curation-to-Annotation Hand-off

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| POST | `/api/v1/handoff/jobs/{job_id}/send-to-annotation` | Trigger Send To Annotation [trigger_send_to_annotation](../backend/app/handoff/api.py) | User roles DATA_ENGINEER, SUPER_ADMIN | path job_id (string, required) | 200 application/json HandoffResponse; 422 application/json HTTPValidationError |
| GET | `/api/v1/handoff/jobs/{job_id}/status` | Check Job Handoff Status [check_job_handoff_status](../backend/app/handoff/api.py) | User roles ANNOTATION_MANAGER, ANNOTATOR, DATA_ENGINEER, SUPER_ADMIN | path job_id (string, required) | 200 application/json HandoffStatusOut; 422 application/json HTTPValidationError |

### Desktop Compatibility Layer

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| POST | `/api/v1/heartbeat` | Heartbeat [heartbeat](../backend/app/auth/users_router.py) | User session | application/json HeartbeatRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/devices/enroll` | Enroll Device [enroll_device](../backend/app/auth/users_router.py) | User session | application/json DeviceEnrollRequest | 200 application/json unspecified; 422 application/json HTTPValidationError |

### Reports & Analytics

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/v1/reports/overview` | Overview [overview](../backend/app/reporting/router.py) | User session | query first (string / null); query last (string / null); query project_id (string / null); query annotator_id (integer / null); query comparison (previous_period / week / month) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/reports/download` | Download Live [download_live](../backend/app/reporting/router.py) | User session | query format (pdf / xlsx / csv, required); query report_type (management / annotators / projects / summary); query first (string / null); query last (string / null); query project_id (string / null); query annotator_id (integer / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/reports/history` | History [history](../backend/app/reporting/router.py) | User session | query before (string / null); query limit (integer) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| POST | `/api/v1/reports/generate` | Generate Report [generate_report](../backend/app/reporting/router.py) | User session | application/json GenerateRequest | 202 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/reports/history/{day}` | Get History [get_history](../backend/app/reporting/router.py) | User session | path day (string, required); query project_id (string / null); query annotator_id (integer / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/reports/history/{day}/download` | Download History [download_history](../backend/app/reporting/router.py) | User session | path day (string, required); query format (pdf / xlsx / csv, required); query report_type (management / annotators / projects / summary); query project_id (string / null); query annotator_id (integer / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/reports/filters` | Filter Choices [filter_choices](../backend/app/reporting/router.py) | User session | — | 200 application/json unspecified |

### Annotation activity

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| POST | `/api/v1/annotation-activity/sync` | Sync [sync](../backend/app/annotation_activity/router.py) | User session | header X-Device-Token (string, required); application/json object | 200 application/json ActivityReceipt; 403 Unverified device or another annotator; 409 Concurrent conflict. Retry the batch; 413 Request exceeds 512 KiB; 422 Invalid event schema |
| GET | `/api/v1/annotation-activity` | Activity Feed [activity_feed](../backend/app/annotation_activity/router.py) | User session | query project_id (string / null); query annotator_id (integer / null); query assignment_id (integer / null); query first (string / null); query last (string / null); query current_status (string / null); query before (string / null); query before_id (string / null); query limit (integer) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation-activity/images/{image_id}` | Timeline [timeline](../backend/app/annotation_activity/router.py) | User session | path image_id (integer, required); query limit (integer); query offset (integer) | 200 application/json unspecified; 422 application/json HTTPValidationError |
| GET | `/api/v1/annotation-activity/summary` | Summary [summary](../backend/app/annotation_activity/router.py) | User session | query project_id (string / null); query annotator_id (integer / null); query assignment_id (integer / null); query first (string / null); query last (string / null); query current_status (string / null) | 200 application/json unspecified; 422 application/json HTTPValidationError |

### Health

| Method | Endpoint | Purpose | Authentication | Request | Response |
|---|---|---|---|---|---|
| GET | `/healthz` | Health Check [health_check](../backend/app/main.py) | No dedicated auth dependency declared | — | 200 application/json unspecified |
| GET | `/health` | Health Check [health_check](../backend/app/main.py) | No dedicated auth dependency declared | — | 200 application/json unspecified |
| GET | `/ready` | Readiness Check [readiness_check](../backend/app/main.py) | No dedicated auth dependency declared | — | 200 application/json unspecified |

## Schema keys

Object fields and required markers below are from deployed OpenAPI. Some untyped JSON endpoints have detailed payloads only in the handler.

### ActivityReceipt

| Field | Type or referenced schema | Required |
|---|---|---|
| `results` | array of EventReceipt | Yes |

### AiPredictionResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `project_id` | string / null | No |
| `job_id` | string / null | No |
| `asset_id` | string | Yes |
| `model_name` | string | Yes |
| `model_version` | string / null | No |
| `class_id` | integer / null | No |
| `class_name` | string | Yes |
| `confidence` | number | Yes |
| `image_width` | integer / null | No |
| `image_height` | integer / null | No |
| `bbox_xyxy` | array of number / null | No |
| `mask_polygon` | array of unspecified / null | No |
| `segmentation_format` | string | No |
| `status` | string | No |
| `prediction_metadata` | object | No |
| `created_at` | string | Yes |

### AnnotationFormat

none / yolo_txt / voc_xml / coco_json.

### AnnotationReviewActionRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `action` | string | Yes |
| `comments` | string / null | No |
| `annotation_data` | object / null | No |

### AnnotationReviewResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `project_id` | string | Yes |
| `asset_id` | string | Yes |
| `prediction_id` | string / null | No |
| `task_type` | string | Yes |
| `annotation_data` | object | Yes |
| `review_status` | string | Yes |
| `reviewed_by` | integer / null | No |
| `revision_number` | integer | No |
| `comments` | string / null | No |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### AnnotationSubmissionOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `assignment_id` | integer | Yes |
| `file_id` | integer | Yes |
| `validation_state` | string | Yes |
| `error` | string / null | Yes |
| `created_at` | string | Yes |

### AnnotationSubmissionRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `assignment_id` | integer | Yes |
| `file_id` | integer | Yes |
| `ownership_generation` | integer | Yes |
| `idempotency_key` | string | Yes |
| `content_hash` | string | Yes |
| `annotation_json` | object | Yes |

### AssetResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `job_id` | string | Yes |
| `source_type` | SourceType | Yes |
| `source_item_id` | string | Yes |
| `source_url` | string / null | Yes |
| `dataset_identifier` | string / null | Yes |
| `license` | string / null | Yes |
| `original_name` | string / null | Yes |
| `width` | integer / null | Yes |
| `height` | integer / null | Yes |
| `file_format` | string / null | Yes |
| `nas_path` | string / null | Yes |
| `annotation_format` | AnnotationFormat | Yes |
| `classes` | array of unspecified | Yes |
| `status` | AssetStatus | Yes |
| `relevance_score` | number / null | Yes |
| `discovered_at` | string | Yes |
| `promoted_at` | string / null | Yes |

### AssetStatus

discovered / downloading / downloaded / standardizing / standardized / promoted / relevance_pending / relevance_passed / relevance_rejected / review_pending / retry_pending / ready_for_upload / uploading / nas_verified / completed / duplicate / failed / surplus.

### AssignmentCreate

| Field | Type or referenced schema | Required |
|---|---|---|
| `dataset_id` | integer | Yes |
| `directory_scope` | string | No |
| `scope_type` | string | No |
| `annotator_id` | integer | Yes |
| `requested_count` | integer | Yes |
| `batch_size` | integer / null | No |
| `idempotency_key` | string / null | No |

### AssignmentItemOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `assignment_id` | integer | Yes |
| `file_id` | integer | Yes |
| `ordinal` | integer | Yes |
| `item_state` | string | Yes |
| `error` | string / null | Yes |
| `file_path` | string / null | No |
| `file_size` | integer / null | No |

### AssignmentManifest

| Field | Type or referenced schema | Required |
|---|---|---|
| `project_id` | string / null | No |
| `annotator_id` | integer / null | No |
| `assignment_id` | integer | Yes |
| `catalog_version` | string | Yes |
| `lease_generation` | integer | Yes |
| `total_count` | integer | Yes |
| `items` | array of AssignmentManifestItem | Yes |

### AssignmentManifestItem

| Field | Type or referenced schema | Required |
|---|---|---|
| `item_id` | integer | Yes |
| `file_id` | integer | Yes |
| `ordinal` | integer | Yes |
| `relative_path` | string | Yes |
| `size` | integer | Yes |
| `fingerprint` | string / null | No |
| `item_state` | string | No |
| `rejection_reason` | string / null | No |

### AssignmentOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `name` | string / null | No |
| `dataset_id` | integer | Yes |
| `dataset_name` | string / null | No |
| `directory_scope` | string | Yes |
| `scope_type` | string | Yes |
| `annotator_id` | integer | Yes |
| `assignee_id` | integer / null | No |
| `assignee_username` | string / null | No |
| `creator_id` | integer | Yes |
| `requested_count` | integer | Yes |
| `allocated_count` | integer | Yes |
| `target_file_count` | integer / null | No |
| `completed_count` | integer | No |
| `accepted_count` | integer | No |
| `rejected_count` | integer | No |
| `pending_review_count` | integer | No |
| `batch_size` | integer / null | No |
| `status` | string | Yes |
| `catalog_version` | string | Yes |
| `workspace_path` | string / null | Yes |
| `lease_generation` | integer | Yes |
| `ownership_generation` | integer / null | No |
| `lease_expires_at` | string / null | Yes |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### BackgroundApprovalRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `approved` | boolean | Yes |

### BackgroundDeclarationRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `assignment_id` | integer | Yes |
| `file_id` | integer | Yes |
| `reason` | string / null | No |

### BatchDistributionItem

| Field | Type or referenced schema | Required |
|---|---|---|
| `batch_index` | integer | Yes |
| `batch_title` | string | Yes |
| `assignment_id` | integer | Yes |
| `dataset_id` | integer | Yes |
| `image_count` | integer | Yes |
| `status` | string | Yes |
| `annotator_id` | integer / null | No |
| `annotator_username` | string / null | No |

### BulkAnnotationItem

| Field | Type or referenced schema | Required |
|---|---|---|
| `file_id` | integer | Yes |
| `idempotency_key` | string | Yes |
| `content_hash` | string | Yes |
| `annotation_json` | object | Yes |

### BulkAnnotationSubmissionOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `submitted_count` | integer | Yes |
| `errors_count` | integer | Yes |
| `validation_errors` | array of object | Yes |

### BulkAnnotationSubmissionRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `assignment_id` | integer | Yes |
| `ownership_generation` | integer | Yes |
| `items` | array of BulkAnnotationItem | Yes |

### BulkBackgroundDeclarationRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `assignment_id` | integer | Yes |
| `file_ids` | array of integer | Yes |
| `reason` | string / null | No |

### ChangePasswordRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `old_password` | string | Yes |
| `new_password` | string | Yes |

### CredentialCreateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `source_type` | SourceType | Yes |
| `label` | string | Yes |
| `key_name` | string | Yes |
| `value` | string | Yes |

### CredentialResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `source_type` | SourceType | Yes |
| `label` | string | Yes |
| `key_name` | string | Yes |
| `masked_value` | string | Yes |
| `is_active` | boolean | Yes |
| `created_at` | string | Yes |
| `last_used_at` | string / null | Yes |

### CredentialUpdateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `label` | string / null | No |
| `value` | string / null | No |
| `is_active` | boolean / null | No |

### DashboardGlobalMetricsResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `total_projects` | integer | No |
| `active_projects` | integer | No |
| `total_jobs` | integer | No |
| `active_jobs` | integer | No |
| `total_assets_discovered` | integer | No |
| `total_assets_curated` | integer | No |
| `total_datasets` | integer | No |
| `total_assignments` | integer | No |
| `total_annotated_items` | integer | No |
| `total_pending_review` | integer | No |
| `active_annotators_count` | integer | No |
| `nas_storage_status` | string | No |
| `recent_projects` | array of ProjectResponse | No |
| `recent_activity` | array of object | No |

### DatasetCreate

| Field | Type or referenced schema | Required |
|---|---|---|
| `project_id` | string / null | No |
| `title` | string / null | No |
| `name` | string | Yes |
| `description` | string / null | No |
| `assigned_under` | string / null | No |
| `project_status` | string | No |
| `remote_name` | string / null | No |
| `remote_path` | string | Yes |
| `auto_scan` | boolean | No |

### DatasetDirectoryOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `dataset_id` | integer | Yes |
| `normalized_path` | string | Yes |
| `parent_path` | string / null | Yes |
| `direct_image_count` | integer | Yes |
| `direct_json_count` | integer | Yes |
| `direct_txt_count` | integer | Yes |
| `direct_other_count` | integer | Yes |
| `recursive_image_count` | integer | Yes |
| `recursive_json_count` | integer | Yes |
| `recursive_txt_count` | integer | Yes |
| `recursive_other_count` | integer | Yes |

### DatasetFileOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `dataset_id` | integer | Yes |
| `normalized_path` | string | Yes |
| `basename` | string | Yes |
| `extension` | string | Yes |
| `category` | string | Yes |
| `size` | integer | Yes |
| `file_state` | string | Yes |
| `fingerprint` | string / null | No |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### DatasetOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `project_id` | string / null | No |
| `title` | string / null | No |
| `name` | string | Yes |
| `description` | string / null | No |
| `assigned_under` | string / null | No |
| `project_status` | string | No |
| `remote_name` | string | Yes |
| `remote_path` | string | Yes |
| `catalog_state` | string | Yes |
| `current_catalog_version` | string / null | Yes |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### DatasetVersionCreateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `version_tag` | string | Yes |
| `export_format` | string | No |
| `description` | string / null | No |

### DatasetVersionResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `project_id` | string | Yes |
| `version_tag` | string | Yes |
| `task_type` | string | Yes |
| `total_images` | integer | No |
| `total_annotations` | integer | No |
| `export_format` | string | Yes |
| `storage_path` | string | Yes |
| `manifest` | object | No |
| `created_at` | string | Yes |

### DeviceEnrollRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `name` | string | Yes |
| `device_identifier` | string | Yes |

### DeviceEnrollResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `device_identifier` | string | Yes |
| `name` | string | Yes |
| `token` | string | Yes |

### EventReceipt

| Field | Type or referenced schema | Required |
|---|---|---|
| `event_id` | string | Yes |
| `status` | accepted / duplicate / rejected | Yes |
| `reason` | string / null | Yes |
| `expected_version` | integer / null | Yes |

### ExportCreateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `format` | ExportFormat | No |
| `filter` | object | No |

### ExportFormat

raw / yolo / coco / voc / coco_seg / yolo_seg / semantic_mask / classification / ocr / keypoint / labelme.

### ExportJobStatus

pending / running / completed / failed.

### ExportResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `job_id` | string | Yes |
| `status` | ExportJobStatus | Yes |
| `format` | ExportFormat | Yes |
| `file_size_bytes` | integer / null | Yes |
| `asset_count` | integer / null | Yes |
| `processed_count` | integer | Yes |
| `requested_at` | string | Yes |
| `completed_at` | string / null | Yes |
| `error_message` | string / null | Yes |

### GenerateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `report_date` | string | Yes |
| `regenerate` | boolean | No |

### HTTPValidationError

| Field | Type or referenced schema | Required |
|---|---|---|
| `detail` | array of ValidationError | No |

### HandoffResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `status` | string | Yes |
| `is_new` | boolean | Yes |
| `dataset_id` | integer | Yes |
| `dataset_name` | string | Yes |
| `job_id` | string | Yes |
| `catalog_scan_job_id` | integer / null | No |
| `message` | string | Yes |

### HandoffStatusOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `job_id` | string | Yes |
| `dataset_id` | integer / null | No |
| `dataset_name` | string / null | No |
| `created_at` | string / null | No |
| `preparation_status` | string / null | No |

### HealthStatus

| Field | Type or referenced schema | Required |
|---|---|---|
| `status` | string | No |
| `version` | string | No |

### HeartbeatRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `device_identifier` | string | Yes |
| `active_assignment_id` | integer / null | No |
| `active_batch_progress` | object / null | No |

### HeartbeatResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `status` | string | No |
| `lease_renewed` | boolean | No |
| `lease_expires_at` | string / null | No |

### ItemReviewDecisionRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `decision` | string | Yes |
| `comment` | string / null | No |

### JobCompletionReason

target_count_reached / deadline_reached / sources_exhausted / cancelled / failed.

### JobCreateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `query` | string | Yes |
| `sources` | array of SourceType / null | No |
| `source_selection_mode` | SourceSelectionMode / null | No |
| `name` | string / null | No |
| `target_count` | integer / null | No |
| `deadline_at` | string / null | No |
| `scheduled_start_at` | string / null | No |
| `schedule_cron` | string / null | No |
| `schedule_timezone` | string | No |
| `nas_storage_path` | string / null | No |
| `project_id` | string / null | No |
| `config` | object | No |

### JobDetailResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `project_id` | string / null | No |
| `name` | string / null | Yes |
| `query` | string | Yes |
| `sources` | array of string | Yes |
| `source_selection_mode` | SourceSelectionMode | No |
| `target_count` | integer / null | Yes |
| `deadline_at` | string / null | Yes |
| `scheduled_start_at` | string / null | Yes |
| `status` | JobStatus | Yes |
| `completion_reason` | JobCompletionReason / null | Yes |
| `discovered_count` | integer | Yes |
| `downloaded_count` | integer | Yes |
| `accepted_count` | integer | Yes |
| `relevance_accepted_count` | integer | No |
| `rejected_count` | integer | Yes |
| `duplicate_count` | integer | Yes |
| `review_pending_count` | integer | No |
| `retry_pending_count` | integer | No |
| `upload_pending_count` | integer | No |
| `uploading_count` | integer | No |
| `nas_verified_count` | integer | No |
| `completed_count` | integer | No |
| `error_message` | string / null | Yes |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |
| `started_at` | string / null | Yes |
| `completed_at` | string / null | Yes |
| `filtering_in_progress` | boolean | No |
| `topup_round` | integer / null | No |
| `schedule_cron` | string / null | No |
| `schedule_timezone` | string | No |
| `next_run_at` | string / null | No |
| `last_run_at` | string / null | No |
| `parent_job_id` | string / null | No |
| `config` | object / null | No |
| `nas_destination` | string / null | No |
| `current_round` | integer | No |
| `active_source` | string / null | No |
| `active_source_position` | string / null | No |
| `completed_sources` | array of string | No |
| `next_source_in_queue` | string / null | No |
| `sequential_waiting_reason` | string / null | No |
| `source_tasks` | array of JobSourceTaskResponse | No |

### JobProgressResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `job_id` | string | Yes |
| `status` | JobStatus | Yes |
| `source_selection_mode` | SourceSelectionMode | No |
| `target_count` | integer / null | Yes |
| `accepted_count` | integer | Yes |
| `relevance_accepted_count` | integer | No |
| `rejected_count` | integer | Yes |
| `duplicate_count` | integer | Yes |
| `discovered_count` | integer | Yes |
| `downloaded_count` | integer | Yes |
| `review_pending_count` | integer | No |
| `retry_pending_count` | integer | No |
| `upload_pending_count` | integer | No |
| `uploading_count` | integer | No |
| `nas_verified_count` | integer | No |
| `completed_count` | integer | No |
| `filtering_in_progress` | boolean | No |
| `current_round` | integer | No |
| `active_source` | string / null | No |
| `active_source_position` | string / null | No |
| `completed_sources` | array of string | No |
| `next_source_in_queue` | string / null | No |
| `sequential_waiting_reason` | string / null | No |
| `source_tasks` | array of JobSourceTaskResponse | No |

### JobResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `project_id` | string / null | No |
| `name` | string / null | Yes |
| `query` | string | Yes |
| `sources` | array of string | Yes |
| `source_selection_mode` | SourceSelectionMode | No |
| `target_count` | integer / null | Yes |
| `deadline_at` | string / null | Yes |
| `scheduled_start_at` | string / null | Yes |
| `status` | JobStatus | Yes |
| `completion_reason` | JobCompletionReason / null | Yes |
| `discovered_count` | integer | Yes |
| `downloaded_count` | integer | Yes |
| `accepted_count` | integer | Yes |
| `relevance_accepted_count` | integer | No |
| `rejected_count` | integer | Yes |
| `duplicate_count` | integer | Yes |
| `review_pending_count` | integer | No |
| `retry_pending_count` | integer | No |
| `upload_pending_count` | integer | No |
| `uploading_count` | integer | No |
| `nas_verified_count` | integer | No |
| `completed_count` | integer | No |
| `error_message` | string / null | Yes |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |
| `started_at` | string / null | Yes |
| `completed_at` | string / null | Yes |
| `filtering_in_progress` | boolean | No |
| `topup_round` | integer / null | No |
| `schedule_cron` | string / null | No |
| `schedule_timezone` | string | No |
| `next_run_at` | string / null | No |
| `last_run_at` | string / null | No |
| `parent_job_id` | string / null | No |
| `config` | object / null | No |
| `nas_destination` | string / null | No |
| `current_round` | integer | No |
| `active_source` | string / null | No |
| `active_source_position` | string / null | No |
| `completed_sources` | array of string | No |
| `next_source_in_queue` | string / null | No |
| `sequential_waiting_reason` | string / null | No |

### JobSourceTaskResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `source_type` | SourceType | Yes |
| `status` | JobSourceTaskStatus | Yes |
| `discovered_count` | integer | No |
| `downloaded_count` | integer | No |
| `accepted_count` | integer | No |
| `relevance_accepted_count` | integer | No |
| `rejected_count` | integer | No |
| `error_count` | integer | No |
| `error_message` | string / null | Yes |
| `last_heartbeat_at` | string / null | Yes |
| `discovered_unit` | string | No |
| `pending_count` | integer | No |
| `total_inventoried` | integer | No |
| `processed_count` | integer | No |
| `completion_percentage` | number | No |
| `waiting_reason` | string | No |
| `is_active` | boolean | No |
| `is_complete` | boolean | No |
| `unit_label` | string | No |
| `is_reschedulable` | boolean | No |
| `status_label` | string | No |
| `status_explanation` | string | No |

### JobSourceTaskStatus

pending / discovering / downloading / window_waiting / standardizing / discovery_completed / partially_processed / waiting_for_download / source_exhausted / completed / completed_partial / failed / cancelled / stalled.

### JobStatus

draft / scheduled / discovering / running / paused / cancelling / cancelled / completed / completed_partial / failed.

### JobStorageUpdateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `nas_storage_path` | string | Yes |
| `sync_now` | boolean | No |

### JobUpdateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `name` | string / null | No |
| `target_count` | integer / null | No |
| `deadline_at` | string / null | No |
| `scheduled_start_at` | string / null | No |
| `schedule_cron` | string / null | No |
| `schedule_timezone` | string / null | No |
| `config` | object / null | No |

### LoginRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `username` | string | Yes |
| `password` | string | Yes |

### NasConfigInput

| Field | Type or referenced schema | Required |
|---|---|---|
| `protocol` | smb / sftp / ftp / webdav / nfs / local | Yes |
| `host` | string | No |
| `port` | integer / null | No |
| `share` | string | No |
| `base_path` | string | No |
| `storage_path` | string | No |
| `use_as_storage` | boolean | No |
| `auth_mode` | anonymous / password | No |
| `username` | string | No |
| `domain` | string | No |
| `password` | string / null | No |
| `use_tls` | boolean | No |
| `verify_tls` | boolean | No |

### NasConfigResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `configured` | boolean | Yes |
| `protocol` | smb / sftp / ftp / webdav / nfs / local | No |
| `host` | string | No |
| `port` | integer / null | No |
| `share` | string | No |
| `base_path` | string | No |
| `storage_path` | string | No |
| `use_as_storage` | boolean | No |
| `auth_mode` | anonymous / password | No |
| `username` | string | No |
| `domain` | string | No |
| `has_password` | boolean | No |
| `use_tls` | boolean | No |
| `verify_tls` | boolean | No |
| `updated_at` | string / null | No |

### NasCreateFolderRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `folder_path` | string | Yes |

### NasCreateFolderResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `success` | boolean | Yes |
| `path` | string | Yes |
| `message` | string | No |

### NasFoldersResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `current_path` | string | No |
| `parent_path` | string / null | No |
| `folders` | array of string | No |
| `tree` | array of string | No |

### NasReachabilityStatus

| Field | Type or referenced schema | Required |
|---|---|---|
| `connected` | boolean | No |
| `latency_ms` | number / null | No |

### NasStatusResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `status` | CONNECTED / DISCONNECTED / UNKNOWN | No |
| `is_connected` | boolean | No |
| `configured` | boolean | Yes |
| `connected` | boolean | Yes |
| `protocol` | smb / sftp / ftp / webdav / nfs / local / null | No |
| `host` | string / null | No |
| `port` | integer / null | No |
| `latency_ms` | number / null | No |
| `reachability` | NasReachabilityStatus / null | No |
| `checked_at` | string / null | No |
| `is_stale` | boolean | No |
| `message` | string / null | No |

### NasTestAccessRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `folder_path` | string | No |

### NasTestAccessResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `read_access` | boolean | Yes |
| `write_access` | boolean | Yes |
| `message` | string | No |

### NasTestResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `ok` | boolean | Yes |
| `can_read` | boolean | Yes |
| `can_write` | boolean | Yes |
| `message` | string | Yes |
| `latency_ms` | integer / null | No |
| `sample_files` | array of string | No |

### NasTransferInput

| Field | Type or referenced schema | Required |
|---|---|---|
| `direction` | local_to_nas / nas_to_local | No |
| `source_folder` | string | No |
| `destination_folder` | string | No |
| `max_images` | integer | No |

### NasTransferResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `ok` | boolean | Yes |
| `direction` | string | Yes |
| `transferred_count` | integer | No |
| `total_bytes` | integer | No |
| `duration_s` | number | No |
| `message` | string | No |
| `sample_files` | array of string | No |

### NasVerifyFolderRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `folder_path` | string | No |

### NasVerifyFolderResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `exists` | boolean | Yes |
| `path` | string | Yes |
| `message` | string | No |

### PageResponse_AssetResponse_

| Field | Type or referenced schema | Required |
|---|---|---|
| `items` | array of AssetResponse | Yes |
| `total` | integer | Yes |
| `limit` | integer | Yes |
| `offset` | integer | Yes |

### PageResponse_JobResponse_

| Field | Type or referenced schema | Required |
|---|---|---|
| `items` | array of JobResponse | Yes |
| `total` | integer | Yes |
| `limit` | integer | Yes |
| `offset` | integer | Yes |

### ProjectAssetEligibilitySummary

| Field | Type or referenced schema | Required |
|---|---|---|
| `project_id` | string | Yes |
| `total_assets` | integer | Yes |
| `pool_assets` | integer | Yes |
| `assigned_pool_assets` | integer | Yes |
| `eligible_assets` | integer | Yes |
| `assigned_assets` | integer | Yes |
| `completed_assets` | integer | Yes |
| `excluded_assets` | integer | Yes |
| `eligible_asset_ids` | array of string | Yes |

### ProjectAssignmentCreateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `dataset_name` | string / null | No |
| `title` | string | Yes |
| `annotator_user_id` | integer | Yes |
| `asset_ids` | array of string / null | No |
| `max_items` | integer / null | No |

### ProjectAssignmentSummary

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `project_id` | string / null | No |
| `dataset_id` | integer | Yes |
| `dataset_name` | string / null | No |
| `annotator_id` | integer | Yes |
| `annotator_username` | string / null | No |
| `requested_count` | integer | Yes |
| `allocated_count` | integer | Yes |
| `status` | string | Yes |
| `pending_count` | integer | No |
| `in_progress_count` | integer | No |
| `completed_count` | integer | No |
| `rejected_count` | integer | No |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### ProjectBatchCreateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `dataset_id` | integer / null | No |
| `batch_title_prefix` | string | No |
| `images_per_batch` | integer | No |
| `max_images` | integer / null | No |
| `asset_ids` | array of string / null | No |
| `select_all_matching` | boolean | No |
| `status_filter` | string / null | No |
| `source_type` | string / null | No |
| `search` | string / null | No |
| `annotator_user_id` | integer / null | No |

### ProjectBatchCreateResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `project_id` | string | Yes |
| `dataset_id` | integer | Yes |
| `dataset_name` | string | Yes |
| `total_images_batched` | integer | Yes |
| `images_per_batch_requested` | integer | Yes |
| `total_batches_created` | integer | Yes |
| `batches` | array of BatchDistributionItem | Yes |

### ProjectCreateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `name` | string | Yes |
| `project_code` | string / null | No |
| `description` | string / null | No |
| `task_type` | string | No |
| `target_labels` | array of string | No |
| `label_taxonomy` | array of object | No |
| `target_count` | integer / null | No |
| `storage_destination` | string | No |
| `nas_path` | string / null | No |
| `ai_config` | object | No |
| `source_config` | object | No |
| `dataset_goal` | object | No |

### ProjectDatasetSummary

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `project_id` | string / null | No |
| `name` | string | Yes |
| `title` | string / null | No |
| `description` | string / null | No |
| `remote_path` | string | Yes |
| `project_status` | string | Yes |
| `catalog_state` | string | Yes |
| `file_count` | integer | No |
| `assignment_count` | integer | No |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### ProjectImageItem

| Field | Type or referenced schema | Required |
|---|---|---|
| `asset_id` | string | Yes |
| `job_id` | string | Yes |
| `job_name` | string / null | No |
| `source_type` | string | Yes |
| `source_url` | string / null | No |
| `file_path` | string | Yes |
| `original_name` | string / null | No |
| `thumbnail_url` | string / null | No |
| `file_size_bytes` | integer / null | No |
| `width` | integer / null | No |
| `height` | integer / null | No |
| `status` | string | Yes |
| `relevance_score` | number / null | No |
| `dedup_score` | number / null | No |
| `annotation_path` | string / null | No |
| `has_annotations` | boolean | No |
| `annotation_origin` | string / null | No |
| `needs_annotation` | boolean | No |
| `nas_annotation_issue` | string / null | No |
| `created_at` | string | Yes |

### ProjectImagesResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `project_id` | string | Yes |
| `items` | array of ProjectImageItem | Yes |
| `total` | integer | Yes |
| `page` | integer | Yes |
| `page_size` | integer | Yes |
| `total_pages` | integer | Yes |

### ProjectJobCreateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `name` | string / null | No |
| `query` | string / null | No |
| `sources` | array of string / null | No |
| `target_count` | integer / null | No |
| `config` | object / null | No |

### ProjectJobSummary

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `project_id` | string / null | No |
| `name` | string | Yes |
| `query` | string | Yes |
| `status` | string | Yes |
| `preparation_status` | string / null | No |
| `sources` | array of string | Yes |
| `target_count` | integer | No |
| `total_discovered` | integer | No |
| `total_downloaded` | integer | No |
| `total_filtered_out` | integer | No |
| `total_accepted` | integer | No |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### ProjectResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | string | Yes |
| `project_code` | string | Yes |
| `name` | string | Yes |
| `description` | string / null | No |
| `task_type` | string | Yes |
| `target_labels` | array of string | Yes |
| `label_taxonomy` | array of object | No |
| `target_count` | integer | Yes |
| `storage_destination` | string | No |
| `nas_path` | string / null | No |
| `ai_config` | object | No |
| `source_config` | object | No |
| `dataset_goal` | object | No |
| `status` | string | Yes |
| `created_by` | integer / null | No |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |
| `total_jobs` | integer | No |
| `curated_images_count` | integer | No |
| `annotated_images_count` | integer | No |
| `total_datasets` | integer | No |

### ProjectReviewActionRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `action` | string | Yes |
| `reason` | string / null | No |

### ProjectReviewItemSummary

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `assignment_id` | integer | Yes |
| `file_id` | integer | Yes |
| `ordinal` | integer | Yes |
| `file_path` | string | Yes |
| `image_url` | string | Yes |
| `item_state` | string | Yes |
| `annotator_id` | integer | Yes |
| `annotator_username` | string / null | No |
| `submission_id` | integer / null | No |
| `raw_content` | string / null | No |
| `validation_state` | string / null | No |
| `created_at` | string / null | No |
| `updated_at` | string / null | No |

### ProjectStatisticsResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `project_id` | string | Yes |
| `status` | string | Yes |
| `target_count` | integer | Yes |
| `total_jobs` | integer | No |
| `active_jobs` | integer | No |
| `completed_jobs` | integer | No |
| `failed_jobs` | integer | No |
| `total_discovered` | integer | No |
| `total_downloaded` | integer | No |
| `total_filtered_out` | integer | No |
| `total_curated` | integer | No |
| `total_datasets` | integer | No |
| `total_assignments` | integer | No |
| `total_annotation_items` | integer | No |
| `items_pending` | integer | No |
| `items_in_progress` | integer | No |
| `items_submitted` | integer | No |
| `items_approved` | integer | No |
| `items_rejected` | integer | No |
| `collection_progress_pct` | number | No |
| `annotation_progress_pct` | number | No |

### ProjectUpdateRequest

| Field | Type or referenced schema | Required |
|---|---|---|
| `name` | string / null | No |
| `description` | string / null | No |
| `task_type` | string / null | No |
| `target_labels` | array of string / null | No |
| `label_taxonomy` | array of object / null | No |
| `target_count` | integer / null | No |
| `storage_destination` | string / null | No |
| `nas_path` | string / null | No |
| `ai_config` | object / null | No |
| `source_config` | object / null | No |
| `dataset_goal` | object / null | No |
| `status` | string / null | No |

### ReadinessStatus

| Field | Type or referenced schema | Required |
|---|---|---|
| `status` | string | Yes |
| `database` | string | Yes |
| `worker_queue` | string | Yes |
| `rclone` | string | Yes |

### SourceSelectionMode

manual / auto / random.

### SourceType

roboflow / kaggle / youtube / web / coco / open_images / pascal_voc / visual_genome / davis / sun_rgbd / nuscenes / kitti / nas_share.

### SyncJobOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `job_type` | string | Yes |
| `status` | string | Yes |
| `payload` | object | Yes |
| `attempts` | integer | Yes |
| `max_retries` | integer | Yes |
| `error` | string / null | Yes |
| `next_attempt_at` | string | Yes |
| `claimed_worker` | string / null | Yes |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### TokenResponse

| Field | Type or referenced schema | Required |
|---|---|---|
| `access_token` | string | Yes |
| `token_type` | string | No |
| `role` | string | Yes |
| `username` | string | Yes |
| `expires_in_seconds` | integer / null | No |

### UserCreate

| Field | Type or referenced schema | Required |
|---|---|---|
| `username` | string | Yes |
| `password` | string | Yes |
| `role` | string | No |
| `is_active` | boolean | No |

### UserOut

| Field | Type or referenced schema | Required |
|---|---|---|
| `id` | integer | Yes |
| `username` | string | Yes |
| `role` | string | Yes |
| `is_active` | boolean | Yes |
| `created_at` | string | Yes |
| `updated_at` | string | Yes |

### UserUpdate

| Field | Type or referenced schema | Required |
|---|---|---|
| `role` | string / null | No |
| `is_active` | boolean / null | No |
| `password` | string / null | No |

### ValidationError

| Field | Type or referenced schema | Required |
|---|---|---|
| `loc` | array of string / integer | Yes |
| `msg` | string | Yes |
| `type` | string | Yes |
| `input` | unspecified | No |
| `ctx` | object | No |
