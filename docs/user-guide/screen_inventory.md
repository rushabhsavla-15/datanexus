# DataNexus Screen Inventory

Verified against `frontend/src/router.tsx`, `frontend/src/components/layout/Sidebar.tsx`, `frontend/src/pages/**`, `frontend/src/components/**`, and `local-app/`.

## 1. Web Application Screens

| # | Area | Screen / Tab / Dialog | Route / Trigger | Roles Allowed | Status |
|---|---|---|---|---|---|
| 1 | Auth | Login Page | `/login` | Public | Reachable |
| 2 | Global | Topbar (NAS Status Pill, Notification Bell, Theme Toggle, User Info) | All authenticated routes | All authenticated | Reachable |
| 3 | Global | Sidebar Navigation (Dashboard, Projects, Team, Activity, Reports & Analytics, Settings, New Project button) | All authenticated routes | All authenticated | Reachable |
| 4 | Global | 404 Not Found Page | `/nonexistent-route` (`*`) | All authenticated | Reachable |
| 5 | Dashboard | Platform Overview (KPI Cards, Active AI Projects, Manual Annotation Projects, Project Assignment Distribution, Annotator Workload, Submission Notifications, Infrastructure Status) | `/` | All authenticated | Reachable |
| 6 | Projects | Projects List (Cards, Edit Dialog, Delete Confirmation Dialog) | `/projects` | All authenticated | Reachable |
| 7 | Projects | New Project Wizard – Step 1: Project Information & Classes | `/projects/new` (Step 1) | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |
| 8 | Projects | New Project Wizard – Step 2: Annotation Task Type | `/projects/new` (Step 2) | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |
| 9 | Projects | New Project Wizard – Step 3: Storage Destination & NAS Explorer | `/projects/new` (Step 3) | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |
| 10 | Project Detail | Tab 1: Overview (Run stats, Curated goal, Class taxonomy, Recent jobs, Quick actions) | `/projects/:projectId?tab=overview` | All authenticated | Reachable |
| 11 | Project Detail | Tab 2: Sources (13 Source Cards: Open Images V7, Pascal VOC, Visual Genome, COCO, DAVIS, nuScenes, SUN RGB-D, Web Image Search, Kaggle, Roboflow Universe, YouTube Video Frames, NAS Network Share) | `/projects/:projectId?tab=sources` | All authenticated | Reachable |
| 12 | Project Detail | Tab 3: Runs (Collection runs table, Start/Pause, View Job, Send to Annotation) | `/projects/:projectId?tab=runs` | All authenticated | Reachable |
| 13 | Project Detail | Tab 4: AI Config (SAM 3.1 Auto-Annotation toggle, confidence threshold, NMS/IoU, device, run button) | `/projects/:projectId?tab=ai_processing` | All authenticated | Reachable |
| 14 | Project Detail | Tab 5: Review (Assignment batches, completion progress, Approve/Reject, View) | `/projects/:projectId?tab=annotation_review` | All authenticated | Reachable |
| 15 | Project Detail | Tab 6: Dataset Pool (Curated images gallery, filters, batch assignment modal, asset preview) | `/projects/:projectId?tab=dataset` | All authenticated | Reachable |
| 16 | Project Detail | Tab 6B: Manual Assignment (Select NAS folder modal, scan, directory-scoped assign modal, assignments table) | `/projects/:projectId?tab=manual_assignment` | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 17 | Project Detail | Tab 7: Versions & Export (Freeze Version modal, Dataset Versions table, Export YOLO/COCO/VOC modal) | `/projects/:projectId?tab=versions` | All authenticated | Reachable |
| 18 | Project Detail | Tab 8: Settings (Edit project name, description, NAS path, target count, delete project) | `/projects/:projectId?tab=settings` | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |
| 19 | Project Modals | Launch Collection Run Dialog (Keywords, max images, source toggles, advanced source configs) | Modal in `/projects/:projectId` | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |
| 20 | Collection Jobs | Jobs List | `/jobs` | All authenticated | Reachable |
| 21 | Collection Jobs | New Collection Job | `/jobs/new` | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |
| 22 | Collection Jobs | Job Detail (Live stage progress, source breakdown, counts, Send to Annotation) | `/jobs/:jobId` | All authenticated | Reachable |
| 23 | Collection Jobs | Job Assets Gallery (Accepted, Rejected/Relevance, Duplicate filters, Asset detail modal) | `/jobs/:jobId/assets` | All authenticated | Reachable |
| 24 | Annotation Datasets | Datasets List & Register Dialog | `/annotation/datasets` | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 25 | Annotation Datasets | Dataset Detail (Catalog state, directory tree, files table, Rescan) | `/annotation/datasets/:datasetId` | SUPER_ADMIN, ADMIN, MANAGER, ANNOTATOR | Reachable |
| 26 | Assignments | Assignments List | `/annotation/assignments` | All authenticated | Reachable |
| 27 | Assignments | New Assignment Form | `/annotation/assignments/new` | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 28 | Assignments | Assignment Detail (Metadata, Pause/Resume/Cancel, Approve/Deny completion, Image-wise Inspector modal with Accept/Reject/Dump & class-colored overlays, Send Back to Annotator) | `/annotation/assignments/:assignmentId` | All authenticated | Reachable |
| 29 | Manual Assignment | Standalone Manual Assignment Page (NAS folder picker, scan, assign) | `/manual-assignments` | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 30 | Review | Manager Review Queue (Submission review summary, Accept/Reject/Dump, Dispatch Rejected) | `/annotation/reviews` | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 31 | Team | Tab 1: Users (User list, Create User modal, Activate/Deactivate, Delete) | `/team` (Users tab) | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 32 | Team | Tab 2: Devices (Enrolled annotator devices, last seen, revoke) | `/team` (Devices tab) | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 33 | Team | Tab 3: Desktop App (Download DataNexus Annotator Client `.zip` & setup instructions) | `/team` (Desktop App tab) | All authenticated | Reachable |
| 34 | Activity | Tab 1: Audit Trail (Action log across projects, datasets, assignments, reviews) | `/activity` (Audit tab) | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 35 | Activity | Tab 2: Sync Jobs (Background NAS catalog/staging/upload jobs, Retry failed) | `/activity` (Sync Jobs tab) | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 36 | Activity | Tab 3: Workers (Celery & Sync Worker health/status) | `/activity` (Workers tab) | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 37 | Reports | Reports & Analytics (Date/project/annotator filters, Daily Report summary, PDF/XLSX/CSV export) | `/reports` | SUPER_ADMIN, ADMIN, MANAGER | Reachable |
| 38 | Settings | Tab 1: NAS Configuration (Protocol forms: SFTP, SMB/CIFS, WebDAV, FTP/FTPS, NFS, Mounted Path; Test Connection; File Explorer) | `/settings` (NAS tab) | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |
| 39 | Settings | Tab 2: Credentials (Encrypted API keys for Kaggle, Roboflow, YouTube, etc.) | `/settings` (Credentials tab) | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |
| 40 | Settings | Tab 3: Security (Platform security & format overview) | `/settings` (Security tab) | SUPER_ADMIN, ADMIN, DATA_ENGINEER | Reachable |

## 2. Local App (Annotator Desktop) & X-AnyLabeling Screens

| # | Area | Screen / Window | Source | Status |
|---|---|---|---|---|
| 41 | Local App | Login Window | `local-app/desktop_app.py` | Check DISPLAY / Headless |
| 42 | Local App | Main Workspace (Assignment & Re-annotation task queues, download progress, Open in X-AnyLabeling, Ctrl+Alt+K checkpoint, Submit Checked Images, Activity view, Settings, NAS status) | `local-app/desktop_app.py` + `annotator_agent/` | Check DISPLAY / Headless |
| 43 | X-AnyLabeling | X-AnyLabeling Editor (Image open, bounding boxes/labels drawn, Passed check) | External desktop GUI (`xanylabeling`) | Check DISPLAY / Headless |

## 2026-12-16 Local App and Rework Capture Sequence

| # | Screen | Captured File | Operation |
|---|---|---|---|
| 95 | Local App — download assigned batch | `95_local_app_download_assigned_batch.png` | Select assigned task and download 49 images. |
| 96 | Local App — download complete | `96_local_app_download_complete.png` | Confirm download and choose to open X-AnyLabeling. |
| 97 | X-AnyLabeling — existing annotations | `97_xanylabeling_existing_annotations.png` | Review or correct existing labels and mark images Passed. |
| 98 | Web — review queue notification | `98_review_queue_notification.png` | Open the submitted assignment review queue. |
| 99 | Web — assignment image inspector | `99_assignment_image_inspector.png` | Inspect submitted image and annotation overlays. |
| 100 | Web — rejection comment dialog | `100_rejection_comment_dialog.png` | Reject with a mandatory correction instruction. |
| 101 | Local App — re-annotation queue | `101_local_app_reannotation_queue.png` | Download the rejected image for correction. |
| 102 | X-AnyLabeling — re-annotation editor | `102_reannotation_xanylabeling_editor.png` | Correct the annotation and resubmit. |

## Final Capture Status

- Web application: captured from the running application at 1440×900, with 147 PNG assets currently available in `docs/user-guide/images/`.
- Local App / X-AnyLabeling: existing verified desktop screenshots are referenced; live capture is not possible because the server session has no active desktop display.
- Live SAM 3.1 review predictions: not captured in the demo project; the AI Config screen is captured and the live GPU state is recorded under Not Captured.
- Roboflow Universe: confirmed in source configuration code, but no dedicated source-card screenshot is available.
- Disconnected NAS state: not captured safely because the running test NAS is connected.

## Separate Documentation Outputs

- `DataNexus_Web_App_User_Guide.md` / PDF covers browser login, settings, team, projects, collection, curation, datasets, assignments, review, export, reports, activity, and dashboard.
- `DataNexus_Local_App_User_Guide.md` / PDF covers Local App installation, login, queues, download, X-AnyLabeling, checkpoint/submission, activity, NAS status, rejection, and rework.
- The original `DataNexus_User_Guide.md` remains the combined reference guide.
