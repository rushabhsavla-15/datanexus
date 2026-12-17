# DataNexus User Guide

---

## 1. Introduction

**DataNexus** is a unified computer vision data platform that manages the entire lifecycle of AI training datasets—from sourcing raw images to delivering verified, export-ready labeled datasets. Data engineers can automatically collect and filter images from 13 public, web, video, and network storage sources, or run SAM 3.1 auto-annotation before human review. Annotation managers can also register existing NAS folders directly via **Manual Assignment**, assign batches to annotators, review every image, and freeze immutable dataset versions for model training.

### User Roles & Permissions
- **Super Admin (`SUPER_ADMIN`):** Unrestricted access to every platform capability, including NAS configuration, API credentials, user/device management, projects, manual assignments, reviews, reports, and audit logs.
- **Data Engineer (`DATA_ENGINEER`):** Configures NAS storage and source API credentials, creates projects, launches data collection and curation runs, inspects filtered assets, hands off curated datasets to annotation, and freezes or exports dataset versions.
- **Workspace Admin / Annotation Manager (`ADMIN` / `MANAGER`):** Manages team accounts and enrolled workstations, registers NAS folders in Manual Assignment, allocates image batches to annotators, performs image-by-image quality review, approves or returns completed batches, and generates daily productivity reports.
- **Annotator (`ANNOTATOR`):** Signs in to the Local App on their workstation, downloads assigned batches (images and any pre-existing labels), draws or refines annotations in X-AnyLabeling, submits progress checkpoints, and corrects any rejected items.

### Big-Picture Workflow
```
Project ──▶ Collect ──▶ Curate ──▶ Send to Annotation ──▶ Assign ──▶ Annotate (Local App + X-AnyLabeling) ──▶ Review ──▶ Version ──▶ Export
                                         ▲
                                         └── (Or skip collection & assign existing NAS folders directly via Manual Assignment)
```

---

## 2. Getting Started

### Login
**Where:** `/login` · **Who:** All users
**What it does:** Authenticates your account and configures your workspace navigation and permissions based on your assigned role.
**How to use it:**
1. Enter your **Username** (1) and **Password** (2).
2. Click **Sign In** (3) to open the Platform Overview dashboard.
![Login Screen](images/01_login_page.png)
**Good to know:** If your account is deactivated by an administrator, sign-in is blocked until re-enabled in **Team → Platform Users**.

### Navigation, NAS Status & Notifications
**Where:** Left Sidebar & Top Bar (all authenticated screens) · **Who:** All authenticated users
**What it does:** The left sidebar provides one-click access to **Dashboard**, **Projects**, **Team**, **Activity**, **Reports & Analytics**, and **Settings**, plus a **+ New Project** shortcut for engineers and admins. The top bar shows the live **NAS Status** pill (green when connected), the **Submission Notifications** bell (with a badge count of batches awaiting review), a light/dark theme toggle, and your current username and role.
**How to use it:**
1. Confirm the **NAS Connected** pill is green before launching collection runs or assigning NAS batches.
2. Click the **Bell** icon at any time to see which annotators have submitted batches for review and jump directly to their batch.
![Submission Notifications Bell](images/47_global_notifications_bell.png)

---

## 3. Settings

### Central NAS Storage
**Where:** Sidebar → Settings → Central NAS Storage · **Who:** `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER`
**What it does:** Configures the central Network Attached Storage (NAS) connection used for storing collected images, reading existing NAS folders in Manual Assignment, and staging annotator workspaces. Supports **SFTP**, **SMB/CIFS**, **WebDAV**, **FTP/FTPS**, **NFS**, and **Mounted Path** protocols, and includes a live **NAS Directory Browser** with folder creation and read/write access testing.
**How to use it:**
1. Open **Settings → Central NAS Storage** and click **Edit connection** (or choose a protocol in the configuration form).
2. Enter the host, port, base path, and credentials, then click **Save**.
3. Click **Test Access** or **Test Connection** to verify both read and write permissions before running jobs.
![NAS Storage Settings](images/02_settings_nas.png)
![NAS Connection Test](images/14_nas_test.png)
**Good to know:** Credentials and passwords are encrypted at rest and never displayed in plain text after saving.

### Source API Credentials
**Where:** Sidebar → Settings → Source API Credentials · **Who:** `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER`
**What it does:** Stores encrypted API keys and tokens for external dataset providers—such as **Kaggle**, **Roboflow Universe**, and **YouTube Data API**—so collection jobs can authenticate automatically.
**How to use it:**
1. Click **Add credential** (top right or inside the tab).
2. Select the provider, paste your API key/token, and save.
![Source API Credentials](images/03_settings_credentials.png)
**Good to know:** Public sources such as Open Images V7, COCO, Pascal VOC, and Web Image Search work without adding credentials.

### Security & Policies
**Where:** Sidebar → Settings → Security & Policies · **Who:** `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER`
**What it does:** Summarizes active platform security protections (token authentication, role-based access control, encrypted credential storage) and supported annotation export contracts (`JSON`, `COCO`, `YOLO`, `Pascal VOC`).
![Security & Policies](images/04_settings_security.png)

---

## 4. Team

### Platform Users
**Where:** Sidebar → Team → Platform Users · **Who:** `SUPER_ADMIN`, `ADMIN`, `MANAGER`
**What it does:** Manages all user accounts on the platform, displaying each user's username, role badge, active status, and creation date. Administrators can create new users, toggle active/inactive status, or remove unused accounts.
**How to use it:**
1. Click **Add User** to open the user creation dialog.
2. Enter a unique **Username**, set a **Password**, and select the appropriate **Role** (`ANNOTATOR`, `DATA_ENGINEER`, `ADMIN`, or `SUPER_ADMIN`).
3. Click **Create** to save the account immediately.
![Create User Dialog](images/05_team_create_user_dialog.png)
![Users List](images/06_team_users_list.png)
**Good to know:** The platform prevents disabling or deleting the last active `SUPER_ADMIN` account so you cannot lock yourself out.

### Desktop Workstations (Devices)
**Where:** Sidebar → Team → Desktop Workstations · **Who:** `SUPER_ADMIN`, `ADMIN`, `MANAGER`
**What it does:** Lists every annotator workstation enrolled with the Local App, showing the device name, identifier, assigned user, active status, and last-seen heartbeat timestamp. Managers can revoke access for retired or unauthorized machines.
![Desktop Workstations](images/07_team_devices.png)

### Annotator Desktop Client
**Where:** Sidebar → Team → Annotator Desktop Client · **Who:** All authenticated users
**What it does:** Provides a direct download for the packaged `DataNexus-Annotator-Client.zip` bundle along with step-by-step setup instructions for annotators running the Local App and X-AnyLabeling on their workstations.
![Annotator Desktop Client](images/08_team_desktop_app.png)

---

## 5. Projects

### Projects List
**Where:** Sidebar → Projects (`/projects`) · **Who:** All authenticated users
**What it does:** Shows all vision AI project workspaces with their unique project code (e.g., `PRJ-HELM-1128`), task type, current status, target image goal, and overall progress bar. Engineers and admins can also edit project metadata or safely delete test projects from each card.
![Projects List](images/09_projects_list.png)

### New Project Wizard (3 Steps)
**Where:** Sidebar → **+ New Project** (`/projects/new`) · **Who:** `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER`
**What it does:** Creates a complete project workspace in three guided steps—defining classes, choosing the computer vision task type, and provisioning the NAS storage folder.
**How to use it:**
1. **Step 1 — Project Information & Classes:** Enter the **Project Name** (1), **Target Image Count** (2), optional description, and add each **Class Label** (3) (for example, `helmet` and `head`).
![New Project Step 1](images/10_projects_new_step1_classes.png)
2. **Step 2 — Annotation Task Type:** Choose the annotation output contract (**Object Detection**, **Instance Segmentation**, **Semantic Segmentation**, **Image Classification**, **OCR**, or **Keypoint**).
![New Project Step 2](images/11_projects_new_step2_task_type.png)
3. **Step 3 — Storage Destination & NAS:** Choose **NAS** (recommended) or **Local**, browse or create a parent directory on the NAS, verify folder access, and click **Complete & Launch Project Workspace**.
![New Project Step 3](images/12_projects_new_step3_storage_nas.png)

### Project Detail – All 9 Workspace Tabs
**Where:** Projects → `<Project>` (`/projects/:projectId`) · **Who:** All authenticated users (write actions gated by role)

1. **Overview Tab:** Displays run counts, curated image progress toward your project goal, the project's class taxonomy, recent collection runs, and quick-launch buttons (**Launch Collection Run**, **Assign Batch**, **Freeze Version**).
![Project Overview Tab](images/13_project_tab_overview.png)
2. **Sources Tab:** Shows all 13 configurable data sources—**Open Images V7**, **Pascal VOC**, **Visual Genome**, **COCO**, **DAVIS**, **nuScenes**, **SUN RGB-D**, **Web Image Search**, **Kaggle**, **Roboflow Universe**, **YouTube Video Frames**, and **NAS Network Share**—so you can configure defaults per source.
![Project Sources Tab](images/14_project_tab_sources.png)
3. **Runs Tab:** Lists every collection run launched in this project with its status, discovered vs. curated image counts, and action buttons to inspect the job or **Send to Annotation**.
![Project Runs Tab](images/28_project_tab_runs_populated.png)
4. **AI Config Tab:** Configures **SAM 3.1 Auto-Annotation** settings—enabling/disabling automatic pre-labeling, adjusting confidence threshold and NMS/IoU overlap, and selecting the compute device (GPU/CPU).
![Project AI Config Tab](images/16_project_tab_ai_config.png)
5. **Review Tab:** Tracks all annotation batches created from this project's Dataset Pool, showing each annotator's progress bar, status (`READY`, `IN_PROGRESS`, `SUBMITTED_FOR_REVIEW`, `COMPLETED`), and inline **Approve** / **Reject** / **View** controls.
![Project Review Tab](images/17_project_tab_review_empty.png)
6. **Dataset Pool Tab:** Displays curated images ready for batch assignment with class/status filters, thumbnail previews, and the **Assign Batch** button.
![Project Dataset Pool Tab](images/29_project_tab_dataset_pool_populated.png)
7. **Manual Assignment Tab:** Lets managers select existing NAS folders (including pre-existing `.json` annotations) directly for manual assignment without going through Dataset Pool, scan them, and assign directory-scoped tasks to annotators.
![Project Manual Assignment Tab](images/31_manual_assign_folder_ready.png)
8. **Versions & Export Tab:** Freezes immutable dataset snapshots (e.g., `v1.0`) and exports labeled datasets in **YOLO**, **COCO**, or **Pascal VOC** format.
![Project Versions Tab](images/41_project_versions_list.png)
9. **Settings Tab:** Edits project name, description, NAS path, and target count, or deletes the project and its associated records.
![Project Settings Tab](images/21_project_tab_settings.png)

---

## 6. Collection Jobs & Sources

### Launch Collection Run, Jobs List & New Job
**Where:** Project → **Launch Collection Run** or `/jobs` (`/jobs/new`) · **Who:** `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER`
**What it does:** Launches an automated data collection and curation pipeline across one or more of the 13 sources using your search keywords and max image limit. You can monitor all jobs across projects from `/jobs` or create a standalone job from `/jobs/new`.
**How to use it:**
1. Click **Launch Collection Run**, enter search keywords (for example, `construction worker helmet, worker hard hat`), toggle your desired sources, and submit.
2. Track all active and finished runs in `/jobs`.
![Launch Collection Run Modal](images/22_project_launch_run_modal.png)
![Jobs List](images/23_jobs_list.png)
![New Job Page](images/24_jobs_new.png)

### Job Detail (Live Progress)
**Where:** `/jobs/:jobId` · **Who:** All authenticated users
**What it does:** Shows real-time pipeline stage progress—Discovery, Download, Relevance Filtering, Deduplication, Standardization, and NAS Upload—alongside per-source counts and the **Send to Annotation** handoff button once completed.
![Job Detail Progress](images/25_job_detail_progress.png)

---

## 7. Curation Results (Job Assets)

### Job Assets Gallery & Asset Detail Modal
**Where:** `/jobs/:jobId/assets` · **Who:** All authenticated users
**What it does:** Lets you audit every image evaluated by the curation pipeline. Filter by **Accepted**, **Rejected (Relevance)**, or **Duplicate**, and click any image to open the detail modal showing its source, dimensions, relevance score, and NAS path.
**How to use it:**
1. Open a job and click **View Assets** (or navigate to `/jobs/:jobId/assets`).
2. Use the status filter tabs to compare accepted images against filtered duplicates or low-relevance images, and click a thumbnail to inspect full metadata.
![Job Assets Gallery](images/26_job_assets_gallery.png)
![Job Asset Detail Modal](images/27_job_asset_detail_modal.png)

---

## 8. Annotation Datasets & Manual Assignment

### Annotation Datasets
**Where:** `/annotation/datasets` and `/annotation/datasets/:datasetId` · **Who:** `SUPER_ADMIN`, `ADMIN`, `MANAGER`
**What it does:** Lists every dataset registered for annotation (from Data Sourcing handoffs or NAS folders), showing its catalog state (`IDLE`, `SCANNING`, `READY`, `ERROR`), remote NAS path, directory tree counts (images and JSONs), and individual cataloged files.
![Annotation Datasets List](images/34_annotation_datasets_list.png)
![Annotation Dataset Detail](images/35_annotation_dataset_detail.png)

### Manual Assignment (NAS Folders & Pre-Annotated Data)
**Where:** Project → **Manual Assignment** tab (`/projects/:projectId?tab=manual_assignment`) · **Who:** `SUPER_ADMIN`, `ADMIN`, `MANAGER`
**What it does:** Registers an existing NAS folder directly for annotation—bypassing Dataset Pool—automatically pairs any pre-existing `.json` annotation files (in the same folder or an `annotations/` subfolder) with their images as a single item count, and assigns directory-scoped batches to annotators.
**How to use it:**
1. Click **Select from NAS**, browse to the NAS directory containing your images (for example, `ai_data_collection/demo_helmet_manual`), click **Select**, and submit **Add & Scan Folder**.
![Select NAS Folder Modal](images/30_manual_assign_select_nas_modal.png)
2. Once the catalog state shows **READY**, expand the folder card to review Total, Available, Assigned, and Completed image counts, then click **Assign to Annotator**.
![Manual Assignment Folder Ready](images/31_manual_assign_folder_ready.png)
3. Select the **Directory Scope** (`/` or a specific subfolder with image/JSON counts), **Scope Matching** (`RECURSIVE` or `DIRECT`), **Annotator**, and **Images to Allocate**, then click **Assign Task**.
![Create Manual Assignment Modal](images/32_manual_assign_create_task_modal.png)
![Manual Assignment Created](images/33_manual_assign_task_created.png)
**Good to know:** If you cancel an unfinished assignment, all uncompleted images and their paired `.json` files are automatically restored from the annotator workspace back to the dataset folder and marked `Available` again for reassignment.

---

## 9. Assignments

### Assignments List, New Assignment & Assignment Detail
**Where:** `/annotation/assignments`, `/annotation/assignments/new`, `/annotation/assignments/:assignmentId` · **Who:** `SUPER_ADMIN`, `ADMIN`, `MANAGER` (and `ANNOTATOR` for own tasks)
**What it does:** Tracks every annotation batch across its lifecycle (`PREPARING` → `READY` → `IN_PROGRESS` → `SUBMITTED_FOR_REVIEW` → `COMPLETED`, or `PAUSED` / `CANCELLED`). On **Assignment Detail**, managers can pause, resume, or cancel a batch, inspect submitted images one by one with class-colored annotation overlays, accept/reject/dump individual items, dispatch rejected items back for rework, and approve or deny final completion.
![Assignments List](images/36_assignments_list.png)
![New Assignment](images/38_assignments_new.png)
![Assignment Detail](images/37_assignment_detail.png)

---

## 10. Local App & X-AnyLabeling (Annotator Desktop)

### Local App Workspace & X-AnyLabeling Editor
**Where:** Desktop Application (`local-app`) · **Who:** `ANNOTATOR`
**What it does:** Provides an offline-capable workstation client for annotators. It separates work into **Assignment** for new batches and **Re-annotation task** for rejected images with reviewer comments. It downloads the assigned images and annotations, opens X-AnyLabeling, and submits checked work back for review.
**How to use it:**
1. Select the ready batch in **Assigned Tasks**, then click **1. Download Assigned Images**. The download status and remaining image count appear below the button.
![Select and download an assigned batch](images/95_local_app_download_assigned_batch.png)
2. Wait until the download is complete. The Local App reports how many images are available and asks whether to open X-AnyLabeling.
![Download complete and open X-AnyLabeling prompt](images/96_local_app_download_complete.png)
3. Review the downloaded images and existing labels in X-AnyLabeling. Correct any boxes or masks, save the image, and mark the image as **Passed** before moving to the next file.
![X-AnyLabeling with existing annotations](images/97_xanylabeling_existing_annotations.png)
4. A manager receives the submitted batch in **Review Queue**. The notification bell shows new items waiting for review.
![Review Queue notification](images/98_review_queue_notification.png)
5. The manager opens the assignment, selects a submitted image, and uses **Inspect** to compare its labels with the image.
![Assignment image inspector](images/99_assignment_image_inspector.png)
6. If an image is incorrect, the manager selects **Reject & Reassign** and enters a mandatory correction instruction for the annotator.
![Mandatory rejection comment](images/100_rejection_comment_dialog.png)
7. The rejected image appears in the annotator's **Re-annotation task** queue. The original batch remains visible with a rework status.
![Local App re-annotation queue](images/101_local_app_reannotation_queue.png)
8. Download the rework image, open it in X-AnyLabeling, read the reviewer comment, correct the label, mark it Passed, and submit it again.
![X-AnyLabeling re-annotation editor](images/102_reannotation_xanylabeling_editor.png)

---

## 11. Review & Rework

### Manager Review Queue
**Where:** `/annotation/reviews` (or Assignment Detail Inspector) · **Who:** `SUPER_ADMIN`, `ADMIN`, `MANAGER`
**What it does:** Centralizes submitted annotations awaiting manager verification. Each image is displayed with class-colored bounding boxes/polygons so managers can **Accept** accurate labels, **Reject** with a mandatory rework comment, or **Dump** unusable images, then click **Send Back to Annotator** for rejected items and **Approve Completion** once all items pass.
![Review Queue](images/39_reviews_queue.png)

---

## 12. Versions & Export

### Freeze Version & Export Dataset
**Where:** Project → **Versions & Export** tab (`/projects/:projectId?tab=versions`) · **Who:** `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER`
**What it does:** Freezes an immutable, reproducible snapshot of all curated and verified images in the project so training runs can reference an exact dataset version, and exports labeled archives in **YOLO**, **COCO**, or **Pascal VOC** format.
**How to use it:**
1. Click **Freeze Version**, enter a version tag (for example, `v1.0`) and optional release notes, and confirm.
2. Click **Export** on a frozen version and choose **YOLO**, **COCO**, or **Pascal VOC** to generate and download the dataset archive.
![Freeze Version Modal](images/40_project_freeze_version_modal.png)
![Versions List](images/41_project_versions_list.png)

---

## 13. Reports & Analytics

### Live Reports & Daily Report Export
**Where:** Sidebar → **Reports & Analytics** (`/reports`) · **Who:** `SUPER_ADMIN`, `ADMIN`, `MANAGER`
**What it does:** Tracks annotation throughput, approval/rejection rates, annotator turnaround time (in **hours**), and per-project progress with date-range, project, and annotator filters. Managers can download daily management reports in **PDF**, **XLSX**, or **CSV** format.
![Reports & Analytics](images/42_reports_analytics.png)

---

## 14. Activity

### Audit Trail, Sync Job Queue & Background Workers
**Where:** Sidebar → **Activity** (`/activity`) · **Who:** `SUPER_ADMIN`, `ADMIN`, `MANAGER`
**What it does:** Provides complete operational visibility across three tabs:
1. **Security & Audit Trail:** Chronological log of logins, project/dataset creation, assignment actions, and review decisions.
2. **Sync Job Queue:** Tracks background NAS operations (`CATALOG_SCAN`, `PREPARE_ASSIGNMENT`, `BATCH_UPLOAD_ANNOTATIONS`) with retry controls if a transient network issue occurs.
3. **Background Workers:** Live health and queue status for Celery and Sync Worker processes.
![Audit Trail](images/43_activity_audit.png)
![Sync Job Queue](images/44_activity_sync_jobs.png)
![Background Workers](images/45_activity_workers.png)

---

## 15. Dashboard

### Platform Overview
**Where:** Sidebar → **Dashboard** (`/`) · **Who:** All authenticated users
**What it does:** Displays real-time platform KPIs (**Active Projects**, **Curated Assets**, **Annotation Batches**, **Review Queue**), **Active AI Projects**, **Manual Annotation Projects (NAS)**, **Project Assignment Distribution**, **Annotator Workload & Progress** (with clickable batch badges), **Submission Notifications**, and **Infrastructure Status**.
![Dashboard](images/46_dashboard_final.png)

---

## 16. End-to-End Walkthrough: Helmet Detection – Demo

1. **Configure NAS & Create Demo Team (`demo_admin`):** Verified the SFTP NAS connection in **Settings → Central NAS Storage** (`02_settings_nas.png`) and created `demo_admin`, `demo_engineer`, `demo_manager`, and `demo_annotator` in **Team → Platform Users** (`06_team_users_list.png`).
2. **Create Project (`demo_engineer`):** Completed the 3-step wizard for **"Helmet Detection – Demo"** (`OBJECT_DETECTION`, classes `helmet` and `head`, target `40` images, NAS storage) (`10_projects_new_step1_classes.png` → `12_projects_new_step3_storage_nas.png`).
3. **Collect & Curate (`demo_engineer`):** Launched a Web Image Search collection run (`"construction worker helmet, worker hard hat"`) (`22_project_launch_run_modal.png`), monitored live progress (`25_job_detail_progress.png`), and reviewed curated assets (`26_job_assets_gallery.png`).
4. **Manual Assignment from NAS (`demo_manager`):** Opened the project's **Manual Assignment** tab, selected `ai_data_collection/demo_helmet_manual` (`30_manual_assign_select_nas_modal.png`), waited for the 12-image catalog scan (`31_manual_assign_folder_ready.png`), and assigned 10 images to `demo_annotator` (`32_manual_assign_create_task_modal.png` → `33_manual_assign_task_created.png`).
5. **Annotate, Reject & Rework (`ANNOTATOR` / `MANAGER`):** The annotator downloaded the assigned batch (`95_local_app_download_assigned_batch.png`), confirmed the download and opened X-AnyLabeling (`96_local_app_download_complete.png` → `97_xanylabeling_existing_annotations.png`). The manager inspected the submitted image (`98_review_queue_notification.png` → `99_assignment_image_inspector.png`) and rejected it with a correction instruction (`100_rejection_comment_dialog.png`). The annotator found the item in the Re-annotation task queue and corrected it in X-AnyLabeling (`101_local_app_reannotation_queue.png` → `102_reannotation_xanylabeling_editor.png`).
6. **Version, Reports & Overview (`demo_engineer` / `demo_admin`):** The engineer froze a dataset version (`41_project_versions_list.png`) and exported its result. The admin reviewed Reports (`42_reports_analytics.png`), Activity (`43_activity_audit.png`–`45_activity_workers.png`), and the final Dashboard (`46_dashboard_final.png`).

---

## 17. Quick Reference

| I want to… | Go to… | Who can do it |
|---|---|---|
| Configure NAS storage or API keys | Sidebar → Settings | `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER` |
| Create users or download Desktop App | Sidebar → Team | `SUPER_ADMIN`, `ADMIN`, `MANAGER` |
| Create a new vision AI project | Sidebar → + New Project | `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER` |
| Collect images from web or datasets | Project → Launch Collection Run | `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER` |
| Inspect accepted/rejected/duplicate images | Runs → View Job → Assets | All authenticated users |
| Assign existing NAS images & JSONs directly | Project → Manual Assignment | `SUPER_ADMIN`, `ADMIN`, `MANAGER` |
| Review submitted images & approve batches | Assignment Detail / `/annotation/reviews` | `SUPER_ADMIN`, `ADMIN`, `MANAGER` |
| Freeze a dataset version & export YOLO/COCO | Project → Versions & Export | `SUPER_ADMIN`, `ADMIN`, `DATA_ENGINEER` |
| Download daily PDF/XLSX/CSV reports | Sidebar → Reports & Analytics | `SUPER_ADMIN`, `ADMIN`, `MANAGER` |
| View audit logs, sync jobs, and workers | Sidebar → Activity | `SUPER_ADMIN`, `ADMIN`, `MANAGER` |

---

## 18. Appendix: What Happens Behind Each Action

| User Action | Backend Endpoint (Method + Path) | Result |
|---|---|---|
| Sign in | `POST /api/v1/auth/login` | Issues session cookie/JWT and loads user role |
| Save / test NAS config | `PUT /curation/nas/config`, `POST /curation/nas/test` | Encrypts NAS credentials and verifies read/write access |
| Create team user | `POST /api/v1/users` | Creates user account with assigned role |
| Create project | `POST /api/v1/projects` | Creates project workspace, taxonomy, and NAS directory |
| Launch collection run | `POST /api/v1/projects/{project_id}/jobs` | Queues Celery discovery, download, filtering, and dedup tasks |
| Hand off job to annotation | `POST /api/v1/handoff/jobs/{job_id}/send-to-annotation` | Registers annotation dataset and queues catalog scan |
| Add NAS folder (Manual Assignment) | `POST /api/v1/annotation/datasets` | Registers NAS folder with `project_id` and queues `CATALOG_SCAN` |
| Assign batch to annotator | `POST /api/v1/annotation/assignments` | Atomically claims images (`ActiveImageClaim`) and queues `PREPARE_ASSIGNMENT` |
| Pause / Resume / Cancel assignment | `POST /api/v1/annotation/assignments/{id}/{pause\|resume\|cancel}` | Updates status; cancel releases claims & restores NAS files |
| Download annotator bundle | `GET /api/v1/annotation/assignments/{id}/bundle` | Streams flat `.zip` with images and paired `.json` annotations |
| Submit annotations (Local App) | `POST /api/v1/annotation/submissions/bulk` | Saves `AnnotationSubmission` records and queues NAS sync |
| Accept / Reject / Dump image | `POST /api/v1/annotation/submissions/reviews/{item_id}/decide` | Updates item state (`VERIFIED_COMPLETE`, `REJECTED`, `DUMPED`) |
| Dispatch rejected for rework | `POST /api/v1/annotation/submissions/assignments/{id}/dispatch-rejected` | Sends rejected items back to annotator queue |
| Approve / Deny completion | `POST /api/v1/annotation/assignments/{id}/{approve-completion\|deny-completion}` | Finalizes assignment (`COMPLETED`) and consolidates NAS files |
| Freeze dataset version | `POST /api/v1/projects/{project_id}/versions` | Creates immutable version snapshot |
| Export dataset (YOLO/COCO/VOC) | `POST /api/v1/projects/{project_id}/export` | Packages labeled dataset archive for download |
| Generate daily report (PDF/XLSX/CSV) | `GET /api/v1/reports/export` | Renders report with turnaround times in hours |

---

## 19. Not Captured

- **Live SAM 3.1 AI Predictions in the demo project Review tab:** Although `unified_worker_gpu` is running, the demo scenario focused on Web Image Search curation and the Manual Assignment NAS flow without generating live SAM 3.1 predictions.
- **Roboflow Universe source-card screenshot:** No dedicated current capture was available for the `roboflow` source card, although the source is confirmed in the project source configuration code.
- **Disconnected NAS status state:** The running NAS connection was connected, so a safe disconnected-state capture was not available. The connected status and NAS configuration screens are documented.

## Capture Status

The screenshots in this guide were taken from the running DataNexus web application at a 1440×900 viewport. Sensitive credential fields and NAS host values are masked or left blank. The demo account names and demo project shown in the walkthrough are test-only names. The screenshots include 1440×900 web captures and the eight sequential desktop captures for download, X-AnyLabeling, review, rejection, re-annotation, and submission. Sensitive credential fields, usernames, NAS hostnames, and IP values are masked or left blank.
