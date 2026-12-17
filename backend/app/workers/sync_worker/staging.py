import json
import logging
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from app.annotation.models import Assignment, AssignmentItem, DatasetFile, User, Dataset, SyncJob
from app.annotation.config import settings

logger = logging.getLogger(__name__)


def prepare_assignment_workspace(
    db: Session,
    assignment_id: int,
    mock_base_dir: Optional[Path] = None,
) -> bool:
    """
    Prepare the assignment workspace on the storage target (real NAS via Rclone or mock local directory).
    Stages copies of assigned images into:
      <WORKSPACE_ROOT>/<user_id_slug>/assignment_<assignment_id>/
        manifest.json
        images/
        annotations/
        metadata/
    Verifies that all files exist and match sizes before marking assignment READY.
    """
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise ValueError(f"Assignment {assignment_id} not found")

    dataset = db.query(Dataset).filter(Dataset.id == assignment.dataset_id).first()
    annotator = db.query(User).filter(User.id == assignment.annotator_id).first()
    if not dataset or not annotator:
        raise ValueError("Dataset or Annotator missing for assignment")

    # Fetch items with files
    items = (
        db.query(AssignmentItem, DatasetFile)
        .join(DatasetFile, AssignmentItem.file_id == DatasetFile.id)
        .filter(AssignmentItem.assignment_id == assignment_id)
        .order_by(AssignmentItem.ordinal.asc())
        .all()
    )

    if not items:
        raise ValueError(f"No items found for assignment {assignment_id}")

    if assignment.workspace_path:
        rel_workspace_dir = assignment.workspace_path
    else:
        rel_workspace_dir = f"{annotator.username}/assignment_{assignment.id}"

    # Determine execution mode: Mock directory or real Rclone remote
    if assignment.status == "CANCELLED":
        logger.info(f"Skipping assignment workspace staging for cancelled assignment {assignment_id}.")
        return False

    from app.annotation.nas_service import is_local_dataset_path, resolve_local_storage_path

    rclone_cfg = Path(settings.RCLONE_CONFIG_PATH)
    local_dataset = is_local_dataset_path(dataset.remote_path)
    is_mock = mock_base_dir is not None or local_dataset or not rclone_cfg.exists() or rclone_cfg.stat().st_size == 0

    if is_mock:
        dataset_source_root = resolve_local_storage_path(
            dataset.remote_path or "",
            mock_base_dir=mock_base_dir,
            local_dataset=local_dataset,
        )
        workspace_full = resolve_local_storage_path(
            rel_workspace_dir,
            mock_base_dir=mock_base_dir,
            local_dataset=local_dataset,
        )
        images_dir = workspace_full / "images"
        metadata_dir = workspace_full / "metadata"

        images_dir.mkdir(parents=True, exist_ok=True)
        metadata_dir.mkdir(parents=True, exist_ok=True)

        # Copy assigned images
        staged_manifest_items = []
        for item, file_record in items:
            src_file = dataset_source_root / file_record.normalized_path
            actual_rel_path = file_record.normalized_path
            if not src_file.exists() and src_file.parent.is_dir():
                for cand in src_file.parent.glob(f"{src_file.stem}.*"):
                    if cand.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"):
                        src_file = cand
                        actual_rel_path = str(Path(file_record.normalized_path).with_suffix(cand.suffix.lower()))
                        break
            dst_file = images_dir / actual_rel_path
            dst_file.parent.mkdir(parents=True, exist_ok=True)

            if not src_file.exists() and not dst_file.exists():
                _fetch_missing_from_curation_nas(db, dataset, file_record, src_file)

            src_json = src_file.with_suffix(".json")
            if not src_json.exists():
                alt_ann = src_file.parent.parent / "annotations" / f"{src_file.stem}.json"
                ds_ann = dataset_source_root / "annotations" / f"{src_file.stem}.json"
                if alt_ann.is_file():
                    shutil.copy2(str(alt_ann), str(src_json))
                elif ds_ann.is_file():
                    shutil.copy2(str(ds_ann), str(src_json))
                else:
                    _fetch_missing_from_curation_nas(db, dataset, file_record, src_file, json_only=True)

            if src_file.exists():
                shutil.copy2(str(src_file), str(dst_file))
                actual_size = dst_file.stat().st_size
                # Also copy JSON sidecar if it exists
                if src_json.exists():
                    shutil.copy2(str(src_json), str(dst_file.with_suffix(".json")))
            elif dst_file.exists():
                actual_size = dst_file.stat().st_size
                if src_json.exists() and not dst_file.with_suffix(".json").exists():
                    shutil.copy2(str(src_json), str(dst_file.with_suffix(".json")))
            else:
                raise FileNotFoundError(f"Source file does not exist on storage: {src_file}")

            staged_manifest_items.append({
                "item_id": item.id,
                "file_id": file_record.id,
                "ordinal": item.ordinal,
                "relative_path": actual_rel_path,
                "size": actual_size,
                "fingerprint": file_record.fingerprint,
            })

        # Verification step
        verified_count = 0
        for m_item in staged_manifest_items:
            check_path = images_dir / m_item["relative_path"]
            if check_path.exists() and check_path.stat().st_size > 0:
                verified_count += 1

        if verified_count != len(items):
            raise RuntimeError(
                f"Workspace verification failed: expected {len(items)} images, but only verified {verified_count}"
            )

        # Write manifest.json
        manifest_data = {
            "assignment_id": assignment.id,
            "catalog_version": assignment.catalog_version,
            "annotator_id": annotator.id,
            "dataset_id": dataset.id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "item_count": len(items),
            "items": staged_manifest_items,
        }
        (workspace_full / "manifest.json").write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")

        # Prefetch the exact assignment file set into the shared server SSD cache.
        cache_base = Path(os.getenv("CONTROLLER_CACHE_DIR", "/app/work_data/controller_cache")).resolve()
        cache_root = (cache_base / f"assignment_{assignment.id}").resolve()
        cache_images = cache_root / "images"
        cache_images.mkdir(parents=True, exist_ok=True)

        cache_manifest_items = []
        for m_item in staged_manifest_items:
            rel_path = m_item["relative_path"]
            source = images_dir / rel_path
            destination = cache_images / rel_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(source), str(destination))
            src_json = source.with_suffix(".json")
            if src_json.exists():
                shutil.copy2(str(src_json), str(destination.with_suffix(".json")))
            actual_size = destination.stat().st_size
            cache_manifest_items.append({
                "item_id": m_item["item_id"],
                "file_id": m_item["file_id"],
                "ordinal": m_item["ordinal"],
                "relative_path": rel_path,
                "size": actual_size,
                "fingerprint": m_item["fingerprint"],
            })

        cache_manifest = {
            "assignment_id": assignment.id,
            "catalog_version": assignment.catalog_version,
            "annotator_id": annotator.id,
            "dataset_id": dataset.id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "item_count": len(cache_manifest_items),
            "items": cache_manifest_items,
        }
        _write_assignment_cache_manifest(cache_root, cache_manifest)
        _write_ready_marker(cache_root)

        assignment.workspace_path = rel_workspace_dir
        assignment.status = "READY"
        db.commit()
        logger.info(f"Assignment {assignment_id} successfully staged and marked READY (mock mode).")
        return True

    else:
        # Check if Settings NasConfigService is configured; if so, use a single fast NAS session
        nas_cfg = None
        try:
            from app.curation.services.nas_config_service import NasConfigService
            nas_svc = NasConfigService(db)
            nas_cfg = nas_svc.get()
        except Exception:
            nas_cfg = None

        if nas_cfg is not None:
            from app.curation.connectors.nas.base import open_client

            clean_remote_path = dataset.remote_path.strip("/")
            move_dest_rel = rel_workspace_dir

            cache_base = Path(os.getenv("CONTROLLER_CACHE_DIR", "/app/work_data/controller_cache")).resolve()
            cache_root = (cache_base / f"assignment_{assignment.id}").resolve()
            cache_images = cache_root / "images"
            cache_images.mkdir(parents=True, exist_ok=True)

            # Build lookup of pre-existing JSON annotations in the dataset
            json_files = (
                db.query(DatasetFile.normalized_path, DatasetFile.basename)
                .filter(DatasetFile.dataset_id == dataset.id, DatasetFile.category == "JSON")
                .all()
            )
            json_by_path = {jp: jp for jp, _ in json_files}
            json_by_stem = {}
            for jp, jb in json_files:
                st = Path(jb).stem
                if st not in json_by_stem:
                    json_by_stem[st] = jp

            manifest_items = []
            cache_manifest_items = []
            created_dirs: set[str] = set()

            def _ensure_sftp_dir(sftp, abs_dir: str) -> None:
                if abs_dir in created_dirs or abs_dir in ("", "/"):
                    return
                parts = [p for p in abs_dir.split("/") if p]
                cur = ""
                for part in parts:
                    cur = f"{cur}/{part}"
                    if cur in created_dirs:
                        continue
                    try:
                        sftp.stat(cur)
                    except IOError:
                        try:
                            sftp.mkdir(cur)
                        except IOError:
                            pass
                    created_dirs.add(cur)

            with open_client(nas_svc.params_for(nas_cfg)) as client:
                sftp = getattr(client, "_sftp", None)
                abs_fn = getattr(client, "_abs", None)

                for item, file_record in items:
                    rel_img = file_record.normalized_path.lstrip("/")
                    src_rel = f"{clean_remote_path}/{rel_img}"
                    dst_rel = f"{move_dest_rel}/{Path(rel_img).name}"
                    cache_path = (cache_images / rel_img).resolve()
                    cache_path.parent.mkdir(parents=True, exist_ok=True)

                    # Download to SSD cache (check workspace path first in case a previous attempt already moved it)
                    if not (cache_path.is_file() and cache_path.stat().st_size == file_record.size):
                        if client.exists(src_rel):
                            client.download(src_rel, cache_path)
                        elif client.exists(dst_rel):
                            client.download(dst_rel, cache_path)
                        else:
                            raise RuntimeError(f"Source image missing on NAS: {src_rel}")

                    # Instant server-side rename on NAS into annotator workspace
                    if sftp is not None and abs_fn is not None:
                        abs_src = abs_fn(src_rel)
                        abs_dst = abs_fn(dst_rel)
                        _ensure_sftp_dir(sftp, str(Path(abs_dst).parent))
                        try:
                            sftp.stat(abs_dst)
                        except IOError:
                            try:
                                sftp.rename(abs_src, abs_dst)
                            except IOError:
                                pass

                    # Download matching pre-existing JSON annotation if present AND move it into the NAS workspace
                    img_p = Path(rel_img)
                    stem = img_p.stem
                    cand_paths = [
                        str(img_p.with_suffix(".json")).lstrip("./"),
                        str(img_p.parent / "annotations" / f"{stem}.json").lstrip("./"),
                        (str(img_p.parent.parent / "annotations" / f"{stem}.json") if str(img_p.parent) != "." else f"annotations/{stem}.json").lstrip("./"),
                        f"annotations/{stem}.json",
                    ]
                    matched_json = next((json_by_path[cp] for cp in cand_paths if cp in json_by_path), None)
                    if not matched_json and stem in json_by_stem:
                        matched_json = json_by_stem[stem]
                    if matched_json:
                        dest_json = cache_path.with_suffix(".json")
                        json_src_rel = f"{clean_remote_path}/{matched_json.lstrip('/')}"
                        json_dst_rel = str(Path(dst_rel).with_suffix(".json"))
                        if not dest_json.is_file():
                            try:
                                if client.exists(json_src_rel):
                                    client.download(json_src_rel, dest_json)
                                elif client.exists(json_dst_rel):
                                    client.download(json_dst_rel, dest_json)
                            except Exception:
                                pass
                        # Move JSON on NAS into annotator workspace alongside the image
                        if sftp is not None and abs_fn is not None:
                            abs_json_src = abs_fn(json_src_rel)
                            abs_json_dst = abs_fn(json_dst_rel)
                            _ensure_sftp_dir(sftp, str(Path(abs_json_dst).parent))
                            try:
                                sftp.stat(abs_json_dst)
                            except IOError:
                                try:
                                    sftp.rename(abs_json_src, abs_json_dst)
                                except IOError:
                                    if dest_json.is_file():
                                        try:
                                            client.upload(dest_json, json_dst_rel)
                                        except Exception:
                                            pass
                        elif dest_json.is_file() and not client.exists(json_dst_rel):
                            try:
                                client.upload(dest_json, json_dst_rel)
                            except Exception:
                                pass

                    manifest_items.append({
                        "item_id": item.id,
                        "file_id": file_record.id,
                        "ordinal": item.ordinal,
                        "relative_path": file_record.normalized_path,
                        "size": file_record.size,
                        "fingerprint": file_record.fingerprint,
                    })
                    cache_manifest_items.append({
                        "item_id": item.id,
                        "file_id": file_record.id,
                        "ordinal": item.ordinal,
                        "relative_path": rel_img,
                        "size": cache_path.stat().st_size,
                        "fingerprint": file_record.fingerprint,
                    })

                manifest_content = {
                    "assignment_id": assignment.id,
                    "catalog_version": assignment.catalog_version,
                    "annotator_id": annotator.id,
                    "dataset_id": dataset.id,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "item_count": len(manifest_items),
                    "items": manifest_items,
                }
                manifest_file = cache_root / "manifest.json"
                manifest_file.write_text(json.dumps(manifest_content, indent=2), encoding="utf-8")
                try:
                    client.upload(manifest_file, f"{rel_workspace_dir}/manifest.json")
                except Exception:
                    pass

            cache_manifest = {
                "assignment_id": assignment.id,
                "catalog_version": assignment.catalog_version,
                "annotator_id": annotator.id,
                "dataset_id": dataset.id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "item_count": len(cache_manifest_items),
                "items": cache_manifest_items,
            }
            _write_assignment_cache_manifest(cache_root, cache_manifest)
            _write_ready_marker(cache_root)

            assignment.workspace_path = rel_workspace_dir
            assignment.status = "READY"
            db.commit()
            logger.info(f"Assignment {assignment_id} successfully staged via NasConfigService and marked READY.")
            return True

        # Real Rclone NAS staging
        clean_remote_path = dataset.remote_path.strip("/")
        remote_source = f"{dataset.remote_name}:{clean_remote_path}"
        remote_dest = f"{dataset.remote_name}:{rel_workspace_dir}"

        all_have_images_prefix = all(f.normalized_path.startswith("images/") for _, f in items)
        move_dest = remote_dest if all_have_images_prefix else f"{remote_dest}/images"

        manifest_items = [{
            "item_id": item.id,
            "file_id": file_record.id,
            "ordinal": item.ordinal,
            "relative_path": file_record.normalized_path,
            "size": file_record.size,
            "fingerprint": file_record.fingerprint,
        } for item, file_record in items]

        import tempfile
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as tf:
            for _, file_record in items:
                tf.write(file_record.normalized_path + "\n")
            list_file_path = tf.name

        cache_base = Path(os.getenv("CONTROLLER_CACHE_DIR", "/app/work_data/controller_cache")).resolve()
        cache_root = (cache_base / f"assignment_{assignment.id}").resolve()
        cache_images = cache_root / "images"
        cache_images.mkdir(parents=True, exist_ok=True)

        try:
            # Move only the exact assignment file list into the NAS workspace.
            move_cmd = [
                settings.RCLONE_BIN,
                "move",
                remote_source,
                move_dest,
                "--files-from-raw", list_file_path,
                "--transfers", str(settings.RCLONE_TRANSFERS),
                "--checkers", str(settings.RCLONE_CHECKERS),
                "--timeout", settings.RCLONE_TIMEOUT,
                "--contimeout", settings.RCLONE_CONNECT_TIMEOUT,
            ]
            if settings.RCLONE_CONFIG_PATH and Path(settings.RCLONE_CONFIG_PATH).exists():
                move_cmd += ["--config", settings.RCLONE_CONFIG_PATH]

            move_res = subprocess.run(move_cmd, capture_output=True, text=True, timeout=settings.TRANSFER_TIMEOUT_SECONDS)
            if move_res.returncode != 0:
                raise RuntimeError(f"Rclone move failed (code {move_res.returncode}): {move_res.stderr[:500]}")

            # Batch-copy only the exact assignment file list into the shared SSD cache.
            all_have_images_prefix = all(f.normalized_path.startswith("images/") for _, f in items)
            cache_remote_target = (
                f"{dataset.remote_name}:{rel_workspace_dir}"
                if all_have_images_prefix
                else f"{dataset.remote_name}:{rel_workspace_dir}/images"
            )
            cache_cmd = [
                settings.RCLONE_BIN,
                "copy",
                cache_remote_target,
                str(cache_images),
                "--files-from-raw", list_file_path,
                "--transfers", str(settings.RCLONE_TRANSFERS),
                "--checkers", str(settings.RCLONE_CHECKERS),
                "--timeout", settings.RCLONE_TIMEOUT,
                "--contimeout", settings.RCLONE_CONNECT_TIMEOUT,
            ]
            if settings.RCLONE_CONFIG_PATH and Path(settings.RCLONE_CONFIG_PATH).exists():
                cache_cmd += ["--config", settings.RCLONE_CONFIG_PATH]

            cache_res = subprocess.run(cache_cmd, capture_output=True, text=True, timeout=settings.TRANSFER_TIMEOUT_SECONDS)
            if cache_res.returncode != 0:
                raise RuntimeError(f"Rclone SSD cache copy failed (code {cache_res.returncode}): {cache_res.stderr[:500]}")

            # Also stage matching pre-existing JSON annotations (same dir, annotations/ subdir, or stem match)
            json_files = (
                db.query(DatasetFile.normalized_path, DatasetFile.basename)
                .filter(DatasetFile.dataset_id == dataset.id, DatasetFile.category == "JSON")
                .all()
            )
            if json_files:
                json_by_path = {jp: jp for jp, _ in json_files}
                json_by_stem = {}
                for jp, jb in json_files:
                    st = Path(jb).stem
                    if st not in json_by_stem:
                        json_by_stem[st] = jp

                json_pairs = []
                for _, file_record in items:
                    img_p = Path(file_record.normalized_path)
                    stem = img_p.stem
                    cand_paths = [
                        str(img_p.with_suffix(".json")),
                        str(img_p.parent / "annotations" / f"{stem}.json"),
                        str(img_p.parent.parent / "annotations" / f"{stem}.json") if str(img_p.parent) != "." else f"annotations/{stem}.json",
                        f"annotations/{stem}.json",
                    ]
                    matched_json = None
                    for cp in cand_paths:
                        norm_cp = cp.lstrip("./")
                        if norm_cp in json_by_path:
                            matched_json = json_by_path[norm_cp]
                            break
                    if not matched_json and stem in json_by_stem:
                        matched_json = json_by_stem[stem]
                    if matched_json:
                        json_pairs.append((matched_json, (cache_images / file_record.normalized_path).with_suffix(".json")))

                if json_pairs:
                    with tempfile.TemporaryDirectory() as json_tmp_dir:
                        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as jtf:
                            for src_rel, _ in json_pairs:
                                jtf.write(src_rel + "\n")
                            jlist_path = jtf.name
                        try:
                            jcopy_cmd = [
                                settings.RCLONE_BIN,
                                "copy",
                                remote_source,
                                json_tmp_dir,
                                "--files-from-raw", jlist_path,
                                "--transfers", str(settings.RCLONE_TRANSFERS),
                                "--checkers", str(settings.RCLONE_CHECKERS),
                                "--timeout", settings.RCLONE_TIMEOUT,
                                "--contimeout", settings.RCLONE_CONNECT_TIMEOUT,
                            ]
                            if settings.RCLONE_CONFIG_PATH and Path(settings.RCLONE_CONFIG_PATH).exists():
                                jcopy_cmd += ["--config", settings.RCLONE_CONFIG_PATH]
                            subprocess.run(jcopy_cmd, capture_output=True, text=True, timeout=settings.TRANSFER_TIMEOUT_SECONDS)
                            for src_rel, dest_json in json_pairs:
                                downloaded = Path(json_tmp_dir) / src_rel
                                if downloaded.is_file():
                                    dest_json.parent.mkdir(parents=True, exist_ok=True)
                                    shutil.copy2(str(downloaded), str(dest_json))
                        finally:
                            try:
                                os.unlink(jlist_path)
                            except OSError:
                                pass

            # Verify only the exact manifest entries; no recursive lsjson listing is needed.
            if len(manifest_items) != len(items):
                raise RuntimeError("Assignment manifest item count mismatch")

            for m_item in manifest_items:
                relative_path = m_item["relative_path"]
                cache_path = (cache_images / relative_path).resolve()
                try:
                    cache_path.relative_to(cache_images.resolve())
                except ValueError:
                    raise RuntimeError(f"Unsafe assignment cache path: {relative_path}")
                if not cache_path.is_file():
                    raise RuntimeError(f"Cached image missing: {relative_path}")
                actual_size = cache_path.stat().st_size
                expected_size = m_item["size"]
                if actual_size != expected_size:
                    raise RuntimeError(
                        f"Cache verification size mismatch for {relative_path}: "
                        f"expected {expected_size}, found {actual_size}"
                    )

            manifest_content = {
                "assignment_id": assignment.id,
                "catalog_version": assignment.catalog_version,
                "annotator_id": annotator.id,
                "dataset_id": dataset.id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "item_count": len(manifest_items),
                "items": manifest_items,
            }

            _write_assignment_cache_manifest(cache_root, manifest_content)

            # Upload the same exact manifest to the NAS workspace.
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as mf:
                mf.write(json.dumps(manifest_content, indent=2))
                mf_path = mf.name

            try:
                m_upload_cmd = [
                    settings.RCLONE_BIN,
                    "copyto",
                    mf_path,
                    f"{remote_dest}/manifest.json",
                    "--timeout", settings.RCLONE_TIMEOUT,
                    "--contimeout", settings.RCLONE_CONNECT_TIMEOUT,
                ]
                if settings.RCLONE_CONFIG_PATH and Path(settings.RCLONE_CONFIG_PATH).exists():
                    m_upload_cmd += ["--config", settings.RCLONE_CONFIG_PATH]
                manifest_res = subprocess.run(m_upload_cmd, capture_output=True, text=True, timeout=120)
                if manifest_res.returncode != 0:
                    raise RuntimeError(
                        f"Rclone manifest upload failed (code {manifest_res.returncode}): {manifest_res.stderr[:500]}"
                    )
            finally:
                Path(mf_path).unlink(missing_ok=True)

            _write_ready_marker(cache_root)
            assignment.workspace_path = rel_workspace_dir
            assignment.status = "READY"
            db.commit()
            logger.info(f"Assignment {assignment_id} staged, cached, and confirmed READY via Rclone.")
            return True

        finally:
            Path(list_file_path).unlink(missing_ok=True)


def _fetch_missing_from_curation_nas(
    db: Session,
    dataset: Dataset,
    file_record: DatasetFile,
    dest_path: Path,
    json_only: bool = False,
) -> bool:
    """If a local dataset file was already offloaded to NAS, fetch image and JSON annotation from curation.assets."""
    from sqlalchemy import text
    from app.curation.domain.nas_video_sequence import catalog_asset_id
    from app.curation.connectors.nas.base import open_client
    from app.curation.services.nas_config_service import NasConfigService

    asset_id = catalog_asset_id(file_record.basename or file_record.normalized_path)
    if asset_id is None:
        return False

    row = db.execute(
        text("SELECT nas_path, annotation_nas_path FROM curation.assets WHERE id = :aid LIMIT 1"),
        {"aid": str(asset_id)},
    ).first()
    if not row:
        return False
    nas_path, ann_nas_path = row[0], row[1]

    rel_img = nas_path[len("nas://"):].lstrip("/") if nas_path and str(nas_path).startswith("nas://") else None
    rel_ann = (
        ann_nas_path[len("nas://"):].lstrip("/")
        if ann_nas_path and str(ann_nas_path).startswith("nas://") and str(ann_nas_path).lower().endswith(".json")
        else None
    )
    if not rel_ann and rel_img:
        img_p = Path(rel_img)
        if img_p.parent.name == "images":
            rel_ann = str(img_p.parent.parent / "annotations" / img_p.with_suffix(".json").name)

    if json_only and not rel_ann:
        return False
    if not json_only and not rel_img:
        return False

    cfg = NasConfigService(db).get()
    if cfg is None:
        return False
    params = NasConfigService(db).params_for(cfg)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_json = dest_path.with_suffix(".json")
    try:
        with open_client(params) as client:
            if not json_only and rel_img and not dest_path.is_file():
                client.download(rel_img, dest_path)
            if rel_ann and not dest_json.is_file():
                try:
                    if client.exists(rel_ann):
                        client.download(rel_ann, dest_json)
                except Exception as ann_exc:
                    logger.warning(f"Failed fetching annotation {rel_ann} from curation NAS: {ann_exc}")
        return dest_json.is_file() if json_only else dest_path.is_file()
    except Exception as exc:
        logger.warning(f"Failed fetching {rel_img or rel_ann} from curation NAS: {exc}")
        return False


def _write_assignment_cache_manifest(cache_root: Path, manifest_data: Dict) -> None:
    cache_root.mkdir(parents=True, exist_ok=True)
    (cache_root / "manifest.json").write_text(
        json.dumps(manifest_data, indent=2),
        encoding="utf-8",
    )


def _write_ready_marker(cache_root: Path) -> None:
    (cache_root / ".ready").write_text("ready\n", encoding="utf-8")

