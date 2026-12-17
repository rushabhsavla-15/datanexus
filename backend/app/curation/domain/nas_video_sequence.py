"""Stable order and filenames for NAS photos and video frames."""

import re
import uuid
from pathlib import Path

from sqlalchemy import BigInteger, Text, case, cast, column, func, select
from sqlalchemy.dialects.postgresql import ARRAY, aggregate_order_by

from app.curation.db.models.asset import Asset
from app.curation.domain.enums import SourceType

_SOURCE_FRAME_PATTERN = r"^nas_([0-9a-f]{32})_f([0-9]{1,15})$"
_FRAME_FILE_PATTERN = r"^nasvideo_[0-9a-f]{32}_(?:v[0-9]{8}_)?[0-9a-f]{32}_f[0-9]{15}_([0-9a-f-]{36})$"
_PHOTO_FILE_PATTERN = r"^nasphoto_[0-9a-f]{32}_p[0-9]{8}_.+_([0-9a-f-]{36})$"
_PATH_TOKENS = r"([0-9]+|[^0-9]+)"


def natural_nas_path_key(path: str) -> tuple:
    parts = tuple((0, int(part)) if part[0] in "0123456789" else (1, part) for part in re.findall(_PATH_TOKENS, path.lower()))
    return parts, path


def nas_video_filename(asset: Asset, filename: str) -> str:
    """Group files by video and run, then sort numerically even in file browsers."""
    if asset.source_type != SourceType.NAS_SHARE:
        return filename
    match = re.fullmatch(_SOURCE_FRAME_PATTERN, asset.source_item_id or "")
    if not match:
        return filename
    video_id, frame_index = match.groups()
    video_order = (asset.asset_metadata or {}).get("video_order")
    if isinstance(video_order, int) and 0 <= video_order < 100_000_000:
        group = f"{asset.job_id.hex}_v{video_order:08d}_{video_id}"
    else:
        group = f"{video_id}_{asset.job_id.hex}"
    return f"nasvideo_{group}_f{int(frame_index):015d}_{asset.id}{Path(filename).suffix}"


def nas_media_filename(asset: Asset, filename: str) -> str:
    if asset.source_type == SourceType.NAS_SHARE:
        metadata = asset.asset_metadata or {}
        position = metadata.get("nas_photo_order")
        if metadata.get("nas_image_import") and type(position) is int and 1 <= position < 100_000_000:
            original_stem = Path(asset.original_name or "image").stem
            safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", original_stem).strip("._")[:80] or "image"
            return f"nasphoto_{asset.job_id.hex}_p{position:08d}_{safe_stem}_{asset.id}{Path(filename).suffix}"
    return nas_video_filename(asset, filename)


def catalog_asset_id(filename: str) -> uuid.UUID | None:
    """Resolve UUID filenames and ordered NAS filenames."""
    stem = Path(filename).stem
    match = re.fullmatch(_FRAME_FILE_PATTERN, stem) or re.fullmatch(_PHOTO_FILE_PATTERN, stem)
    try:
        return uuid.UUID(match[1] if match else stem)
    except ValueError:
        return None


def nas_video_order():
    """Group NAS video frames and order them before applying normal asset ordering."""
    frame_text = func.substring(Asset.source_item_id, r"^nas_[0-9a-f]{32}_f([0-9]{1,15})$")
    is_frame = (Asset.source_type == SourceType.NAS_SHARE) & frame_text.is_not(None)
    video_path = func.coalesce(
        Asset.asset_metadata["nas_path"].as_string(),
        Asset.source_url,
        func.left(Asset.source_item_id, 36),
    )
    video_order = func.substring(Asset.asset_metadata["video_order"].as_string(), r"^([0-9]{1,8})$")
    return (
        case((is_frame, Asset.job_id)).asc().nulls_last(),
        case((is_frame, cast(video_order, BigInteger))).asc().nulls_last(),
        case((is_frame, video_path)).asc().nulls_last(),
        case((is_frame, cast(frame_text, BigInteger))).asc().nulls_last(),
    )


def nas_media_order():
    """Sort photos by their source path, including uploads from before photo positions were stored."""
    is_photo = (Asset.source_type == SourceType.NAS_SHARE) & Asset.asset_metadata["nas_image_import"].as_boolean().is_(True)
    source_path = func.coalesce(Asset.asset_metadata["nas_path"].as_string(), Asset.original_name)

    # Compare the significant digit count first, then the digits themselves.
    tokens = func.regexp_matches(func.lower(source_path), _PATH_TOKENS, "g").table_valued(
        column("parts", ARRAY(Text)), with_ordinality="position",
    ).render_derived(name="photo_path_token")
    token = tokens.c.parts[1]
    significant = func.ltrim(token, "0")
    numeric_key = func.concat("0", func.lpad(cast(func.length(significant), Text), 10, "0"), significant)
    text_key = func.concat("1", token)
    sort_key = select(func.array_agg(aggregate_order_by(
        case((token.op("~")(r"^[0-9]"), numeric_key), else_=text_key),
        tokens.c.position,
    ))).select_from(tokens).correlate(Asset).scalar_subquery()
    return (
        *nas_video_order(),
        case((is_photo, Asset.job_id)).asc().nulls_last(),
        case((is_photo, sort_key)).asc().nulls_last(),
        case((is_photo, source_path)).asc().nulls_last(),
    )
