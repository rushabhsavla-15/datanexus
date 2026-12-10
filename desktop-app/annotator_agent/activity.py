"""Durable desktop filesystem observations and an acknowledged delivery outbox."""

import hashlib
import json
import sqlite3
import uuid
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

MAX_ANNOTATION_BYTES = 8 * 1024 * 1024
MAX_METADATA_BYTES = 40 * 1024


class ActivityOutbox:
    def __init__(self, path: Path):
        self.path = path
        self._observed_stats = {}
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS activity_files (
                    account TEXT NOT NULL, assignment INTEGER NOT NULL, generation INTEGER NOT NULL,
                    image INTEGER NOT NULL, annotator INTEGER NOT NULL, project TEXT, sidecar TEXT NOT NULL,
                    checksum TEXT, version INTEGER NOT NULL, event_at TEXT,
                    PRIMARY KEY(account, assignment, generation, image)
                );
                CREATE TABLE IF NOT EXISTS activity_workspace (account TEXT PRIMARY KEY, assignment INTEGER NOT NULL,
                    generation INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS activity_outbox (event_id TEXT PRIMARY KEY, account TEXT NOT NULL,
                    payload TEXT NOT NULL, error TEXT);
                CREATE INDEX IF NOT EXISTS activity_pending ON activity_outbox (account, error);
            """)

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def read_sidecar(root, relative):
        path = (root / relative).resolve()
        if not path.is_relative_to(root.resolve()):
            return None
        try:
            before = path.stat()
            if before.st_size > MAX_ANNOTATION_BYTES:
                return None
            data = path.read_bytes()
            after = path.stat()
            if (before.st_mtime_ns, before.st_size) != (
                after.st_mtime_ns,
                after.st_size,
            ):
                return None
            parsed = json.loads(data)
        except (OSError, UnicodeError, ValueError, RecursionError):
            return None
        if not isinstance(parsed, dict):
            return None
        metadata = {key: parsed[key] for key in ("shapes", "flags") if key in parsed}
        try:
            if (
                len(json.dumps(metadata, ensure_ascii=True, allow_nan=False))
                > MAX_METADATA_BYTES
            ):
                metadata = {}
        except (ValueError, RecursionError):
            metadata = {}
        return hashlib.sha256(data).hexdigest(), metadata

    def register_download(self, account, manifest, root, downloaded_paths):
        self._observed_stats.clear()
        if not manifest.get("annotator_id"):
            return
        assignment, generation = manifest["assignment_id"], manifest["lease_generation"]
        path_counts = Counter(downloaded_paths.values())
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM activity_workspace WHERE account <> ?", (account,))
            db.execute(
                "INSERT OR REPLACE INTO activity_workspace VALUES (?, ?, ?)",
                (account, assignment, generation),
            )
            for item in manifest["items"]:
                relative = downloaded_paths.get(item["file_id"])
                if relative is None or path_counts[relative] != 1:
                    continue
                sidecar = Path(relative).with_suffix(".json").as_posix()
                observed = self.read_sidecar(root, sidecar)
                db.execute(
                    """
                    INSERT INTO activity_files VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, NULL)
                    ON CONFLICT(account, assignment, generation, image)
                    DO UPDATE SET sidecar=excluded.sidecar, checksum=excluded.checksum
                """,
                    (
                        account,
                        assignment,
                        generation,
                        item["file_id"],
                        manifest["annotator_id"],
                        manifest.get("project_id"),
                        sidecar,
                        observed[0] if observed else None,
                    ),
                )

    def refresh_lease(self, account, manifest, root):
        """Carry the baseline forward for known files returned for corrections."""
        assignment = manifest["assignment_id"]
        generation = manifest["lease_generation"]
        with closing(self.connect()) as db, db:
            workspace = db.execute(
                "SELECT assignment, generation FROM activity_workspace WHERE account=?",
                (account,),
            ).fetchone()
            if (
                not workspace
                or workspace["assignment"] != assignment
                or workspace["generation"] >= generation
            ):
                return
            previous = {
                row["image"]: row
                for row in db.execute(
                    "SELECT * FROM activity_files WHERE account=? AND assignment=? AND generation=?",
                    (account, assignment, workspace["generation"]),
                )
            }
            paths = {
                item["file_id"]: previous[item["file_id"]]["sidecar"]
                for item in manifest["items"]
                if item["file_id"] in previous
                and item.get("rejection_reason")
                and item.get("item_state") in ("REJECTED", "ANNOTATING")
                and previous[item["file_id"]]["annotator"]
                == manifest.get("annotator_id")
            }
        if paths:
            self.register_download(account, manifest, root, paths)

    def observe(self, account, root, device_id):
        with closing(self.connect()) as db, db:
            files = db.execute(
                """
                SELECT f.* FROM activity_files f JOIN activity_workspace w
                ON f.account=w.account AND f.assignment=w.assignment AND f.generation=w.generation
                WHERE f.account=?
            """,
                (account,),
            ).fetchall()
            for row in files:
                try:
                    stat = (root / row["sidecar"]).stat()
                except OSError:
                    continue
                identity = (
                    stat.st_ino,
                    stat.st_mtime_ns,
                    stat.st_ctime_ns,
                    stat.st_size,
                )
                cache_key = (
                    account,
                    row["assignment"],
                    row["generation"],
                    row["image"],
                )
                if self._observed_stats.get(cache_key) == identity:
                    continue
                observation = self.read_sidecar(root, row["sidecar"])
                if observation and observation[0] == row["checksum"]:
                    self._observed_stats[cache_key] = identity
                if not observation or observation[0] == row["checksum"]:
                    continue
                checksum, metadata = observation
                event_at = max(
                    datetime.now(timezone.utc).isoformat(), row["event_at"] or ""
                )
                event_id = str(uuid.uuid4())
                event = dict(
                    event_id=event_id,
                    event_type="JSON_MODIFIED"
                    if row["checksum"] or row["version"]
                    else "JSON_CREATED",
                    annotator_id=row["annotator"],
                    device_id=device_id,
                    project_id=row["project"],
                    assignment_id=row["assignment"],
                    image_id=row["image"],
                    lease_generation=row["generation"],
                    annotation_version=row["version"] + 1,
                    file_checksum=checksum,
                    annotation_metadata=metadata,
                    event_timestamp=event_at,
                )
                db.execute(
                    "INSERT INTO activity_outbox VALUES (?, ?, ?, NULL)",
                    (event_id, account, json.dumps(event)),
                )
                db.execute(
                    """
                    UPDATE activity_files SET checksum=?, version=?, event_at=?
                    WHERE account=? AND assignment=? AND generation=? AND image=?
                """,
                    (
                        checksum,
                        event["annotation_version"],
                        event_at,
                        account,
                        row["assignment"],
                        row["generation"],
                        row["image"],
                    ),
                )

    def pending(self, account):
        with closing(self.connect()) as db:
            batch = []
            size = 0
            for row in db.execute(
                """
                SELECT payload FROM activity_outbox WHERE account=? AND error IS NULL ORDER BY rowid LIMIT 50
            """,
                (account,),
            ):
                size += len(row["payload"])
                if size > 400 * 1024:
                    break
                batch.append(json.loads(row["payload"]))
            return batch

    def acknowledge(self, account, results):
        with closing(self.connect()) as db, db:
            for result in results:
                key = (account, result["event_id"])
                if result["status"] in ("accepted", "duplicate"):
                    db.execute(
                        "DELETE FROM activity_outbox WHERE account=? AND event_id=?",
                        key,
                    )
                elif result.get("reason") != "version_gap":
                    db.execute(
                        "UPDATE activity_outbox SET error=? WHERE account=? AND event_id=?",
                        (result.get("reason") or "rejected", *key),
                    )

    def detach(self, account):
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM activity_workspace WHERE account=?", (account,))
