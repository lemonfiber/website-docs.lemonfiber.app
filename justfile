# Task runner for lemonfiber/website-docs.lemonfiber.app. `just` with no argument lists tasks.
default:
    @just --list

# Turn on the repository's own git hooks. Once per clone.
hooks:
    git config core.hooksPath .githooks
    @echo "hooks on: .githooks/"

# The prose checks the shared `gates` workflow runs on every pull request.
#
# It is not CI and does not say it is. These are not here:
#
#   commitlint, dco, attribution,   `.githooks/commit-msg` refuses all four
#   the citation gate               before the push, and `hooks` turns it on
#   links, actionlint, the invite   the rest of the shared hygiene set
#   check, shared-files
#   pins, workflow-pins             ask the forge which commits a pin has not
#                                   taken
#   CodeQL, gitleaks, osv-scanner,  forge-side
#   sonar, label
ci: hooks check
    npx --yes markdownlint-cli2 "**/*.md"
    typos

# The check `lists`: the generator's own tests, then every page as the site shows it.
check:
    python3 -m unittest discover --start-directory scripts --pattern 'test_*.py'
    python3 scripts/lists.py check

# Write every list on the pages from the release `scripts/lemonfiber.toml` names.
lists:
    python3 scripts/lists.py write
