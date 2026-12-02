"""Pictures: reuse one already uploaded, find one already in the media library, or upload it.

A picture on the site is only taken as the same picture when both its file name
and its file size match the local file, since different pictures can share a name.
An optional ledger (a dict) records each upload by key, so re-runs reuse them.
"""
import mimetypes
from pathlib import Path
from urllib.parse import urlparse

import requests

from .publish import TIMEOUT, PageFailed


def find_media(session: requests.Session, api: str, path: Path) -> tuple[int, str] | None:
    """The (id, url) of a picture with this file name and size already on the site, or None."""
    path = Path(path)
    try:
        size = path.stat().st_size
    except OSError as error:
        raise PageFailed(f"cannot read picture {path} ({error.strerror})") from None
    try:
        response = session.get(f"{api}/media", params={"search": path.stem, "per_page": 100}, timeout=TIMEOUT)
    except requests.RequestException as error:
        raise PageFailed(f"could not reach the site ({type(error).__name__})") from None
    if response.status_code != 200:
        raise PageFailed(f"looking up picture {path.name} answered {response.status_code}")
    found = response.json()
    if not isinstance(found, list):
        raise PageFailed(f"looking up picture {path.name} gave an unexpected answer")
    for item in found:
        url = item.get("source_url") or ""
        details = item.get("media_details") if isinstance(item.get("media_details"), dict) else {}
        if (
            Path(urlparse(url).path).name == path.name
            and details.get("filesize") == size
            and isinstance(item.get("id"), int)
        ):
            return item["id"], url
    return None


def upload_media(
    session: requests.Session,
    api: str,
    path: Path,
    ledger: dict | None = None,
    key: str | None = None,
) -> tuple[int, str]:
    """The (id, url) of the picture on the site: from the ledger, found on the site, or uploaded.

    When a ledger is given, the result is recorded in it under key (the path by default).
    """
    path = Path(path)
    key = key or str(path)
    if ledger is not None and key in ledger:
        return ledger[key]["id"], ledger[key]["url"]
    result = find_media(session, api, path) or _upload(session, api, path)
    if ledger is not None:
        ledger[key] = {"id": result[0], "url": result[1]}
    return result


def _upload(session: requests.Session, api: str, path: Path) -> tuple[int, str]:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise PageFailed(f"cannot read picture {path} ({error.strerror})") from None
    content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    headers = {
        "Content-Disposition": f'attachment; filename="{path.name}"',
        "Content-Type": content_type,
    }
    try:
        response = session.post(f"{api}/media", data=data, headers=headers, timeout=TIMEOUT)
    except requests.RequestException as error:
        raise PageFailed(f"could not reach the site ({type(error).__name__})") from None
    try:
        answer = response.json()
    except ValueError:
        answer = {}
    media_id = answer.get("id") if isinstance(answer, dict) else None
    url = answer.get("source_url") if isinstance(answer, dict) else None
    if response.status_code not in (200, 201) or not isinstance(media_id, int) or not url:
        raise PageFailed(f"uploading {path.name}: WordPress answered {response.status_code}")
    return media_id, url
