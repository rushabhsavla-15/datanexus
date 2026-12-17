# DataNexus Web App User Guide

## 1. Introduction

The DataNexus Web App is used to manage projects, collect and curate images, assign annotation work, review submissions, generate reports, and export training datasets. It is intended for Super Admin, Admin/Annotation Manager, and Data Engineer users.

### Main workflow

`Project → Collect → Curate → Send to Annotation → Assign → Review → Version → Export`

Existing NAS folders can also be assigned directly without a collection run.

## 2. Getting Started

### Login
**Where:** `/login` · **Who:** All users

**What it does:** Signs the user into DataNexus and applies role-based navigation and permissions.

**How to use it:**
1. Enter the username and password.
2. Click **Sign In**.

![Login screen](images/01_login_page.png)

### Navigation and status
**Where:** Sidebar and top bar · **Who:** All authenticated users

**What it does:** Provides access to Dashboard, Projects, Team, Activity, Reports & Analytics, and Settings. The top bar shows NAS status, submission notifications, theme controls, and the signed-in role.

**How to use it:**
1. Select a section from the left sidebar.
2. Check the green **NAS Connected** indicator before NAS-based operations.
3. Use the bell to open submitted annotation batches.

![Submission notifications](images/47_global_notifications_bell.png)

## 3. Settings

### Central NAS Storage
**Where:** Sidebar → Settings → Central NAS Storage · **Who:** Super Admin, Admin, Data Engineer

**What it does:** Configures SFTP, SMB/CIFS, WebDAV, FTP/FTPS, NFS, or a mounted path for collected and annotator data.

**How to use it:**
1. Select the protocol and enter the server, path, and credentials.
2. Save the configuration.
3. Select **Test Access** or **Test Connection** before running a job.

![NAS Storage settings](images/02_settings_nas.png)
![NAS connection test](images/14_nas_test.png)

### Source API Credentials
**Where:** Sidebar → Settings → Source API Credentials · **Who:** Super Admin, Admin, Data Engineer

**What it does:** Stores credentials for services such as Kaggle, Roboflow Universe, and YouTube.

**How to use it:**
1. Select **Add credential**.
2. Choose the provider, enter the key or token, and save.

![Source API Credentials](images/03_settings_credentials.png)

### Security
**Where:** Sidebar → Settings → Security & Policies · **Who:** Super Admin, Admin, Data Engineer

**What it does:** Shows the platform's authentication, role, encryption, and export-format overview.

![Security settings](images/04_settings_security.png)

## 4. Team

### Platform Users
**Where:** Sidebar → Team → Platform Users · **Who:** Super Admin, Admin, Manager

**What it does:** Lists platform users and allows account creation, role assignment, activation, and removal.

**How to use it:**
1. Select **Add User**.
2. Enter a username, password, and role.
3. Save, activate, deactivate, or remove the account as needed.

![Create user](images/05_team_create_user_dialog.png)
![Users list](images/06_team_users_list.png)

### Desktop Workstations
**Where:** Sidebar → Team → Desktop Workstations · **Who:** Super Admin, Admin, Manager

**What it does:** Shows registered Local App workstations, assigned users, current status, and last-seen time.

![Desktop workstations](images/07_team_devices.png)

### Desktop App Download
**Where:** Sidebar → Team → Annotator Desktop Client · **Who:** All authenticated users

**What it does:** Provides the Local App package and setup instructions for annotator workstations.

![Desktop App download](images/08_team_desktop_app.png)

## 5. Projects

### Projects List
**Where:** Sidebar → Projects · **Who:** All authenticated users

**What it does:** Displays project codes, task types, status, target counts, and collection progress.

![Projects list](images/09_projects_list.png)

### New Project Wizard
**Where:** Sidebar → New Project · **Who:** Super Admin, Admin, Data Engineer

**What it does:** Creates a project in three steps: project information and classes, task type, and NAS storage.

**How to use it:**
1. Enter the project name, target count, and class labels.
2. Choose the task type.
3. Select or create the NAS storage folder and complete the project.

![Step 1: classes](images/10_projects_new_step1_classes.png)
![Step 2: task type](images/11_projects_new_step2_task_type.png)
![Step 3: NAS storage](images/12_projects_new_step3_storage_nas.png)

### Project Detail Tabs
**Where:** Projects → select a project · **Who:** Depends on role and action

1. **Overview:** project progress and recent runs. ![Overview](images/13_project_tab_overview.png)
2. **Sources:** available collection sources. ![Sources](images/14_project_tab_sources.png)
3. **Runs:** collection run history and handoff controls. ![Runs](images/28_project_tab_runs_populated.png)
4. **AI Config:** SAM 3.1 confidence, NMS/IoU, mask, and compute settings. ![AI Config](images/16_project_tab_ai_config.png)
5. **Review:** annotation batches and completion status. ![Review](images/17_project_tab_review_empty.png)
6. **Dataset:** curated images and batch assignment controls. ![Dataset](images/29_project_tab_dataset_pool_populated.png)
7. **Manual Assignment:** register and assign an existing NAS folder. ![Manual Assignment](images/31_manual_assign_folder_ready.png)
8. **Versions:** create and export dataset snapshots. ![Versions](images/41_project_versions_list.png)
9. **Settings:** edit project details, target count, NAS path, classes, or delete the project. ![Settings](images/21_project_tab_settings.png)

## 6. Collection Jobs and Sources

### Launch Collection Run
**Where:** Project → Launch Collection Run · **Who:** Super Admin, Admin, Data Engineer

**What it does:** Starts discovery, download, filtering, deduplication, standardization, and NAS upload across selected sources.

**How to use it:**
1. Enter search keywords and a maximum image count.
2. Select source connectors or use Auto mode.
3. Review advanced source options and start the run.

![Launch run](images/22_project_launch_run_modal.png)

### Jobs List and Job Detail
**Where:** `/jobs`, `/jobs/:jobId` · **Who:** All authenticated users

**What it does:** Lists collection jobs and shows live stages, source counts, and the Send to Annotation action.

![Jobs list](images/23_jobs_list.png)
![New job](images/24_jobs_new.png)
![Live progress](images/25_job_detail_progress.png)

## 7. Curation Results

### Job Assets
**Where:** `/jobs/:jobId/assets` · **Who:** All authenticated users

**What it does:** Audits accepted, relevance-rejected, and duplicate images. The detail view shows source and processing metadata.

**How to use it:**
1. Open **View Assets** from the job.
2. Switch between Accepted, Rejected, and Duplicates.
3. Select an image to inspect details.

![Job assets](images/26_job_assets_gallery.png)
![Asset detail](images/27_job_asset_detail_modal.png)

## 8. Annotation Datasets

**Where:** `/annotation/datasets` and `/annotation/datasets/:datasetId` · **Who:** Super Admin, Admin, Manager

**What it does:** Lists annotation datasets and exposes catalog status, folders, file counts, and individual image/JSON records.

**How to use it:**
1. Open an existing dataset.
2. Review the directory or file catalog.
3. Rescan or register the dataset when needed.

![Datasets list](images/34_annotation_datasets_list.png)
![Dataset detail](images/35_annotation_dataset_detail.png)

## 9. Manual Assignment

**Where:** Project → Manual Assignment · **Who:** Super Admin, Admin, Manager

**What it does:** Registers an existing NAS folder and assigns its images directly to an annotator, including paired JSON annotations.

**How to use it:**
1. Select a folder in NAS.
2. Add and scan the folder.
3. Select directory scope, annotator, and allocation count.
4. Assign the task and monitor it until READY.

![Select NAS folder](images/30_manual_assign_select_nas_modal.png)
![Folder ready](images/31_manual_assign_folder_ready.png)
![Create task](images/32_manual_assign_create_task_modal.png)
![Task created](images/33_manual_assign_task_created.png)

## 10. Assignments

**Where:** `/annotation/assignments`, `/annotation/assignments/new`, `/annotation/assignments/:assignmentId` · **Who:** Super Admin, Admin, Manager

**What it does:** Creates and controls annotation batches. Managers can pause, resume, cancel, inspect, accept, reject, dump, dispatch rework, and approve completion.

**How to use it:**
1. Open the assignments list or create a new assignment.
2. Monitor PREPARING, READY, IN_PROGRESS, and SUBMITTED_FOR_REVIEW statuses.
3. Inspect submitted images before making a completion decision.

![Assignments list](images/36_assignments_list.png)
![New assignment](images/38_assignments_new.png)
![Assignment detail](images/37_assignment_detail.png)

## 11. Review and Rework

**Where:** `/annotation/reviews` or Assignment Detail · **Who:** Super Admin, Admin, Manager

**What it does:** Lets managers verify submitted labels image by image. Rejected images return to the annotator with a comment; approved items remain in the completed batch.

**How to use it:**
1. Open Review Queue or the submitted assignment.
2. Inspect the image and annotation overlay.
3. Accept, reject with a comment, or dump unusable content.
4. Approve completion after all items are resolved.

![Review queue notification](images/98_review_queue_notification.png)
![Assignment inspector](images/99_assignment_image_inspector.png)
![Rejection comment](images/100_rejection_comment_dialog.png)

## 12. Versions and Export

**Where:** Project → Versions & Export · **Who:** Super Admin, Admin, Data Engineer

**What it does:** Creates immutable dataset versions and exports YOLO, COCO, or Pascal VOC archives.

**How to use it:**
1. Select **Freeze Version** and enter a tag.
2. Select **Export** on the version.
3. Choose the format and download the archive.

![Freeze version](images/40_project_freeze_version_modal.png)
![Versions](images/41_project_versions_list.png)

## 13. Reports and Analytics

**Where:** Sidebar → Reports & Analytics · **Who:** Super Admin, Admin, Manager

**What it does:** Filters productivity and project reports by date, project, and annotator. Reports can be downloaded as PDF, XLSX, or CSV.

![Reports](images/42_reports_analytics.png)

## 14. Activity

**Where:** Sidebar → Activity · **Who:** Super Admin, Admin, Manager

**What it does:** Provides audit events, NAS sync jobs, and worker health in three tabs.

**How to use it:**
1. Review the Audit tab for user actions.
2. Use Sync Jobs to monitor or retry failed operations.
3. Use Workers to check processing health.

![Audit](images/43_activity_audit.png)
![Sync jobs](images/44_activity_sync_jobs.png)
![Workers](images/45_activity_workers.png)

## 15. Dashboard

**Where:** Sidebar → Dashboard · **Who:** All authenticated users

**What it does:** Summarizes active projects, curated assets, annotation batches, review queue, project progress, annotator workload, submissions, and infrastructure status.

![Final dashboard](images/46_dashboard_final.png)

## Quick Reference

| I want to… | Go to… | Who can do it |
|---|---|---|
| Configure NAS or source credentials | Settings | Super Admin, Admin, Data Engineer |
| Create a project or run | Projects | Super Admin, Admin, Data Engineer |
| Assign existing NAS images | Manual Assignment | Super Admin, Admin, Manager |
| Review submitted annotations | Review or Assignment Detail | Super Admin, Admin, Manager |
| Freeze or export a dataset | Versions & Export | Super Admin, Admin, Data Engineer |
| View reports | Reports & Analytics | Super Admin, Admin, Manager |
| Monitor operations | Activity | Super Admin, Admin, Manager |
