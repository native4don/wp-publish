"""Turning a Markdown document into a page title and an HTML body."""
import re

import yaml
from markdown_it import MarkdownIt

# A front matter block at the very top of a file: --- lines around YAML fields.
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)

# A square-bracket note: brackets not followed by "(", so not a link.
NOTE = re.compile(r"\[[^\]\n]+\](?!\()")

_markdown = MarkdownIt("commonmark", {"html": False}).enable("table")


class ContentError(Exception):
    """The document cannot be turned into a page."""


def find_internal_notes(text: str) -> list[tuple[int, str]]:
    """Each line holding a square-bracket note, as (line number, line)."""
    return [
        (number, line)
        for number, line in enumerate(text.splitlines(), start=1)
        if NOTE.search(line)
    ]


def render(text: str) -> tuple[str, str]:
    """The page title (the first "# " heading) and the body as HTML, without that heading."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("# "):
            title = line[2:].strip()
            body = "\n".join(lines[:index] + lines[index + 1:])
            return title, _markdown.render(body)
    raise ContentError("the document has no '# ' heading to use as its title")


def read_html_post(text: str) -> tuple[str, str | None, str]:
    """The title, the date (or None) and the HTML body of a post file with front matter.

    The body is returned exactly as it stands in the file.
    """
    match = FRONT_MATTER.match(text)
    if not match:
        raise ContentError("the post has no front matter (a --- block) holding its title")
    try:
        fields = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        raise ContentError("the post's front matter cannot be read") from None
    title = str(fields.get("title") or "").strip()
    if not title:
        raise ContentError("the post's front matter has no title")
    date = fields.get("date")
    return title, (str(date) if date else None), text[match.end():]
