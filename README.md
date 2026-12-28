# website-docs.lemonfiber.app

The text of the lemonfiber documentation: how to install lemonfiber, run a media
stack, fix it when something is wrong, and build on it. It is rendered at
[lemonfiber.app/docs](https://lemonfiber.app/docs) by the site in
`nightworksio/lemonfiber-euclid`,
which reads `src/content/docs/` from this repository's default branch.

## What is here

| Path                | What it holds                                           |
| ------------------- | ------------------------------------------------------- |
| `src/content/docs/` | every page, in Markdown or MDX, one folder per section  |
| `scripts/`          | what writes the lists on the pages, and checks them     |
| `.github/`          | the checks, and what tags a version and moves the lists |

The sections are `start`, `running`, `fixing`, `commands`, `advanced`, `api` and
`plugins`. A page's address is its path under `src/content/docs/` without the
extension: `start/install.md` is
[lemonfiber.app/docs/start/install](https://lemonfiber.app/docs/start/install),
and a folder's `index.mdx` is the folder's own page.

## What is not here

Some pages of the documentation are written in the repository that holds what
they describe, and the site reads them from there:

| Page                     | Read from                                            |
| ------------------------ | ---------------------------------------------------- |
| `api/ai-assistants`      | `lemonfiber/integration-mcp`, `README.md`            |
| `api/home-assistant`     | `lemonfiber/integration-home-assistant`, `README.md` |
| `api/php-sdk`            | `lemonfiber/sdk-php`, `docs/guide.md`                |
| `api/python-sdk`         | `lemonfiber/sdk-python`, `docs/guide.md`             |
| `api/typescript-sdk`     | `lemonfiber/sdk-ts`, `docs/guide.md`                 |
| `commands/every-command` | `lemonfiber/lemonfiber`, `reference/commands.md`     |
| `commands/reference`     | `lemonfiber/lemonfiber`, `reference/commands/`       |
| `plugins/the-catalogue`  | `lemonfiber/lemonfiber-plugins`, `README.md`         |
| `plugins/the-template`   | `lemonfiber-plugins/template`, `docs/development.md` |

A wrong sentence on one of those pages is fixed in the repository it is read
from. The specification is rendered at
[lemonfiber.app/docs/spec](https://lemonfiber.app/docs/spec) from
[`lemonfiber/spec`](https://github.com/lemonfiber/spec).

## Lists from lemonfiber's own files

The error codes, the services, the payload kinds and other lists come from the files
lemonfiber publishes. `scripts/lists.py` writes them into the pages as plain Markdown,
because the site shows no component of this repository. A list stands between two
markers, and what is between them is never written by hand:

```mdx
{/* list: codes PLUGIN */}
{/* end of list */}
```

`scripts/lemonfiber.toml` names the release they are read from. The workflow
`newest-release` moves it to each new release, in one pull request. `just lists` writes
them again, and `scripts/pagelists/catalogue.py` holds each list by its name.

The pages under `src/content/docs/api/types/` are written whole: one for each first
letter of a type's name, and more where a letter needs more than 1000 lines.

The check `lists` refuses a component the site does not show, a list that differs from
what the generator writes, an empty list, a family of error codes without a page, and a page that is too long for
the site or for the shared `gates`.
`scripts/reader.toml` holds the components the site shows and the day that was measured.

## Links between pages

A link to another page is relative and names its file:
`[backup and restore](../running/backup-and-restore.md)`. A link to a page read
from another repository names its address relative to this page, with a trailing
slash: `[every command](../commands/every-command/)`. A link to anything else is
a full address.

## Versions

The documentation of every released minor version from 0.16 on is kept under the
tag `docs-v<major>.<minor>`: `docs-v0.18`, `docs-v0.17` and `docs-v0.16` so far.
`.github/workflows/versions.yml` cuts each one at the head of `main` once its
release's day is over in UTC. A tag is never moved or deleted.

## Checks

Every pull request runs the shared `gates` workflow: markdownlint, typos, the
link check over what leaves the documentation (`lychee.toml`), actionlint, the
citation gate and the rest of the hygiene set. `codeql`, `sonar` and `scorecard`
run as they do in every repository of the organisation.

```sh
just hooks    # once per clone: the commit-msg and pre-push hooks
just ci       # the check on the lists, markdownlint and typos
```

Issues filed here are listed among the tasks on
[lemonfiber.app/contribute](https://lemonfiber.app/contribute).

## Licence

See [LICENSE](LICENSE).
