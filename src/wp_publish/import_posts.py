"""Importing HTML post files as posts: drafts by default, with pictures, tags and categories.

A post already on the site (found by slug) is left alone, so a re-run never
overwrites edits made in WordPress. Only WordPress's own REST API is used.
"""
import os
from pathlib import Path
from typing import Callable

import requests
import yaml

from .content import ContentError, find_internal_notes, read_html_post
from .credentials import load_credentials
from .media import find_media, upload_media
from .posts_config import Post, load_posts
from .publish import TIMEOUT, PageFailed, _confirmed_id, _send
from .terms import term_id


def run_import(
    posts_yml: Path,
    credentials: Path,
    publish: bool = False,
    report: Callable[[str], None] = lambda line: print(line, flush=True),
) -> int:
    """Import (or, without publish=True, only check) every post in posts.yml.

    Each post's outcome is passed to report as one line as soon as it is known.
    Returns 0 when every post went through, 1 otherwise.
    """
    posts_yml = Path(posts_yml)
    posts = load_posts(posts_yml)
    creds = load_credentials(credentials)
    ledger_path = posts_yml.parent / "uploaded.yml"
    ledger = _load_ledger(ledger_path)
    session = requests.Session()
    session.auth = (creds.user, creds.password)
    api = f"{creds.url}/wp-json/wp/v2"

    report(("Importing" if publish else "Dry run: nothing is sent") + f" to {creds.url}")
    failures = 0
    total = len(posts)
    for number, post in enumerate(posts, start=1):
        prefix = f"{number} of {total} {post.slug}:"
        try:
            outcome = _one(session, api, post, publish, ledger, posts_yml.parent)
        except PageFailed as error:
            failures += 1
            report(f"{prefix} failed: {error}")
            continue
        finally:
            if publish:
                _save_ledger(ledger_path, ledger)
        report(f"{prefix} {outcome}")
    return 1 if failures else 0


def _load_ledger(path: Path) -> dict:
    """The pictures already uploaded, by path relative to posts.yml's folder."""
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def _save_ledger(path: Path, ledger: dict) -> None:
    if ledger:
        path.write_text(yaml.safe_dump(ledger, sort_keys=True, allow_unicode=True), encoding="utf-8")


def _pictures(count: int) -> str:
    return f"{count} picture" + ("" if count == 1 else "s")


def _one(session: requests.Session, api: str, post: Post, publish: bool, ledger: dict, base: Path) -> str:
    try:
        text = post.file.read_text(encoding="utf-8")
    except OSError as error:
        raise PageFailed(f"cannot read {post.file} ({error.strerror})") from None
    try:
        title, date, html = read_html_post(text)
    except ContentError as error:
        raise PageFailed(str(error)) from None
    notes = "".join(f"; note on line {line}: {content.strip()}" for line, content in find_internal_notes(html))

    existing = _find_post(session, api, post.slug)
    if existing:
        return f"already there as post {existing}, left alone"

    if not publish:
        to_upload = sum(
            1 for picture in post.media
            if _key(picture.file, base) not in ledger and not find_media(session, api, picture.file)
        )
        new_terms = [
            name
            for taxonomy, names in (("tags", post.tags), ("categories", post.categories))
            for name in names
            if term_id(session, api, taxonomy, name, create=False) is None
        ]
        detail = f"{_pictures(len(post.media))}, {to_upload} to upload"
        if new_terms:
            detail += ", new terms: " + ", ".join(new_terms)
        return f"would create {post.status} ({detail}){notes}"

    for picture in post.media:
        _, new_url = upload_media(session, api, picture.file, ledger=ledger, key=_key(picture.file, base))
        html = html.replace(picture.url, new_url)
    fields = {
        "title": title,
        "content": html,
        "status": post.status,
        "slug": post.slug,
        "tags": [term_id(session, api, "tags", name) for name in post.tags],
        "categories": [term_id(session, api, "categories", name) for name in post.categories],
    }
    if post.date or date:
        fields["date"] = post.date or date
    response = _send(session, f"{api}/posts", fields)
    post_id = _confirmed_id(response)
    return f"created {post.status} {post_id} ({_pictures(len(post.media))}){notes}"


def _key(path: Path, base: Path) -> str:
    """A picture's ledger key: its path relative to posts.yml's folder."""
    return os.path.relpath(path, base)


def _find_post(session: requests.Session, api: str, slug: str) -> int | None:
    """The id of the post with this slug, in any status, or None."""
    try:
        response = session.get(f"{api}/posts", params={"slug": slug, "status": "any"}, timeout=TIMEOUT)
    except requests.RequestException as error:
        raise PageFailed(f"could not reach the site ({type(error).__name__})") from None
    if response.status_code != 200:
        raise PageFailed(f"looking up '{slug}' answered {response.status_code}")
    found = response.json()
    if not isinstance(found, list):
        raise PageFailed(f"looking up '{slug}' gave an unexpected answer")
    return found[0]["id"] if found else None
