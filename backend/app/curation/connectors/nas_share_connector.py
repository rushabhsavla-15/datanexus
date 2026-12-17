"""Discover NAS media and carry image sidecars into the curation pipeline.

Photo imports follow numeric filename order. Mixed media prioritizes paths
that match the query.

Only root-relative file paths ever leave this class in `external_ref` (it is stored
in Celery messages and task checkpoints). Credentials stay in the connection params
held in memory by the worker that built this connector."""

from __future__ import annotations

import hashlib
import logging
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from time import monotonic

from app.curation.connectors.adaptive_frame_selector import (
    AdaptiveFrameConfig,
    AdaptiveFrameSelector,
)
from app.curation.connectors.base import (
    DiscoveryPage,
    OnProgressFn,
    RawAssetDraft,
    ShouldStopFn,
    SourceItem,
    register_connector,
)
from app.curation.connectors.nas.base import (
    IMAGE_EXTENSIONS,
    NasConnectionParams,
    NasNotFoundError,
    normalize_relpath,
    open_client,
)
from app.curation.connectors.query_terms import expand_terms, singularize
from app.core.exceptions import CandidateWindowFull, ConnectorError, FatalConnectorError, JobStopped, TransientConnectorError
from app.curation.domain.enums import SourceType
from app.curation.domain.nas_video_sequence import natural_nas_path_key

logger = logging.getLogger(__name__)

_SHARD_SIZE = 50
# Upper bound on files listed per discovery, so pointing a job at a share with
# millions of files cannot make discovery run for hours.
_MAX_SCAN_FILES = 200_000
_ANNOTATION_FORMATS = {".json": "coco_json", ".xml": "voc_xml", ".txt": "yolo_txt"}
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}
_MAX_FRAMES_PER_VIDEO = 120
_VIDEO_STOP_CHECK_SECONDS = 2
_VIDEO_CHECKPOINT_SECONDS = 15


def _path_words(rel_path: str) -> set[str]:
    return {singularize(w) for w in re.split(r"[\s._/\\-]+", rel_path.lower()) if w}


@register_connector(SourceType.NAS_SHARE)
class NasShareConnector:
    def __init__(
        self,
        params: NasConnectionParams,
        min_resolution: tuple[int, int] = (64, 64),
        source_folder: str | None = None,
        video_fps: float = 1.0,
        max_frames_per_video: int | None = _MAX_FRAMES_PER_VIDEO,
        adaptive_config: AdaptiveFrameConfig | None = None,
        media_type: str = "mixed",
    ):
        self.params = params
        self.media_type = media_type
        self.media_extensions = {
            "images": IMAGE_EXTENSIONS,
            "videos": VIDEO_EXTENSIONS,
            "mixed": IMAGE_EXTENSIONS | VIDEO_EXTENSIONS,
        }[media_type]
        self.min_w, self.min_h = min_resolution
        self.source_folder = source_folder
        self.video_fps = max(0.05, float(video_fps or 1.0))
        self.max_frames_per_video = (
            None if max_frames_per_video is None else max(1, int(max_frames_per_video or _MAX_FRAMES_PER_VIDEO))
        )
        self.adaptive_config = adaptive_config or AdaptiveFrameConfig()
        self.last_video_stats: list[dict] = []

    @property
    def dataset_identifier(self) -> str:
        p = self.params
        return f"nas:{p.protocol}://{p.host or 'local'}/{p.share.strip('/')}"

    def discover(self, query: str, cursor: str | None, limit: int) -> DiscoveryPage:
        base = normalize_relpath(self.source_folder if self.source_folder is not None else self.params.base_path)
        scan_extensions = self.media_extensions
        scan_limit = _MAX_SCAN_FILES
        if self.media_type == "images":
            scan_extensions = scan_extensions.union(_ANNOTATION_FORMATS)
            scan_limit = _MAX_SCAN_FILES * 2

        # Filtered images are stored on this same NAS; never feed them back in as candidates.
        storage = normalize_relpath(self.params.storage_path)
        exclude_storage = bool(storage and base != storage and not base.startswith(storage + "/"))
        files = []
        sidecars = []
        try:
            with open_client(self.params) as client:
                for entry in client.walk(
                    base, True, scan_extensions, max_files=scan_limit,
                    max_depth=None if self.media_type == "images" else 12,
                    max_dirs=_MAX_SCAN_FILES if self.media_type == "images" else None,
                    require_complete=self.media_type == "images",
                ):
                    path = entry.path
                    if exclude_storage and path.startswith(storage + "/"):
                        continue
                    if Path(path).suffix.lower() in self.media_extensions:
                        files.append(path)
                    elif Path(path).name.casefold() != "classes.txt":
                        sidecars.append(path)
        except ConnectorError as e:
            return DiscoveryPage(items=[], next_cursor=None, exhausted=True, error_reason=self.params.redact(str(e)))

        pairs, ambiguous = self._match_sidecars(files, sidecars)

        if not files:
            where = f"'{base}'" if base else "the NAS root"
            media = self.media_type if self.media_type != "mixed" else "images or videos"
            return DiscoveryPage(
                items=[], next_cursor=None, exhausted=True, error_reason=f"No {media} found in {where}"
            )

        if self.media_type == "videos":
            # One clip per shard so a suspended clip resumes before the next one starts.
            return DiscoveryPage(
                items=[
                    SourceItem(
                        source_type=SourceType.NAS_SHARE,
                        external_ref={"paths": [path], "video_order": index},
                        license_hint="user-provided",
                        dataset_identifier=self.dataset_identifier,
                    )
                    for index, path in enumerate(sorted(files, key=natural_nas_path_key)[:limit])
                ],
                next_cursor=None,
                exhausted=True,
            )

        if self.media_type == "images":
            groups = [(sorted(files, key=natural_nas_path_key)[:limit], False)]
        else:
            terms = set(expand_terms(query))
            matched = sorted(p for p in files if terms and _path_words(p) & terms)
            matched_set = set(matched)
            # Hash order keeps top-up rounds stable for mixed media.
            rest = sorted((p for p in files if p not in matched_set), key=lambda p: hashlib.sha1(p.encode()).hexdigest())
            groups = [(matched[:limit], False), (rest[: max(0, limit - len(matched))], True)]

        items: list[SourceItem] = []
        for group, unlabelled in groups:
            for start in range(0, len(group), _SHARD_SIZE):
                paths = group[start : start + _SHARD_SIZE]
                external_ref = {"paths": paths, "unlabelled": unlabelled}
                if self.media_type == "images":
                    external_ref["photo_offset"] = start
                    external_ref["annotation_paths"] = {path: pairs[path] for path in paths if path in pairs}
                    external_ref["ambiguous_annotations"] = [path for path in paths if path in ambiguous]
                items.append(
                    SourceItem(
                        source_type=SourceType.NAS_SHARE,
                        external_ref=external_ref,
                        license_hint="user-provided",
                        dataset_identifier=self.dataset_identifier,
                    )
                )
        return DiscoveryPage(items=items, next_cursor=None, exhausted=True)

    @staticmethod
    def _label_stems(image_path: Path) -> list[Path]:
        locations = [image_path]
        for folder in ("annotations", "labels"):
            if "images" in image_path.parts[:-1]:
                parts = list(image_path.parts)
                image_dir = max(i for i, part in enumerate(parts[:-1]) if part == "images")
                parts[image_dir] = folder
                locations.append(Path(*parts))
            else:
                locations.append(image_path.parent / folder / image_path.name)
        return [stem for path in locations for stem in (path, path.with_suffix(""))]

    @staticmethod
    def _annotation_name(annotation: str) -> str:
        stem = Path(annotation).with_suffix("")
        if stem.suffix.lower() in IMAGE_EXTENSIONS:
            stem = stem.with_suffix("")
        return stem.name.casefold()

    @classmethod
    def _match_sidecars(cls, images: list[str], annotations: list[str]) -> tuple[dict[str, str], set[str]]:
        """Prefer exact locations, then match unique relative paths within the selected tree."""
        by_location = {}
        extensions = list(_ANNOTATION_FORMATS)
        for annotation in sorted(annotations, key=lambda path: extensions.index(Path(path).suffix.lower())):
            by_location.setdefault(Path(annotation).with_suffix(""), annotation)

        matches = {}
        claimed = set()
        images_by_name = defaultdict(list)
        labels_by_name = defaultdict(list)
        exact_locations = defaultdict(set)
        image_locations = {}
        for image in images:
            path = Path(image)
            images_by_name[path.stem.casefold()].append(image)
            image_locations[image] = cls._label_stems(path)
            for stem in image_locations[image]:
                if stem in by_location:
                    exact_locations[stem].add(image)

        for image, locations in image_locations.items():
            for stem in locations:
                if exact_locations.get(stem) == {image} and by_location[stem] not in claimed:
                    matches[image] = by_location[stem]
                    claimed.add(by_location[stem])
                    break

        images_by_filename = defaultdict(list)
        labels_by_filename = defaultdict(list)
        for image in images:
            images_by_filename[Path(image).name.casefold()].append(image)
        for annotation in by_location.values():
            labels_by_filename[Path(annotation).stem.casefold()].append(annotation)
        for name, candidates in images_by_filename.items():
            labels = labels_by_filename.get(name, [])
            if len(candidates) != 1 or len(labels) != 1:
                continue
            image, annotation = candidates[0], labels[0]
            if image not in matches and annotation not in claimed:
                matches[image] = annotation
                claimed.add(annotation)

        for annotation in by_location.values():
            labels_by_name[cls._annotation_name(annotation)].append(annotation)

        ambiguous = set()
        for stem, same_name_images in images_by_name.items():
            same_name_labels = labels_by_name.get(stem)
            if not same_name_labels:
                continue

            unresolved = {path for path in same_name_images if path not in matches}
            if not unresolved:
                continue
            unclaimed = {path for path in same_name_labels if path not in claimed}
            if len(same_name_images) == len(same_name_labels) == 1:
                matches[next(iter(unresolved))] = next(iter(unclaimed))
                continue

            # Parallel trees can have repeated filenames, e.g. team/day1 and team/day2.
            # Require a unique pair at a shared directory suffix, starting with the longest.
            def by_suffix(paths):
                suffixes = defaultdict(list)
                for path in paths:
                    parts = tuple(part.casefold() for part in Path(path).parts[:-1])
                    for length in range(1, len(parts) + 1):
                        suffixes[parts[-length:]].append(path)
                return suffixes

            image_suffixes = by_suffix(unresolved)
            for suffix, labels in sorted(by_suffix(unclaimed).items(), key=lambda entry: -len(entry[0])):
                candidates = image_suffixes.get(suffix, [])
                if len(candidates) == len(labels) == 1:
                    image, label = candidates[0], labels[0]
                    if image in unresolved and label in unclaimed:
                        matches[image] = label
                        unresolved.remove(image)
                        unclaimed.remove(label)
            ambiguous.update(unresolved)

        return matches, ambiguous

    def _download_image_label(self, client, rel: str, dest: Path, class_cache: dict, matched_path: str | None):
        image_path = Path(rel)
        if matched_path is None:
            candidates = (
                f"{stem.as_posix()}{suffix}"
                for stem in self._label_stems(image_path)
                for suffix in _ANNOTATION_FORMATS
            )
            matched_path = next((path for path in candidates if client.exists(path)), None)
        if matched_path is None:
            return None, None, [], None

        label = Path(matched_path)
        suffix = label.suffix.lower()
        local_label = dest.with_suffix(suffix)
        try:
            client.download(matched_path, local_label)
        except NasNotFoundError:
            return None, None, [], matched_path
        classes = []
        if suffix == ".txt":
            for directory in dict.fromkeys([*label.parents, *image_path.parents]):
                if directory not in class_cache:
                    class_file = directory / "classes.txt"
                    class_cache[directory] = []
                    if client.exists(class_file.as_posix()):
                        temp_classes = dest.with_suffix(".classes")
                        try:
                            client.download(class_file.as_posix(), temp_classes)
                            class_cache[directory] = temp_classes.read_text(encoding="utf-8-sig").splitlines()
                        finally:
                            temp_classes.unlink(missing_ok=True)
                classes = class_cache[directory]
                if classes:
                    break
        return local_label, _ANNOTATION_FORMATS[suffix], classes, matched_path

    def fetch(
        self,
        item: SourceItem,
        workdir: Path,
        checkpoint: dict,
        should_stop: ShouldStopFn,
        on_progress: OnProgressFn,
        admit_candidate=None,
    ) -> Iterator[RawAssetDraft]:
        from PIL import Image

        paths: list[str] = item.external_ref["paths"]
        unlabelled = bool(item.external_ref.get("unlabelled"))
        annotation_paths = item.external_ref.get("annotation_paths", {})
        ambiguous_annotations = set(item.external_ref.get("ambiguous_annotations", []))
        photo_offset = item.external_ref.get("photo_offset")
        workdir.mkdir(parents=True, exist_ok=True)

        class_cache: dict = {}
        with open_client(self.params) as client:
            for i, rel in enumerate(paths):
                if i < checkpoint.get("index", 0):
                    continue
                if should_stop():
                    resume_checkpoint = checkpoint if i == checkpoint.get("index") else {"index": i}
                    on_progress({"checkpoint": resume_checkpoint})
                    raise JobStopped("should_stop() signalled during NAS share shard walk")

                identity = f"{self.params.protocol}://{self.params.host}/{self.params.share.strip('/')}/{rel}"
                source_item_id = f"nas_{hashlib.sha1(identity.encode()).hexdigest()[:32]}"
                suffix = Path(rel).suffix.lower() or ".jpg"
                if suffix not in self.media_extensions:
                    on_progress({"checkpoint": {"index": i + 1}})
                    continue
                dest = workdir / f"{hashlib.sha1(rel.encode()).hexdigest()[:16]}{suffix}"

                if suffix in VIDEO_EXTENSIONS:
                    from app.curation.connectors.nas_video_reader import open_hevc_reader

                    selector = AdaptiveFrameSelector(self.adaptive_config, video_path=rel)
                    cap = None
                    last_timestamp = None
                    duration = None
                    resume_frame = checkpoint.get("frame_index", 0) if i == checkpoint.get("index", 0) else 0
                    try:
                        import cv2
                        client.download(rel, dest)
                        reader = open_hevc_reader(dest)
                        if reader is not None:
                            cap = reader
                            native_fps = reader.fps
                            expected_frames = reader.expected_frames
                            duration = reader.duration
                            # The legacy decoder could drop frames. Give the
                            # new decoded sequence its own stable identifiers.
                            source_item_id = f"nas_{hashlib.sha1(f'{identity}#ffmpeg'.encode()).hexdigest()[:32]}"
                        else:
                            cap = cv2.VideoCapture(str(dest))
                            if not cap.isOpened():
                                raise FatalConnectorError(f"Could not open NAS video {rel}")
                            native_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
                            expected_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                            duration = expected_frames / native_fps
                        step = max(1, int(round(native_fps / self.video_fps)))
                        frame_idx = 0
                        saved_frames = 0
                        next_stop_check = monotonic()
                        next_checkpoint = next_stop_check + _VIDEO_CHECKPOINT_SECONDS
                        while self.max_frames_per_video is None or saved_frames < self.max_frames_per_video:
                            now = monotonic()
                            if now >= next_stop_check:
                                if should_stop():
                                    on_progress({"checkpoint": {"index": i, "frame_index": max(frame_idx, resume_frame)}})
                                    raise JobStopped("NAS video extraction paused")
                                # This check also walks the staging disk. Do it
                                # periodically so decoding doesn't wait on every frame.
                                next_stop_check = monotonic() + _VIDEO_STOP_CHECK_SECONDS
                            if now >= next_checkpoint and frame_idx > resume_frame:
                                on_progress({"checkpoint": {"index": i, "frame_index": frame_idx}})
                                next_checkpoint = now + _VIDEO_CHECKPOINT_SECONDS
                            ret, frame = cap.read()
                            if not ret:
                                if frame_idx == 0 or (
                                    duration and (last_timestamp or 0) < duration - 1
                                    and (not expected_frames or frame_idx < expected_frames)
                                ):
                                    raise FatalConnectorError(
                                        f"NAS video {rel} stopped decoding at {last_timestamp or 0:.1f}s"
                                        f" of {duration or 0:.1f}s."
                                    )
                                break
                            timestamp = reader.timestamp if reader is not None else cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
                            if timestamp is None or (timestamp <= 0 and frame_idx > 0):
                                timestamp = frame_idx / native_fps
                            last_timestamp = timestamp
                            selector.stats.decoded_frames += 1
                            if frame_idx % step == 0:
                                h_f, w_f = frame.shape[:2]
                                if w_f >= self.min_w and h_f >= self.min_h:
                                    ts_s = round(timestamp, 3)
                                    selected, changed_frac, sel_reason = selector.evaluate_candidate(frame, ts_s)
                                    if not selected:
                                        frame_idx += 1
                                        continue

                                    if frame_idx < resume_frame:
                                        # Replaying selection restores the adaptive selector and per-clip cap.
                                        saved_frames += 1
                                        frame_idx += 1
                                        continue

                                    frame_source_id = f"{source_item_id}_f{frame_idx}"
                                    frame_admission = None
                                    if admit_candidate is not None:
                                        frame_admission = admit_candidate(frame_source_id)
                                        raw_st = getattr(frame_admission, "status", "")
                                        f_status = str(getattr(raw_st, "value", raw_st)).upper()
                                        if f_status == "DUPLICATE":
                                            saved_frames += 1
                                            frame_idx += 1
                                            continue
                                        if f_status == "WINDOW_FULL":
                                            on_progress({"checkpoint": {"index": i, "frame_index": frame_idx}})
                                            raise CandidateWindowFull(
                                                getattr(frame_admission, "window_id", None),
                                                getattr(frame_admission, "window_index", None),
                                                i,
                                            )
                                        if f_status == "INACTIVE":
                                            raise JobStopped(f"Candidate admission closed for {frame_source_id}")
                                        if f_status != "ADMITTED":
                                            frame_idx += 1
                                            continue

                                    frame_path = workdir / f"{dest.stem}_f{frame_idx}.jpg"
                                    if not cv2.imwrite(str(frame_path), frame):
                                        raise FatalConnectorError(f"Could not write frame {frame_idx} from {rel}")
                                    saved_frames += 1
                                    frame_meta = {
                                        "nas_path": rel,
                                        "matched_by": "vlm" if unlabelled else "path",
                                        "frame_index": frame_idx,
                                        "video_timestamp_s": ts_s,
                                        "selection_reason": sel_reason,
                                        "changed_fraction": round(changed_frac, 5),
                                    }
                                    if "video_order" in item.external_ref:
                                        frame_meta["video_order"] = item.external_ref["video_order"]
                                    if frame_admission is not None:
                                        frame_meta["candidate_reservation_id"] = str(frame_admission.reservation_id)
                                        frame_meta["candidate_window_id"] = str(frame_admission.window_id)
                                        frame_meta["candidate_window_index"] = int(frame_admission.window_index)
                                    on_progress({"downloaded": 1})
                                    try:
                                        yield RawAssetDraft(
                                            source_item_id=frame_source_id,
                                            source_url=f"nas://{self.params.host or 'local'}/{self.params.share.strip('/')}/{rel}",
                                            dataset_identifier=item.dataset_identifier,
                                            license=item.license_hint,
                                            local_tmp_path=frame_path,
                                            original_name=f"{Path(rel).stem}_f{frame_idx:015d}.jpg",
                                            width=w_f,
                                            height=h_f,
                                            metadata=frame_meta,
                                        )
                                    finally:
                                        frame_path.unlink(missing_ok=True)
                                    on_progress({"checkpoint": {"index": i, "frame_index": frame_idx + 1}})
                            frame_idx += 1
                    except NasNotFoundError as exc:
                        raise FatalConnectorError(f"NAS video missing during fetch: {rel}") from exc
                    except (JobStopped, CandidateWindowFull, ConnectorError):
                        raise
                    finally:
                        if cap is not None:
                            cap.release()
                        dest.unlink(missing_ok=True)
                        stats_dict = selector.stats.to_dict()
                        stats_dict.update(last_timestamp_s=last_timestamp, duration_s=duration)
                        self.last_video_stats.append(stats_dict)
                        logger.info(
                            f"[ADAPTIVE VIDEO] {rel}: decoded={stats_dict['decoded_frames']} "
                            f"candidates={stats_dict['candidate_frames']} selected={stats_dict['selected_frames']} "
                            f"skipped={stats_dict['skipped_frames']}"
                        )
                    on_progress({"checkpoint": {"index": i + 1, "frame_index": 0}})
                    continue

                admission = None
                if admit_candidate is not None:
                    admission = admit_candidate(source_item_id)
                    raw_status = getattr(admission, "status", "")
                    status = str(getattr(raw_status, "value", raw_status)).upper()
                    if status == "DUPLICATE":
                        on_progress({"checkpoint": {"index": i + 1}})
                        continue
                    if status == "WINDOW_FULL":
                        on_progress({"checkpoint": {"index": i}})
                        raise CandidateWindowFull(
                            getattr(admission, "window_id", None),
                            getattr(admission, "window_index", None),
                            i,
                        )
                    if status == "INACTIVE":
                            raise JobStopped(f"Candidate admission closed for {source_item_id}")
                    if status != "ADMITTED":
                        continue
                try:
                    client.download(rel, dest)
                    with Image.open(dest) as img:
                        img.verify()
                    with Image.open(dest) as img:
                        w, h = img.size
                    if w < self.min_w or h < self.min_h:
                        dest.unlink(missing_ok=True)
                        if admission is not None and getattr(admission, "reservation_id", None):
                            from app.curation.services.candidate_reservation_service import mark_candidate_failed
                            mark_candidate_failed(admission.reservation_id)
                        on_progress({"rejected": 1})
                        continue
                except NasNotFoundError:
                    if admission is not None and getattr(admission, "reservation_id", None):
                        from app.curation.services.candidate_reservation_service import mark_candidate_failed
                        mark_candidate_failed(admission.reservation_id)
                    on_progress({"rejected": 1})
                    continue
                except TransientConnectorError:
                    dest.unlink(missing_ok=True)
                    raise
                except ConnectorError:
                    dest.unlink(missing_ok=True)
                    raise
                except Exception as e:
                    logger.warning(f"NAS image {rel} could not be read as an image: {e}")
                    dest.unlink(missing_ok=True)
                    if admission is not None and getattr(admission, "reservation_id", None):
                        from app.curation.services.candidate_reservation_service import mark_candidate_failed
                        mark_candidate_failed(admission.reservation_id)
                    on_progress({"rejected": 1})
                    continue

                metadata = {"nas_path": rel, "matched_by": "vlm" if unlabelled else "path"}
                if admission is not None:
                    metadata["candidate_reservation_id"] = str(admission.reservation_id)
                    metadata["candidate_window_id"] = str(admission.window_id)
                    metadata["candidate_window_index"] = int(admission.window_index)

                annotation_path, annotation_format, classes = None, None, []
                if self.media_type == "images":
                    metadata["nas_image_import"] = True
                    if photo_offset is not None:
                        metadata["nas_photo_order"] = photo_offset + i + 1
                    if rel in ambiguous_annotations:
                        metadata["nas_annotation_issue"] = "ambiguous_match"
                    else:
                        source_label = annotation_paths.get(rel)
                        try:
                            annotation_path, annotation_format, classes, source_label = self._download_image_label(
                                client, rel, dest, class_cache, source_label
                            )
                        except NasNotFoundError:
                            metadata["nas_annotation_issue"] = "source_missing"
                        if source_label:
                            metadata["nas_annotation_path"] = source_label
                            if annotation_path is None:
                                metadata["nas_annotation_issue"] = "source_missing"

                draft = RawAssetDraft(
                    source_item_id=source_item_id,
                    source_url=f"nas://{self.params.host or 'local'}/{self.params.share.strip('/')}/{rel}",
                    dataset_identifier=item.dataset_identifier,
                    license=item.license_hint,
                    local_tmp_path=dest,
                    original_name=Path(rel).name,
                    annotation_tmp_path=annotation_path,
                    annotation_format=annotation_format,
                    classes=classes,
                    width=w,
                    height=h,
                    metadata=metadata,
                )
                on_progress({"checkpoint": {"index": i + 1}, "downloaded": 1})
                try:
                    yield draft
                finally:
                    dest.unlink(missing_ok=True)
                    if annotation_path is not None:
                        annotation_path.unlink(missing_ok=True)
