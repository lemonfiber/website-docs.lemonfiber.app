"""Text from a published file, as Markdown that shows exactly that text.

A page is MDX, which reads braces and angle brackets as code, and a table reads a pipe
as the end of a cell. Every character that means something to any of them is escaped.
"""

import re

SPECIAL = re.compile(r"([\\`*_{}\[\]<>|~#&$])")
CODE_SPAN = re.compile(r"(`[^`]+`)")
LINK = re.compile(r"\[([^\]]{1,200})\]\(([^)\s]{1,500})\)")
REFERENCE = re.compile(r"\[(`[^`]+`)\](?!\()")
STRONG = re.compile(r"\*\*(?!\s)((?:(?!\*\*).)+)(?<!\s)\*\*", re.DOTALL)
EMPHASIS = re.compile(r"\*([^*\s](?:[^*]*[^*\s])?)\*")
STARTS_A_BLOCK = re.compile(r"^(?:([-+:=!])|(\d{1,9})([.)]))")
ADDRESS = re.compile(r"(?<!\]\()\b[a-z][a-z0-9+.-]*://[^\s`<>\"'()\[\]]*[^\s`<>\"'()\[\].,;:!?]")
STARTS_CODE = re.compile(r"^(import|export)\b")


class Unwritable(ValueError):
    """A text no escaping shows as it is."""


def escaped(text: str) -> str:
    """One run of words, on one line."""
    return SPECIAL.sub(r"\\\1", re.sub(r"\s+", " ", text))


def code(text: str, *, cell: bool = False) -> str:
    """A code span, fenced by more marks than it holds in a row."""
    words = re.sub(r"\s+", " ", text)
    longest = max((len(run) for run in re.findall(r"`+", words)), default=0)
    fence = "`" * (longest + 1)
    room = " " if words.startswith("`") or words.endswith("`") else ""
    shown = words.replace("|", r"\|") if cell else words
    return f"{fence}{room}{shown}{room}{fence}"


def _words(text: str, *, links: bool) -> str:
    out = []
    at = 0
    for link in LINK.finditer(text):
        out.append(escaped(text[at : link.start()]))
        shown = escaped(link[1])
        out.append(f"[{shown}]({link[2]})" if links and link[2].startswith("https://") else shown)
        at = link.end()
    return "".join([*out, escaped(text[at:])])


def _line(paragraph: str, *, links: bool, cell: bool) -> str:
    """A paragraph on one line. Its code stands aside while the words are read, so marks
    that open before a code span and close after it are still a pair. An address that is no
    link is code too: it is an example, or a place on somebody's own machine."""
    spans: list[str] = []

    def aside(found: re.Match) -> str:
        spans.append(code(found[0].strip("`"), cell=cell))
        return f"\x00{len(spans) - 1}\x00"

    words = CODE_SPAN.sub(aside, REFERENCE.sub(r"\1", paragraph))
    words = ADDRESS.sub(aside, words)
    for marks in (STRONG, EMPHASIS):
        words = marks.sub(r"\1", words)
    line = re.sub("\x00(\\d+)\x00", lambda at: spans[int(at[1])], _words(words, links=links)).strip()
    if STARTS_CODE.match(line):
        raise Unwritable(f"a paragraph starts as code does: {line[:60]!r}")
    start = STARTS_A_BLOCK.match(line)
    if start and not cell:
        at = 0 if start[1] else len(start[2])
        line = f"{line[:at]}\\{line[at:]}"
    return line


def _paragraphs(source: str) -> list[str]:
    return [one for one in re.split(r"\n\s*\n", source) if one.strip()]


def prose(source: str, *, links: bool = False) -> str:
    """A description as paragraphs: its code marked, and nothing else read as markup."""
    return "\n\n".join(
        _line(one, links=links, cell=False) for one in _paragraphs(source)
    )


def in_cell(source: str) -> str:
    """The same on one line, a break between paragraphs."""
    return "<br>".join(_line(one, links=False, cell=True) for one in _paragraphs(source))


def in_item(source: str) -> str:
    """The same on one line, as an item of a list or a part of one."""
    return " ".join(_line(one, links=False, cell=False) for one in _paragraphs(source))


def table(head: list[str], rows: list[list[str]]) -> str:
    """A table of cells that are Markdown already."""
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join(f"| {' | '.join(cells)} |" for cells in lines)


def fenced(text: str, language: str) -> str:
    """A file as a block of code."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{language}\n{text.rstrip()}\n{fence}"
