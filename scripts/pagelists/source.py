"""The published files the lists are read from, at the commit the pin names.

Every file is asked of git by the commit's full sha and read as data. Nothing in either
repository is run.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import tomllib
from typing import TypeVar

T = TypeVar("T")
ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / "scripts" / "lemonfiber.toml"
CORE = "https://github.com/lemonfiber/lemonfiber.git"
PLUGINS = "https://github.com/lemonfiber/lemonfiber-plugins.git"
SUBMODULE = "assets/plugins"
EXAMPLE = "crates/lemonfiber-core/tests/fixtures/somebody-elses-stack/services/sonarr.toml"
SHA = re.compile(r"[0-9a-f]{40}")
VERSION = re.compile(r"\d+\.\d+\.\d+")


class Unreadable(ValueError):
    """A pin or a published file that is not what the lists need."""


@dataclass(frozen=True)
class Pin:
    """A release of lemonfiber, and the commit its tag names."""

    version: str
    commit: str


def pinned(text: str) -> Pin:
    """The release the pin's file names."""
    read = tomllib.loads(text)
    pin = Pin(str(read.get("version")), str(read.get("commit")))
    if not VERSION.fullmatch(pin.version) or not SHA.fullmatch(pin.commit):
        raise Unreadable("scripts/lemonfiber.toml names no version and full commit")
    return pin


def written(pin: Pin) -> str:
    """The pin's file, naming this release."""
    return (
        "# The release of lemonfiber the lists on the pages are read from.\n"
        "# `python3 scripts/lists.py newest <version>` moves it.\n"
        f'version = "{pin.version}"\n'
        f'commit = "{pin.commit}"\n'
    )


def _git(*arguments: str, at: Path | None = None) -> bytes:
    command = ["git", *(["-C", str(at)] if at else []), *arguments]
    return subprocess.run(command, check=True, capture_output=True).stdout


def named(version: str, said: str) -> str:
    """The commit the tag of this version names, out of what `git ls-remote` says."""
    ref = f"refs/tags/v{version}"
    found = {name: sha for sha, name in (line.split("\t") for line in said.splitlines())}
    commit = found.get(f"{ref}^{{}}") or found.get(ref) or ""
    if not SHA.fullmatch(commit):
        raise Unreadable(f"lemonfiber has no tag v{version}")
    return commit


def released(version: str) -> str:
    """The commit lemonfiber's tag for this version names."""
    if not VERSION.fullmatch(version):
        raise Unreadable(f"{version!r} is no released version")
    ref = f"refs/tags/v{version}"
    return named(version, _git("ls-remote", CORE, ref, f"{ref}^{{}}").decode())


@dataclass(frozen=True)
class Files:
    """Files by their path."""

    held: dict[str, bytes]
    made: dict[str, object] = field(default_factory=dict, compare=False, repr=False)

    def once(self, name: str, make: Callable[["Files"], T]) -> T:
        """What `make` reads out of these files, read a single time."""
        if name not in self.made:
            self.made[name] = make(self)
        return self.made[name]

    def text(self, path: str) -> str:
        """One file."""
        if path not in self.held:
            raise Unreadable(f"{path} is not among the published files")
        return self.held[path].decode()

    def json(self, path: str) -> dict:
        """One file, read as JSON."""
        return json.loads(self.text(path))

    def toml(self, path: str) -> dict:
        """One file, read as TOML."""
        return tomllib.loads(self.text(path))


def _unpacked(archive: bytes) -> dict[str, bytes]:
    held = {}
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for one in tar.getmembers():
            file = tar.extractfile(one) if one.isfile() else None
            if file is not None:
                held[one.name] = file.read()
    return held


def _fetched(remote: str, commit: str, at: Path) -> None:
    _git("init", "--quiet", "--bare", str(at))
    _git("fetch", "--quiet", "--depth=1", remote, commit, at=at)


def fetched(pin: Pin) -> Files:
    """The files at the pinned commit, and those of the plugins at the commit it names."""
    with tempfile.TemporaryDirectory() as made:
        core, plugins = Path(made, "core"), Path(made, "plugins")
        _fetched(CORE, pin.commit, core)
        held = _unpacked(_git("archive", pin.commit, "contract", EXAMPLE, at=core))
        entry = _git("ls-tree", pin.commit, SUBMODULE, at=core).decode().split()
        if len(entry) < 3 or not SHA.fullmatch(entry[2]):
            raise Unreadable(f"{pin.commit} names no commit of {SUBMODULE}")
        _fetched(PLUGINS, entry[2], plugins)
        held |= _unpacked(_git("archive", entry[2], "bundle", at=plugins))
    return Files(held)
