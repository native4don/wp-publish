"""Tags and categories: find one by name, or create it."""
import html

import requests

from .publish import TIMEOUT, PageFailed


def term_id(session: requests.Session, api: str, taxonomy: str, name: str, create: bool = True) -> int | None:
    """The id of the tag or category with exactly this name (case ignored).

    When none exists, it is created, unless create is False; then None is returned.
    """
    try:
        response = session.get(f"{api}/{taxonomy}", params={"search": name, "per_page": 100}, timeout=TIMEOUT)
    except requests.RequestException as error:
        raise PageFailed(f"could not reach the site ({type(error).__name__})") from None
    if response.status_code != 200:
        raise PageFailed(f"looking up {taxonomy} '{name}' answered {response.status_code}")
    found = response.json()
    if not isinstance(found, list):
        raise PageFailed(f"looking up {taxonomy} '{name}' gave an unexpected answer")
    for term in found:
        if html.unescape(str(term.get("name", ""))).lower() == name.lower() and isinstance(term.get("id"), int):
            return term["id"]
    if not create:
        return None
    try:
        response = session.post(f"{api}/{taxonomy}", json={"name": name}, timeout=TIMEOUT)
    except requests.RequestException as error:
        raise PageFailed(f"could not reach the site ({type(error).__name__})") from None
    try:
        answer = response.json()
    except ValueError:
        answer = {}
    new_id = answer.get("id") if isinstance(answer, dict) else None
    if response.status_code not in (200, 201) or not isinstance(new_id, int):
        raise PageFailed(f"creating {taxonomy} '{name}': WordPress answered {response.status_code}")
    return new_id
