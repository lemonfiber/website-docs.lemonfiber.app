# AGENTS.md — website-docs.lemonfiber.app

> **Start at the roadmap and board on [lemonfiber.app](https://lemonfiber.app),
> rendered from the report of where every unreleased version stands. Then the
> rules** every repository shares:
> [working in the repositories](https://github.com/lemonfiber/spec/blob/main/50-governance/working-in-the-repositories.md)
> and [the rules for agents](https://github.com/lemonfiber/spec/blob/main/50-governance/ai-contributors.md).
> This file holds only what is true of this repository.

## What this repo is

The text of the lemonfiber documentation, under `src/content/docs/`. The site in
`nightworksio/lemonfiber-euclid`
reads it from the default branch and renders it at
[lemonfiber.app/docs](https://lemonfiber.app/docs). Nothing here is built or
deployed. `README.md` says which pages are read from other repositories and how
pages link to each other; the spec page for this repo is
`30-repos/website-docs.md`.

## The load-bearing rule

**A page read from another repository is fixed there.** The nine pages the README
lists come from the repository that holds what they describe; a copy here would
be a second answer to the same question.

**A list is written by the generator.** What stands between `{/* list: … */}` and
`{/* end of list */}` comes from lemonfiber's published files; `just lists` writes it.

## Before you push

```sh
just ci
```

It checks every list on the pages, runs markdownlint and typos as the shared `gates`
workflow does on every pull request, and turns this clone's git hooks on.
