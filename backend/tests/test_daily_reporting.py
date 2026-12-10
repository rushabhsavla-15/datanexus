"""PostgreSQL feature verification. Set REPORTING_TEST_DATABASE_URL to an empty migrated test DB."""

import csv
import os
from contextlib import nullcontext
from datetime import datetime, timedelta
from io import BytesIO, StringIO
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.annotation.routers import submissions
from app.annotation_activity.router import router as activity_router
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.reporting import tasks
from app.reporting.router import router
from app.reporting.service import reporting_zone, save_daily_report
from app.workers.sync_worker.transfer import upload_and_verify_annotations_batch


def execute(db, sql, **values):
    return db.execute(text(sql), values)


@pytest.mark.skipif(
    not os.getenv("REPORTING_TEST_DATABASE_URL"),
    reason="Requires isolated migrated PostgreSQL",
)
def test_reporting_workflow(tmp_path, monkeypatch):
    engine = create_engine(os.environ["REPORTING_TEST_DATABASE_URL"])
    with engine.connect() as connection:
        transaction = connection.begin()
        db = Session(bind=connection)
        app = FastAPI()
        app.include_router(router)
        app.include_router(activity_router)
        app.include_router(submissions.router, prefix="/api/v1/annotation")
        monkeypatch.setenv("CONTROLLER_CACHE_DIR", str(tmp_path / "controller"))
        monkeypatch.setattr(
            submissions, "_store_review_bucket_file", lambda *args: None
        )
        app.dependency_overrides[get_db] = lambda: db
        now = datetime.now(reporting_zone())
        today = now.date()
        yesterday = today - timedelta(days=1)
        suffix = uuid4().hex[:8]

        def user(role):
            name = f"{role.lower()}-{uuid4().hex[:8]}"
            uid = execute(
                db,
                """INSERT INTO annotation.users
                (username,password_hash,role,is_active,created_at,updated_at)
                VALUES (:name,'test',:role,true,now(),now()) RETURNING id""",
                name=name,
                role=role,
            ).scalar_one()
            return uid, {
                "Authorization": "Bearer " + create_access_token({"sub": name})
            }

        def project(name, owner, count):
            project_id = uuid4()
            execute(
                db,
                """INSERT INTO curation.projects (id,project_code,name,status,created_by)
                VALUES (:id,:code,:name,'ACTIVE',:owner)""",
                id=project_id,
                code=name + suffix,
                name=name,
                owner=owner,
            )
            dataset = execute(
                db,
                """INSERT INTO annotation.datasets
                (name,project_id,project_status,remote_name,remote_path,catalog_state,created_at,updated_at)
                VALUES (:name,:project,'ACTIVE','verification','verification','READY',now(),now()) RETURNING id""",
                name=name + suffix,
                project=project_id,
            ).scalar_one()
            files = (
                execute(
                    db,
                    """INSERT INTO annotation.dataset_files
                (dataset_id,normalized_path,basename,extension,category,size,catalog_version,file_state,created_at,updated_at)
                SELECT :dataset, n || '.jpg', n || '.jpg','.jpg','IMAGE',1,'v1','ELIGIBLE',now(),now()
                FROM generate_series(1,:count) AS n RETURNING id""",
                    dataset=dataset,
                    count=count,
                )
                .scalars()
                .all()
            )
            return project_id, dataset, files

        def assignment(dataset, annotator, files):
            aid = execute(
                db,
                """INSERT INTO annotation.assignments
                (dataset_id,directory_scope,scope_type,annotator_id,creator_id,requested_count,allocated_count,
                status,catalog_version,lease_generation,created_at,updated_at)
                VALUES (:dataset,'','RECURSIVE',:annotator,:admin,:count,:count,'READY','v1',1,now(),now()) RETURNING id""",
                dataset=dataset,
                annotator=annotator,
                admin=admin,
                count=len(files),
            ).scalar_one()
            for ordinal, file_id in enumerate(files, 1):
                execute(
                    db,
                    """INSERT INTO annotation.assignment_items
                    (assignment_id,file_id,ordinal,item_state,updated_at)
                    VALUES (:aid,:file,:ordinal,'PENDING',now())""",
                    aid=aid,
                    file=file_id,
                    ordinal=ordinal,
                )
            execute(
                db,
                """INSERT INTO annotation.active_image_claims
                (assignment_id,file_id,annotator_id,claim_generation,claimed_at)
                VALUES (:aid,:file,:annotator,1,now())""",
                aid=aid,
                file=files[0],
                annotator=annotator,
            )
            return aid

        def transition(aid, fid, *states):
            for state in states:
                execute(
                    db,
                    """UPDATE annotation.assignment_items SET item_state=:state, error=:reason, updated_at=now()
                    WHERE assignment_id=:aid AND file_id=:fid""",
                    state=state,
                    aid=aid,
                    fid=fid,
                    reason="Incorrect outline" if state == "REJECTED" else None,
                )

        admin, admin_headers = user("SUPER_ADMIN")
        owner, owner_headers = user("DATA_ENGINEER")
        alice, alice_headers = user("ANNOTATOR")
        bob, _ = user("ANNOTATOR")
        fire, dataset, images = project("Fire", owner, 6)
        road, dataset2, road_images = project("Road", admin, 2)
        a = assignment(dataset, alice, images[:5])
        b = assignment(dataset, bob, images[5:])
        c = assignment(dataset2, alice, road_images[:1])
        transition(a, images[0], "ANNOTATING")
        with TestClient(app) as workflow:
            response = workflow.post(
                "/api/v1/annotation/submissions/bulk",
                headers=alice_headers,
                json={
                    "assignment_id": a,
                    "ownership_generation": 1,
                    "items": [
                        {
                            "file_id": images[0],
                            "idempotency_key": "report-test-" + suffix,
                            "content_hash": "a" * 64,
                            "annotation_json": {"shapes": []},
                        }
                    ],
                },
            )
            assert response.status_code == 200, response.text
            assert response.json()["submitted_count"] == 1
            submission_id = execute(
                db,
                "SELECT id FROM annotation.annotation_submissions WHERE assignment_id=:aid",
                aid=a,
            ).scalar_one()
            assert upload_and_verify_annotations_batch(
                db, [submission_id], mock_base_dir=tmp_path / "nas"
            )
            item_id = execute(
                db,
                "SELECT id FROM annotation.assignment_items WHERE assignment_id=:aid AND file_id=:fid",
                aid=a,
                fid=images[0],
            ).scalar_one()
            response = workflow.post(
                f"/api/v1/annotation/submissions/reviews/{item_id}/decide",
                headers=admin_headers,
                json={"decision": "ACCEPT"},
            )
            assert response.status_code == 200, response.text
            assert response.json()["item_state"] == "VERIFIED_COMPLETE"
        transition(a, images[1], "UPLOAD_PENDING", "SUBMITTED")
        transition(a, images[2], "UPLOAD_PENDING", "SUBMITTED", "REJECTED")
        transition(
            a,
            images[3],
            "UPLOAD_PENDING",
            "SUBMITTED",
            "REJECTED",
            "UPLOAD_PENDING",
            "SUBMITTED",
            "VERIFIED_COMPLETE",
        )
        transition(
            a,
            images[4],
            "UPLOAD_PENDING",
            "SUBMITTED",
            "REJECTED",
            "UPLOAD_PENDING",
            "SUBMITTED",
            "REJECTED",
        )
        transition(b, images[5], "UPLOAD_PENDING", "SUBMITTED")
        transition(
            c,
            road_images[0],
            "ANNOTATING",
            "UPLOAD_PENDING",
            "SUBMITTED",
            "VERIFIED_COMPLETE",
        )
        execute(
            db,
            "UPDATE annotation.assignments SET lease_generation=2 WHERE id=:id",
            id=a,
        )
        execute(
            db,
            "UPDATE annotation.assignments SET status='COMPLETED' WHERE id=:id",
            id=c,
        )
        execute(
            db,
            """UPDATE annotation.audit_events SET created_at=created_at - interval '1 day'
            WHERE resource_type='REPORT_EVENT' AND resource_id=:id AND action IN ('ALLOCATED','CLAIMED','STARTED')""",
            id=str(c),
        )
        execute(
            db,
            "UPDATE annotation.assignments SET status='CANCELLED' WHERE id=:id",
            id=b,
        )
        execute(
            db,
            "DELETE FROM annotation.active_image_claims WHERE assignment_id=:id",
            id=b,
        )
        assignment(dataset, alice, images[5:])

        with TestClient(app) as client:

            def get(path, headers=admin_headers, **params):
                response = client.get(
                    "/api/v1/reports/" + path, headers=headers, params=params
                )
                assert response.status_code == 200, response.text
                return response.json()

            def activity_device(user_id):
                identifier = str(uuid4())
                secret = uuid4().hex
                execute(
                    db,
                    """INSERT INTO annotation.devices
                    (user_id, device_identifier, name, token_hash, is_active, created_at)
                    VALUES (:user, :identifier, 'Verification', :hash, true, now())""",
                    user=user_id,
                    identifier=identifier,
                    hash=hash_password(secret),
                )
                return identifier, secret

            def revision(
                user_id,
                device_id,
                assignment_id,
                project_id,
                file_id,
                version,
                recorded,
            ):
                return {
                    "event_id": str(uuid4()),
                    "event_type": "JSON_CREATED" if version == 1 else "JSON_MODIFIED",
                    "annotator_id": user_id,
                    "device_id": device_id,
                    "assignment_id": assignment_id,
                    "project_id": str(project_id),
                    "image_id": file_id,
                    "annotation_version": version,
                    "lease_generation": 2 if assignment_id == a else 1,
                    "file_checksum": f"{version:064x}",
                    "annotation_metadata": {
                        "shapes": [
                            {
                                "shape_type": "rectangle",
                                "points": [[0, 1], [8, 9]],
                                "label": "target",
                            }
                        ],
                        "flags": {},
                    },
                    "event_timestamp": recorded.isoformat(),
                }

            alice_device, alice_secret = activity_device(alice)
            bob_device, bob_secret = activity_device(bob)
            now_event = datetime.now(reporting_zone())
            first_edit = revision(alice, alice_device, a, fire, images[3], 1, now_event)
            second_edit = revision(
                alice, alice_device, a, fire, images[3], 2, now_event
            )
            third_edit = revision(alice, alice_device, a, fire, images[3], 3, now_event)
            # Preserve an offline edit from yesterday for the assignment that spans both dates.
            execute(
                db,
                "UPDATE annotation.assignments SET created_at=created_at - interval '1 day' WHERE id=:id",
                id=c,
            )
            offline_edit = revision(
                alice,
                alice_device,
                c,
                road,
                road_images[0],
                1,
                now_event - timedelta(days=1),
            )
            endpoint = "/api/v1/annotation-activity"

            def send(events, headers=alice_headers, secret=alice_secret):
                return client.post(
                    endpoint + "/sync",
                    headers={**headers, "X-Device-Token": secret},
                    json={"events": events},
                )

            assert send([first_edit], secret="invalid").status_code == 403
            assert send([first_edit], alice_headers, bob_secret).status_code == 403
            assert send([second_edit]).json()["results"][0]["reason"] == "version_gap"
            wrong = {**first_edit, "image_id": road_images[0]}
            assert (
                send([wrong]).json()["results"][0]["reason"]
                == "assignment_image_or_project_mismatch"
            )
            synced = send([third_edit, first_edit, second_edit, offline_edit])
            assert synced.status_code == 200, synced.text
            assert [row["status"] for row in synced.json()["results"]] == [
                "accepted"
            ] * 4
            assert send([first_edit]).json()["results"][0]["status"] == "duplicate"
            assert (
                send([{**first_edit, "file_checksum": "f" * 64}]).json()["results"][0][
                    "reason"
                ]
                == "event_id_conflict"
            )
            bob_assigned = assignment(dataset2, bob, road_images[1:])
            bob_edit = revision(
                bob,
                bob_device,
                bob_assigned,
                road,
                road_images[1],
                1,
                datetime.now(reporting_zone()),
            )
            assert (
                send(
                    [bob_edit],
                    {
                        "Authorization": "Bearer "
                        + create_access_token(
                            {
                                "sub": execute(
                                    db,
                                    "SELECT username FROM annotation.users WHERE id=:id",
                                    id=bob,
                                ).scalar_one()
                            }
                        )
                    },
                    bob_secret,
                ).json()["results"][0]["status"]
                == "accepted"
            )

            def activity_get(path="", headers=admin_headers, **params):
                response = client.get(endpoint + path, headers=headers, params=params)
                assert response.status_code == 200, response.text
                return response.json()

            assert len(activity_get("", alice_headers)["events"]) == 3
            assert len(activity_get("", owner_headers)["events"]) == 3
            timeline = activity_get(f"/images/{images[3]}")["events"]
            assert {event["event_type"] for event in timeline} >= {
                "JSON_CREATED",
                "JSON_MODIFIED",
                "REJECTED",
                "RESUBMITTED",
                "VALIDATED",
            }
            assert not activity_get(f"/images/{road_images[1]}", alice_headers)[
                "events"
            ]
            assert (
                len(
                    activity_get(
                        "", assignment_id=a, current_status="VERIFIED_COMPLETE"
                    )["events"]
                )
                == 3
            )
            first_page = activity_get("", limit=1)
            cursor = first_page["events"][0]
            assert first_page["has_more"]
            assert (
                cursor["id"]
                != activity_get(
                    "", before=cursor["received_at"], before_id=cursor["id"]
                )["events"][0]["id"]
            )
            filtered_activity = activity_get(
                "/summary", assignment_id=a, current_status="VERIFIED_COMPLETE"
            )
            assert (
                next(
                    row
                    for row in filtered_activity["activity"]
                    if row["level"] == "total"
                )["json_modifications"]
                == 2
            )
            assert (
                execute(
                    db, "SELECT count(*) FROM annotation.annotation_activity"
                ).scalar_one()
                == 5
            )

            result = get("overview")
            assert {row["name"] for row in get("filters")["projects"]} == {
                "Fire",
                "Road",
            }
            assert [
                row["id"] for row in get("filters", alice_headers)["annotators"]
            ] == [alice]
            assert [row["id"] for row in get("filters", owner_headers)["projects"]] == [
                str(fire)
            ]
            total = next(row for row in result["activity"] if row["level"] == "total")
            assert {
                key: total[key]
                for key in (
                    "allocated",
                    "submitted",
                    "validated",
                    "rejected",
                    "sent_for_rework",
                    "resubmitted",
                )
            } == {
                "allocated": 7,
                "submitted": 7,
                "validated": 3,
                "rejected": 3,
                "sent_for_rework": 2,
                "resubmitted": 2,
            }
            snapshot = next(row for row in result["snapshot"] if row["is_total"] == 1)
            assert {
                key: snapshot[key]
                for key in (
                    "eligible",
                    "pending_validation",
                    "pending_rework",
                    "unallocated",
                    "unfinished_allocated",
                )
            } == {
                "eligible": 8,
                "pending_validation": 1,
                "pending_rework": 2,
                "unallocated": 0,
                "unfinished_allocated": 2,
            }
            assert total["json_created"] == 2 and total["json_modified"] == 1
            assert total["images_worked_on"] == 2 and total["json_modifications"] == 2
            assert total["annotation_ready"] == 2
            prior = get("overview", first=yesterday, last=yesterday)
            assert (
                next(row for row in prior["activity"] if row["level"] == "total")[
                    "json_created"
                ]
                == 1
            )
            assert result["quality"]["repeatedly_rejected"] == 1
            assert (
                result["duration"]["completed"] == 1
                and result["duration"]["average_seconds"] >= 86400
            )
            assert (
                next(
                    row
                    for row in get("overview", first=yesterday, last=yesterday)[
                        "activity"
                    ]
                    if row["level"] == "total"
                )["allocated"]
                == 1
            )
            assert all(
                row["annotator_id"] in (None, alice)
                for row in get("overview", alice_headers)["activity"]
            )
            assert all(
                row["project_id"] in (None, str(fire))
                for row in get("overview", owner_headers)["activity"]
            )
            assert (
                client.get(
                    "/api/v1/reports/overview",
                    headers=alice_headers,
                    params={"annotator_id": bob},
                ).status_code
                == 403
            )
            assert (
                client.get(
                    "/api/v1/reports/overview",
                    headers=owner_headers,
                    params={"project_id": road},
                ).status_code
                == 403
            )
            assert (
                client.get("/api/v1/reports/history", headers=alice_headers).status_code
                == 403
            )
            assert client.get("/api/v1/reports/overview").status_code == 401

            save_daily_report(db, today)
            assert get(f"history/{today}")["scheduled"] is False
            monkeypatch.setattr(tasks, "SessionLocal", lambda: nullcontext(db))
            monkeypatch.setattr(get_settings(), "reporting_time", "00:00")
            tasks.schedule.apply(throw=True)
            saved = get(f"history/{today}")
            assert saved["scheduled"] is True
            transition(a, images[1], "VERIFIED_COMPLETE")
            tasks.schedule.apply(throw=True)
            assert get(f"history/{today}") == saved
            save_daily_report(db, today, regenerate=True)
            regenerated = get(f"history/{today}")
            assert regenerated["snapshot"] == saved["snapshot"]
            filtered = get(f"history/{today}", project_id=fire, annotator_id=alice)
            assert all(row["project_id"] == str(fire) for row in filtered["activity"])
            assert all(row["annotator_id"] == alice for row in filtered["decisions"])
            assert (
                next(row for row in regenerated["activity"] if row["level"] == "total")[
                    "validated"
                ]
                == 4
            )

            artifacts = os.getenv("REPORTING_TEST_ARTIFACTS")
            for kind in ("pdf", "xlsx", "csv"):
                response = client.get(
                    f"/api/v1/reports/history/{today}/download",
                    headers=admin_headers,
                    params={"format": kind},
                )
                assert response.status_code == 200, response.text
                if kind == "pdf":
                    assert response.content.startswith(b"%PDF-")
                elif kind == "xlsx":
                    workbook = load_workbook(BytesIO(response.content), read_only=True)
                    assert "Re-annotation History" in workbook.sheetnames
                    assert ("images_worked_on", 2) not in list(
                        workbook["Executive Summary"].values
                    )
                    assert ("validated", 4) in list(
                        workbook["Executive Summary"].values
                    )
                else:
                    records = list(
                        csv.DictReader(StringIO(response.content.decode("utf-8-sig")))
                    )
                    assert any(
                        row["metric"] == "validated" and row["value"] == "4"
                        for row in records
                    )
                if artifacts:
                    Path(artifacts, f"example-daily-report.{kind}").write_bytes(
                        response.content
                    )

        transaction.rollback()
