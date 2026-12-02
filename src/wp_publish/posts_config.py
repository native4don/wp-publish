"""Reading posts.yml: which post file goes in as which post, with its pictures."""
from dataclasses import dataclass
from pathlib import Path

import yaml

from .config import ConfigError

REQUIRED = ("file", "slug")


@dataclass(frozen=True)
class Media:
    file: Path
    url: str


@dataclass(frozen=True)
class Post:
    file: Path
    slug: str
    status: str = "draft"
    date: str | None = None
    tags: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    media: tuple[Media, ...] = ()


def load_posts(path: Path) -> list[Post]:
    """The posts listed in posts.yml, with each file relative to posts.yml's folder."""
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except OSError as error:
        raise ConfigError(f"{path}: cannot be read ({error.strerror})") from None
    entries = data.get("posts") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise ConfigError(f"{path}: needs a 'posts' list")
    posts = []
    for number, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise ConfigError(f"{path}: entry {number} is not a set of fields")
        for field in REQUIRED:
            if not entry.get(field):
                raise ConfigError(f"{path}: entry {number} is missing '{field}'")
        media = []
        for picture in entry.get("media") or []:
            if not isinstance(picture, dict) or not picture.get("file") or not picture.get("url"):
                raise ConfigError(f"{path}: entry {number} has a picture without 'file' and 'url'")
            media.append(Media(file=path.parent / str(picture["file"]), url=str(picture["url"])))
        posts.append(Post(
            file=path.parent / str(entry["file"]),
            slug=str(entry["slug"]),
            status=str(entry.get("status") or "draft"),
            date=str(entry["date"]) if entry.get("date") else None,
            tags=tuple(str(t) for t in entry.get("tags") or []),
            categories=tuple(str(c) for c in entry.get("categories") or []),
            media=tuple(media),
        ))
    return posts
