"""Pictures: find one already in the media library, or upload it."""
import mimetypes
from pathlib import Path
from urllib.parse import urlparse

import requests

from .publish import TIMEOUT, PageFailed


def find_media(session: requests.Session, api: str, path: Path) -> tuple[int, str] | None:
    """The (id, url) of a picture with this file name already on the site, or None."""
    path = Path(path)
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
        if Path(urlparse(url).path).name == path.name and isinstance(item.get("id"), int):
            return item["id"], url
    return None


def upload_media(session: requests.Session, api: str, path: Path) -> tuple[int, str]:
    """The (id, url) of the picture on the site: reused if already there, otherwise uploaded."""
    path = Path(path)
    existing = find_media(session, api, path)
    if existing:
        return existing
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
