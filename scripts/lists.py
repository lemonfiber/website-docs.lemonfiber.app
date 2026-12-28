#!/usr/bin/env python3
"""Writes the lists on the documentation's pages, and refuses a page that lacks one.

    python3 scripts/lists.py write             write every list from the pinned release
    python3 scripts/lists.py check             refuse a page the site would show with a hole
    python3 scripts/lists.py newest <version>  pin that release, and write every list from it

A list stands on a page between `{/* list: <name> <argument> */}` and
`{/* end of list */}`; `scripts/pagelists/catalogue.py` holds each by its name.
"""

from pathlib import Path
import subprocess
import sys
import tomllib

from pagelists import catalogue, markdown, pages, source

DOCS = source.ROOT / "src" / "content" / "docs"
READER = source.ROOT / "scripts" / "reader.toml"
RUN = "Run `just lists` and commit what it writes"
STALE = f"the generator writes this page, and its set of pages is another now. {RUN}"
REFUSED = (catalogue.Empty, markdown.Unwritable, source.Unreadable)


def every_page(at: Path = DOCS) -> dict[str, str]:
    """Every page, by its path under the documentation."""
    found = [one for one in sorted(at.rglob("*")) if one.suffix in {".md", ".mdx"}]
    return {one.relative_to(at).as_posix(): one.read_text("utf-8") for one in found}


def writer(files: source.Files, pin: source.Pin):
    """What writes the list a place asks for."""

    def write(asked: str) -> str:
        name, _, argument = asked.partition(" ")
        if name not in catalogue.LISTS:
            raise catalogue.Empty(f"there is no list called {name}")
        return catalogue.LISTS[name](catalogue.Asked(files, pin, argument))

    return write


def standing(held: dict[str, str], files: source.Files) -> dict[str, str]:
    """The pages there should be: those people write, and those the generator writes whole."""
    kept = {name: page for name, page in held.items() if not name.startswith(catalogue.TYPES_UNDER)}
    return kept | catalogue.written_whole(files)


def rewritten(held: dict[str, str], files: source.Files, pin: source.Pin) -> dict[str, str]:
    """Every page with its lists written afresh."""
    write = writer(files, pin)
    out = {}
    for name, page in held.items():
        try:
            out[name] = pages.filled(page, write)
        except REFUSED as why:
            raise catalogue.Empty(f"{name}: {why}") from why
    return out


def refused(
    held: dict[str, str], files: source.Files, pin: source.Pin, reader: pages.Reader
) -> list[str]:
    """Everything that would leave a hole in a page."""
    found = []
    for name, page in held.items():
        found += pages.unpaired(name, page) + pages.unshown(name, page, reader)
        found += pages.too_long(name, page, reader)
    registry = files.json("contract/codes.json")
    found += pages.homeless([one["prefix"] for one in registry["families"]], held)
    should = standing(held, files)
    found += [f"{name}: {STALE}" for name in sorted(held.keys() ^ should.keys())]
    for name in sorted(held.keys() & should.keys()):
        try:
            written = rewritten({name: should[name]}, files, pin)[name]
        except REFUSED as why:
            found.append(str(why))
            continue
        if written != held[name]:
            found.append(f"{name}: a list differs from lemonfiber {pin.version}. {RUN}")
    return found


def _save(held: dict[str, str], now: dict[str, str]) -> None:
    for name in held.keys() - now.keys():
        (DOCS / name).unlink()
    for name, page in now.items():
        if page != held.get(name):
            (DOCS / name).write_text(page, "utf-8")


def _reader() -> pages.Reader:
    read = tomllib.loads(READER.read_text("utf-8"))
    return pages.Reader(read["measured"].isoformat(), frozenset(read["shown"]), read["longest"])


def _check(pin: source.Pin) -> int:
    if source.released(pin.version) != pin.commit:
        print(f"scripts/lemonfiber.toml: v{pin.version} names another commit", file=sys.stderr)
        return 1
    found = refused(every_page(), source.fetched(pin), pin, _reader())
    for one in found:
        print(one, file=sys.stderr)
    return 1 if found else 0


def _write(pin: source.Pin) -> int:
    held = every_page()
    files = source.fetched(pin)
    _save(held, rewritten(standing(held, files), files, pin))
    return 0


def main(arguments: list[str]) -> int:
    """One of the three words above."""
    try:
        if arguments == ["check"]:
            return _check(source.pinned(source.PIN.read_text("utf-8")))
        if arguments == ["write"]:
            return _write(source.pinned(source.PIN.read_text("utf-8")))
        if len(arguments) == 2 and arguments[0] == "newest":
            pin = source.Pin(arguments[1], source.released(arguments[1]))
            source.PIN.write_text(source.written(pin), "utf-8")
            return _write(pin)
    except REFUSED as why:
        print(why, file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as why:
        print(why.stderr.decode(errors="replace").strip() or str(why), file=sys.stderr)
        return 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
