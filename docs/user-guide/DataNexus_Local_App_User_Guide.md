# DataNexus Local App and X-AnyLabeling User Guide

## 1. Introduction

The DataNexus Local App runs on an annotator workstation. It downloads assigned image batches, opens X-AnyLabeling, saves annotation checkpoints, submits checked images, and shows rejected items that require rework.

**Who:** `ANNOTATOR` users

**End-to-end flow:**

`Assignment → Download → Open X-AnyLabeling → Draw or Correct Labels → Passed → Submit → Review → Rework if Rejected`

## 2. Installation

**Where:** Sidebar → Team → Annotator Desktop Client in the Web App

**What it does:** Provides the DataNexus Annotator desktop package and setup instructions.

**How to use it:**
1. Download the DataNexus Annotator Client package.
2. Install or extract it on the annotator workstation.
3. Confirm the Local App can reach the DataNexus server and central NAS.

![Desktop App download](images/08_team_desktop_app.png)

## 3. Sign In

**Where:** Local App login window

**What it does:** Signs the annotator into the DataNexus platform and loads assignments for that account.

**How to use it:**
1. Enter the assigned annotator username and password.
2. Sign in.
3. Confirm the NAS status indicator and available queues.

![Local App login](images/83_desktop_login.png)

## 4. Assignment Queues

**Where:** Local App main workspace

**What it does:** Separates work into **Assignment** for new work and **Re-annotation task** for rejected images that need correction.

**How to use it:**
1. Review new batches in the Assignment queue.
2. Review rejected items in the Re-annotation task queue.
3. Select a READY batch before downloading.

![Local App assignment queues](images/84_desktop_queue.png)

## 5. Download an Assigned Batch

**Where:** Local App → Assigned Tasks

**What it does:** Downloads the assigned images and any existing JSON annotations to the local working folder.

**How to use it:**
1. Select the ready assignment.
2. Select **1. Download Assigned Images**.
3. Wait until the download progress reaches completion.

![Select and download assigned batch](images/95_local_app_download_assigned_batch.png)

**Good to know:** Keep the workstation connected while the bundle is downloading.

## 6. Download Complete

**Where:** Local App → download confirmation

**What it does:** Confirms that the images are available locally and offers to open X-AnyLabeling.

**How to use it:**
1. Review the available image count.
2. Select the option to open X-AnyLabeling.

![Download complete](images/96_local_app_download_complete.png)

## 7. Open X-AnyLabeling

**Where:** Local App → Open X-AnyLabeling

**What it does:** Opens the configured editor and loads the downloaded image folder.

**How to use it:**
1. Select **Open X-AnyLabeling**.
2. Wait for the image folder to load.
3. Choose an image from the editor file list.

![Open X-AnyLabeling](images/87_desktop_open.png)

## 8. Review and Correct Labels

**Where:** X-AnyLabeling editor

**What it does:** Opens each image with existing boxes, polygons, or masks. Annotators can create, move, resize, or remove labels according to the project classes.

**How to use it:**
1. Select the correct class.
2. Draw or adjust the annotation.
3. Save the image.
4. Mark the image as **Passed**.

![X-AnyLabeling existing annotations](images/97_xanylabeling_existing_annotations.png)

**Good to know:** Save every image before switching files. Use the Passed check only after the labels are complete.

## 9. Checkpoint and Submit

**Where:** Local App checkpoint controls

**What it does:** Records annotation progress with `Ctrl+Alt+K` and uploads checked images with **Submit Checked Images**.

**How to use it:**
1. Press `Ctrl+Alt+K` to checkpoint downloaded and checked work.
2. Select **Submit Checked Images**.
3. Wait for the upload confirmation.

![X-AnyLabeling editor](images/92_editor.png)
![Checkpoint and submit](images/93_checkpoint.png)

**Good to know:** Do not close the workstation session until submission completes.

## 10. Activity and Sync Status

**Where:** Local App → Activity

**What it does:** Shows workstation activity, downloaded batches, upload status, and local synchronization progress.

**How to use it:**
1. Open Activity after downloading or submitting.
2. Confirm there are no failed or pending transfers.

![Local App activity](images/89_desktop_activity.png)

## 11. Local NAS Status

**Where:** Local App status indicator

**What it does:** Shows whether the workstation has an available NAS connection.

**How to use it:**
1. Check the indicator before downloading or submitting.
2. If disconnected, resolve the NAS/network problem before continuing.

![Local App NAS status](images/91_desktop_nas.png)

## 12. Manager Review Notification

**Where:** Web review notification → Local App rework queue

**What it does:** When a manager rejects an image, it is placed in the annotator's Re-annotation task queue with the review instruction.

**How to use it:**
1. Look for the rejected item after submission.
2. Open the review notification or assignment if needed.
3. Read the reviewer comment before editing.

![Review queue notification](images/98_review_queue_notification.png)
![Rejection comment](images/100_rejection_comment_dialog.png)

## 13. Rework a Rejected Image

**Where:** Local App → Re-annotation task

**What it does:** Downloads rejected images for correction and resubmission.

**How to use it:**
1. Open the Re-annotation task queue.
2. Download the rejected item.
3. Open it in X-AnyLabeling.
4. Correct the label based on the manager comment.
5. Mark it Passed and submit it again.

![Re-annotation queue](images/101_local_app_reannotation_queue.png)
![Re-annotation X-AnyLabeling editor](images/102_reannotation_xanylabeling_editor.png)

## 14. Sequential Rework Example

1. Download the assigned batch. ![Step 1](images/95_local_app_download_assigned_batch.png)
2. Confirm the download and open X-AnyLabeling. ![Step 2](images/96_local_app_download_complete.png)
3. Correct existing annotations. ![Step 3](images/97_xanylabeling_existing_annotations.png)
4. The manager sees the item in the review notification. ![Step 4](images/98_review_queue_notification.png)
5. The manager inspects the submitted image. ![Step 5](images/99_assignment_image_inspector.png)
6. The manager rejects it with instructions. ![Step 6](images/100_rejection_comment_dialog.png)
7. The item appears in Re-annotation task. ![Step 7](images/101_local_app_reannotation_queue.png)
8. The annotator corrects and resubmits it. ![Step 8](images/102_reannotation_xanylabeling_editor.png)

## Quick Reference

| I want to… | Where to go |
|---|---|
| Sign in | Local App login |
| View new or rejected work | Assigned Tasks / Re-annotation task |
| Download an assignment | Download Assigned Images |
| Edit labels | Open X-AnyLabeling |
| Save progress | Ctrl+Alt+K |
| Submit labels | Submit Checked Images |
| Check upload activity | Activity |
| Check NAS connection | Local App status indicator |

## Not Captured

- Live desktop capture is not included for every interactive state; the available desktop screenshots are reproduced above.
- A disconnected NAS state was not captured because the test connection was connected.
