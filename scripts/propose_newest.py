#!/usr/bin/env python3
"""Proposes the lists of lemonfiber's newest release in one pull request.

    python3 scripts/propose_newest.py released   print the newest release, where the pin is
                                                 behind it, and nothing where it is not
    python3 scripts/propose_newest.py propose    commit what `lists.py newest` wrote, and open
                                                 the pull request or move the open one to it

The commit is made through GitHub's API as the release App, so GitHub signs it, on `main`
as this checkout has it. The branch is moved to it in one step: a pull request whose head
holds nothing of its own is closed.

The pull request is set to merge itself only where `main` requires the check `lists`, since
GitHub merges at once what no required check holds back.
"""

import base64
import json
import subprocess
import sys

from pagelists import catalogue, source

REPOSITORY = "lemonfiber/website-docs.lemonfiber.app"
CORE = "lemonfiber/lemonfiber"
BRANCH = "docs/lists-of-the-newest-release"
CHECK = "lists"
MOVED = ("scripts/lemonfiber.toml", "src/content/docs/")
WRITTEN_WHOLE = f"src/content/docs/{catalogue.TYPES_UNDER}"
SIGNED_OFF = "Signed-off-by: lemonfiber release <release@lemonfiber.app>"


class Refused(RuntimeError):
    """GitHub, or this checkout, is not as a proposal needs it."""


def _gh(*arguments: str, given: dict | None = None) -> str:
    return subprocess.run(
        ["gh", *arguments, *(["--input", "-"] if given is not None else [])],
        input=None if given is None else json.dumps(given),
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _api(method: str, path: str, given: dict) -> dict:
    return json.loads(_gh("api", "--method", method, f"repos/{REPOSITORY}/{path}", given=given))


def _git(*arguments: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(source.ROOT), *arguments], check=True, capture_output=True, text=True
    )
    return done.stdout


def _order(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def ahead(newest: str, pinned: str) -> str:
    """The newest release's version where it is ahead of the pin, or nothing."""
    version = newest.strip().removeprefix("v")
    if not source.VERSION.fullmatch(version):
        raise Refused(f"the newest release has no version: {newest!r}")
    return version if _order(version) > _order(pinned) else ""


def changed(status: str) -> list[str]:
    """The files `git status --porcelain` names, each one a proposal may move."""
    paths = []
    for line in status.splitlines():
        how, path = line[:2].strip(), line[3:]
        whole = path.startswith(WRITTEN_WHOLE) and how in {"M", "??", "D"}
        if not whole and (how != "M" or not path.startswith(MOVED)):
            raise Refused(f"the lists change nothing but their pages, and this does: {line}")
        paths.append(path)
    return paths


def guarded(branch: dict) -> bool:
    """Whether a branch, as GitHub describes it, takes nothing without the check on the lists."""
    required = branch.get("protection", {}).get("required_status_checks", {})
    return CHECK in required.get("contexts", [])


def message(version: str) -> tuple[str, str]:
    """The pull request's title, which is the commit's too, and its body."""
    body = (
        f"The lists on the pages are what lemonfiber {version} publishes, written by "
        "`scripts/lists.py`, and `scripts/lemonfiber.toml` names its commit.\n\n"
        "This branch is rebuilt from `main` for every release, so a commit pushed to it does "
        "not last. It merges itself once every required check passes. Where the check `lists` "
        "asks for a page that is not there, open another pull request with that page and what "
        f"`python3 scripts/lists.py newest {version}` writes, and close this one.\n\n"
        f"Spec: REPO-R123\n{SIGNED_OFF}\n"
    )
    return f"docs(lists): take the lists of lemonfiber {version}", body


def _entry(path: str) -> dict:
    """A file as it stands here, for a tree: one that is gone has no content."""
    if not (source.ROOT / path).exists():
        return {"path": path, "mode": "100644", "type": "blob", "sha": None}
    held = base64.b64encode((source.ROOT / path).read_bytes()).decode()
    blob = _api("POST", "git/blobs", {"content": held, "encoding": "base64"})
    return {"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]}


def _committed(paths: list[str], title: str, body: str) -> str:
    base = _git("rev-parse", "HEAD").strip()
    under = _git("rev-parse", "HEAD^{tree}").strip()
    tree = _api("POST", "git/trees", {"base_tree": under, "tree": [_entry(one) for one in paths]})
    made = _api(
        "POST",
        "git/commits",
        {"message": f"{title}\n\n{body}", "tree": tree["sha"], "parents": [base]},
    )
    if not made["verification"]["verified"]:
        raise Refused(f"GitHub did not sign {made['sha']}: {made['verification']['reason']}")
    return made["sha"]


def _head() -> str | None:
    """The commit the branch is at, where there is one."""
    found = json.loads(_gh("api", f"repos/{REPOSITORY}/git/matching-refs/heads/{BRANCH}"))
    at = [one["object"]["sha"] for one in found if one["ref"] == f"refs/heads/{BRANCH}"]
    return at[0] if at else None


def _holds(head: str) -> bool:
    """Whether a commit holds exactly the files written here."""
    _git("add", "--all", "--", *MOVED)
    tree = json.loads(_gh("api", f"repos/{REPOSITORY}/git/commits/{head}"))["tree"]["sha"]
    return tree == _git("write-tree").strip()


def _placed(commit: str, *, again: bool) -> None:
    if again:
        _api("PATCH", f"git/refs/heads/{BRANCH}", {"sha": commit, "force": True})
    else:
        _api("POST", "git/refs", {"ref": f"refs/heads/{BRANCH}", "sha": commit})


def _open() -> int | None:
    owner = REPOSITORY.split("/", 1)[0]
    asked = f"repos/{REPOSITORY}/pulls?state=open&base=main&head={owner}:{BRANCH}"
    found = json.loads(_gh("api", asked))
    return found[0]["number"] if found else None


def _armed(number: int, commit: str) -> None:
    """Have the pull request merge itself once every required check passes."""
    if not guarded(json.loads(_gh("api", f"repos/{REPOSITORY}/branches/main"))):
        raise Refused(f"#{number} waits for a person: main does not require the check {CHECK}")
    _gh(
        "pr", "merge", str(number), "--repo", REPOSITORY, "--auto", "--squash",
        "--match-head-commit", commit,
    )  # fmt: skip


def propose() -> None:
    """Commit the lists written here, and have one pull request hold them."""
    paths = changed(_git("status", "--porcelain", "--untracked-files=all"))
    if not paths:
        return
    head, number = _head(), _open()
    if head and number and _holds(head):
        _armed(number, head)
        print(f"#{number} holds these lists already")
        return
    title, body = message(source.pinned(source.PIN.read_text("utf-8")).version)
    commit = _committed(paths, title, body)
    _placed(commit, again=head is not None)
    if number is None:
        asked = {"title": title, "body": body, "head": BRANCH, "base": "main"}
        number = _api("POST", "pulls", asked)["number"]
    else:
        _api("PATCH", f"pulls/{number}", {"title": title, "body": body})
    _armed(number, commit)
    print(f"#{number} holds the lists at {commit}")


def released() -> str:
    """The newest release's version, where the pin is behind it."""
    newest = _gh("api", f"repos/{CORE}/releases/latest", "--jq", ".tag_name")
    return ahead(newest, source.pinned(source.PIN.read_text("utf-8")).version)


def main(arguments: list[str]) -> int:
    """One of the two words above."""
    try:
        if arguments == ["released"]:
            print(released())
            return 0
        if arguments == ["propose"]:
            propose()
            return 0
    except (Refused, source.Unreadable) as why:
        print(why, file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as why:
        print(why.stderr or str(why), file=sys.stderr)
        return 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
