"""The places lists stand in on the pages, and what the check refuses of a page."""

from collections.abc import Callable
from dataclasses import dataclass
import re

PLACE = re.compile(
    r"\{/\* list: (?P<asked>[^*]+?) \*/\}(?P<held>.*?)\{/\* end of list \*/\}", re.DOTALL
)
MARKER = re.compile(r"\{/\* (?:list: [^*]+?|end of list) \*/\}")
CODE = re.compile(
    r"^(?P<fence>[ \t>]*(?:`{3,}|~{3,}))[^\n]*\n.*?(?:^[ \t>]*(?:`{3,}|~{3,})[ \t]*$|\Z)"
    r"|(?P<mark>`+)(?!`)(?:(?!\n[ \t]*\n).)*?(?<!`)(?P=mark)(?!`)",
    re.DOTALL | re.MULTILINE,
)
COMMENT = re.compile(r"\{/\*.*?\*/\}|<!--.*?-->", re.DOTALL)
TAG = re.compile(r"(?<!\\)<([A-Za-z][\w.-]*)")
EXPRESSION = re.compile(r"(?<![\\=\w])\{(?!#[A-Za-z][\w-]*\}|/\*)[^\n}]*")
FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
MODULE = re.compile(r"^import [^\n]*\n", re.MULTILINE)
FAMILY_PAGES = "fixing/codes"
LINES = 1000
"""The most lines the shared `gates` let any file have."""


@dataclass(frozen=True)
class Reader:
    """What the site shows of a page, and the day that was measured."""

    measured: str
    shown: frozenset[str]
    longest: int


def filled(page: str, write: Callable[[str], str]) -> str:
    """The page with each list written afresh: a list whose place opens on a line of its
    own stands apart from the text, and any other inside its sentence."""

    def place(found: re.Match) -> str:
        opening = f"{{/* list: {found['asked']} */}}"
        apart = found["held"].startswith("\n")
        gap = "\n\n" if apart else ""
        return f"{opening}{gap}{write(found['asked'])}{gap}{{/* end of list */}}"

    return PLACE.sub(place, page)


def places(page: str) -> list[str]:
    """What each place on the page asks for."""
    return [found["asked"] for found in PLACE.finditer(page)]


def _blank(found: re.Match) -> str:
    return re.sub(r"[^\n]", " ", found[0])


def _prose(page: str) -> str:
    """The page with everything the reader takes for no markup blanked, line by line."""
    kept = page
    for hidden in (FRONT_MATTER, CODE, COMMENT, MODULE):
        kept = hidden.sub(_blank, kept)
    return kept


def _line(page: str, at: int) -> int:
    return page.count("\n", 0, at) + 1


def unshown(name: str, page: str, reader: Reader) -> list[str]:
    """Every component and every piece of code on the page that a reader would not see."""
    prose = _prose(page)
    found = [
        f"{name}:{_line(prose, tag.start())}: lemonfiber.app/docs shows no <{tag[1]}>. Write "
        "it as Markdown, or as a list in scripts/pagelists/catalogue.py. scripts/reader.toml "
        f"holds what the site showed on {reader.measured}: if it is out of date, name the "
        "component there once a page of the site shows it"
        for tag in TAG.finditer(prose)
        if tag[1].rsplit(".", 1)[-1].lower() not in reader.shown
    ]
    if name.endswith(".mdx"):
        found += [
            f"{name}:{_line(prose, code.start())}: lemonfiber.app/docs runs no code on a page, "
            f"so {code[0].strip()[:40]!r} is not shown"
            for code in EXPRESSION.finditer(prose)
        ]
    return found


def too_long(name: str, page: str, reader: Reader) -> list[str]:
    """A page the site leaves out for its length, or the shared `gates` refuse for it."""
    found = []
    size = len(page.encode())
    if size > reader.longest:
        found.append(
            f"{name}: {size} bytes, and lemonfiber.app/docs leaves out a page of more than "
            f"{reader.longest}. Set its lists out on more pages"
        )
    lines = page.count("\n") + (not page.endswith("\n"))
    if lines > LINES:
        found.append(
            f"{name}: {lines} lines, and the shared gates refuse a file of more than {LINES}. "
            "Set its lists out on more pages"
        )
    return found


def unpaired(name: str, page: str) -> list[str]:
    """A marker of a place that is not one of a pair."""
    left = MARKER.search(PLACE.sub("", page))
    nested = any(MARKER.search(found["held"]) for found in PLACE.finditer(page))
    if left or nested:
        return [f"{name}: a list's place is opened or closed without the other"]
    return []


def homeless(families: list[str], pages: dict[str, str]) -> list[str]:
    """Every family of codes whose page is not there, or does not list its codes."""
    found = []
    for family in families:
        name = f"{FAMILY_PAGES}/{family.lower()}.mdx"
        if f"codes {family}" not in places(pages.get(name, "")):
            found.append(
                f"{name}: lemonfiber raises codes of the family {family}, and this page does not "
                f"list them. Write it as its neighbours are, with {{/* list: codes {family} */}}"
            )
    return found
