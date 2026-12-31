"""Help search engines and AI assistants to find the pages of the website.

Each page gets a description, and the file `llms.txt` lists all pages. Both packages use
this file: change it in both.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

LONGEST = 200
"""Letters of a description. Search engines cut longer ones."""
SECTIONS = {
    "": "Start", "guide": "User guide", "examples": "Examples",
    "reference": "API reference",
}  # fmt: skip


def describe(pages: Path) -> dict[str, tuple[str, str]]:
    """Title and description of each page. A page without one gets its first words."""
    found = {}
    for path in sorted(pages.rglob("*.md")):
        text = path.read_text("utf-8")
        front, body = _parts(text)
        said = re.search(r"^description: *(.+)$", front, re.M)
        title = re.search(r"^# (.+)$", body, re.M)
        if not title:
            raise SystemExit(f"{path}: no title")
        words = said[1].strip("\"'") if said else first_words(body[title.end() :])
        if not words:
            raise SystemExit(
                f"{path}: write a description, there is no first paragraph"
            )
        if not said:
            line = f"description: {json.dumps(words, ensure_ascii=False)}\n"
            path.write_text(f"---\n{front}{line}---\n{body}", "utf-8")
        found[str(path.relative_to(pages))] = _plain(title[1]), words
    return found


def llms(name: str, summary: str, web: str, pages: dict[str, tuple[str, str]]) -> str:
    """The list for AI assistants, in the form of https://llmstxt.org."""
    out = [f"# {name}", f"> {summary}"]
    for folder, section in SECTIONS.items():
        rows = [
            f"- [{title}]({web}{file.removesuffix('.md')}.html): {words}"
            for file, (title, words) in pages.items()
            if (file.split("/")[0] if "/" in file else "") == folder
        ]
        out += [f"## {section}", "\n".join(rows)]
    return "\n\n".join(out) + "\n"


def _parts(text: str) -> tuple[str, str]:
    """What stands between the first two `---`, and the page."""
    if text.startswith("---\n"):
        front, _, body = text[4:].partition("\n---\n")
        return front + "\n", body
    return "", text


def first_words(text: str) -> str:
    """The first paragraph, as many whole sentences as there is room for."""
    text = re.sub(r"^(```|~~~).*?^\1", "", text, flags=re.M | re.S)
    for block in re.split(r"\n\s*\n", text):
        if re.match(r"[A-Za-z0-9`*\[]", block) and not block.startswith("MADE-"):
            words = _plain(block)
            break
    else:
        return ""
    if len(words) <= LONGEST:
        return words
    end = max(words.rfind(mark, 0, LONGEST) for mark in (". ", "? "))
    return words[: end + 1] if end > 40 else words[:LONGEST].rsplit(" ", 1)[0] + " ..."


def _plain(text: str) -> str:
    """Without the marks of Markdown."""
    text = re.sub(r"!?\[([^\]]*)\](\([^)]*\)|\{[^}]*\})?", r"\1", text)
    text = re.sub(r"<[^>]+>|\*\*|(?<!`)`(?!`)", "", text)
    return re.sub(r":$", ".", " ".join(text.split()))
