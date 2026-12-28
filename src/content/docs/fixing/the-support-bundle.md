---
title: The support bundle
topic: use
description: Ask for help without publishing your credentials — what a bundle holds, what is replaced in it, what can stay in, and how to read it before you share it.
sidebar:
  order: 6
---

When something is wrong beyond what you can diagnose, you ask somebody. What you need to share is genuinely sensitive: configuration holding API keys, logs holding indexer URLs with the key inside them, VPN settings.

What most people do is paste a config file with the parts they recognised as secret taken out. That is the problem. Nobody reliably spots every secret in a forty-line file, and the ones people miss — an API key inside a query string in a log line — are exactly the ones that matter, because they do not look like keys.

```sh
$ lemonfiber support
```

## A bare run writes nothing

The first run collects, redacts, reads the result back looking for anything that still resembles a credential, and then tells you what the bundle would hold and how large it is. It does not create a file.

That is deliberate. The decision to make a file for somebody else to read is one to take **after** seeing what goes into it, not before.

```sh
$ lemonfiber support --write
```

That produces it. And nothing is ever sent anywhere: the bundle is written where you are and stays there.

## What goes in one

| Piece               | What it holds                                                                                   |
| ------------------- | ----------------------------------------------------------------------------------------------- |
| `diagnosis.txt`     | The full diagnosis, one line per finding, worst first, in the words the checks themselves chose |
| `services.txt`      | What each container is doing — its lifecycle and its health                                     |
| `platform.txt`      | The lemonfiber version and what this machine is                                                 |
| `configuration.env` | Your own configuration, redacted                                                                |
| `logs.txt`          | A bounded recent window of each service's logs                                                  |

Alongside those, the bundle records the lemonfiber version, the stack version and the time it was taken — so somebody reading an old one knows it is old.

**Anything that could not be read is named rather than passed over.** A bundle is wanted precisely when a machine is not working, so a collector that refused to produce anything without a complete picture would refuse exactly when it is needed. If the engine could not be reached, or the diagnosis could not run, the bundle says so on its first page and collects the rest.

## What is replaced, and what can stay in

A bundle holds two kinds of text, and they are not treated alike.

**Settings are replaced unless they are known to be safe.** `configuration.env` goes through an allow-list: a short list of settings keeps its values, and every other one is replaced, one that did not exist when the list was written included. The cost of being wrong is a missing diagnostic field rather than a published credential.

**In everything else, what looks like a password or a key is replaced.** Logs and findings are sentences, with no field names for a list to work from. So a value named as a credential, whatever follows the question mark in an address, and anything shaped like a key are replaced, and the rest is left as it was written.

**Titles, the names of people and devices, and addresses can stay in.** Nothing recognises those in a sentence. A log line can say who watched what, on which device and from which address, and a bundle that holds the line holds all of it.

### A replaced value keeps its likeness

A redacted value is replaced by a stable stand-in derived from it, so the same key reads identically everywhere in one bundle:

```text
indexer_api_key: <redacted:a3f1>
...
GET /api?apikey=<redacted:a3f1>&t=search
```

Somebody helping can see that two services point at the same account without ever seeing which account. That preserves the diagnostic signal — _are these the same key?_ — which naive redaction destroys.

The derivation is salted per bundle, so the likeness holds **inside** one bundle and says nothing across two. If the machine cannot produce the randomness that salt needs, no bundle is written at all: that is [`BUNDLE-5`](./codes/bundle.mdx), because a stand-in anyone can reproduce is a way back to the value it stands for.

### And it is checked before anything is written

Before the archive is created, the whole of it is read back and scanned for anything that still resembles a known credential. A hit is a hard failure, not a warning: [`BUNDLE-1`](./codes/bundle.mdx), nothing written, and the file that produced it named.

Failing closed is the only acceptable behaviour here. This is the one place in lemonfiber where a bug publishes a secret.

## The choices you have

| Flag                 | What it does                                                           |
| -------------------- | ---------------------------------------------------------------------- |
| `--write`            | Produce the bundle, having seen what it would hold                     |
| `--out <path>`       | Write it somewhere other than the current directory                    |
| `--logs <lines>`     | How many log lines to take from each service. Two hundred by default   |
| `--filenames`        | Include media filenames, which are otherwise replaced in part          |
| `--reveal <setting>` | Show one setting as it really is, named exactly as the bundle names it |
| `--confirm`          | Confirm the settings named by `--reveal`                               |

Two of those are worth a note.

**Media filenames are replaced only in part.** One that stands between two spaces and holds none itself is replaced whole, by a stand-in that keeps two mentions of one file recognisable as one file. One with spaces in it loses only what follows the last of them, so the title in front stays readable, and one in quotes or before a comma is left as it is. Read the logs with that in mind, whichever way you ask for them.

**`--reveal` needs `--confirm` on the same run.** Showing a setting as it is puts the real value into a file other people read, so it takes saying twice — a flag that publishes a credential is not one to honour because it turned up on a command line somebody copied. Without the confirmation you get [`BUNDLE-4`](./codes/bundle.mdx). The bundle also records which settings were revealed, so whoever reads it knows.

## When it will not write

| Code                                | Why                                                                                             |
| ----------------------------------- | ----------------------------------------------------------------------------------------------- |
| [`BUNDLE-1`](./codes/bundle.mdx) | The finished bundle still held something that reads as a credential                             |
| [`BUNDLE-2`](./codes/bundle.mdx) | Not enough room, with space left over for the machine to keep working in                        |
| [`BUNDLE-3`](./codes/bundle.mdx) | The archive could not be written. Nothing partial is left behind                                |
| [`BUNDLE-4`](./codes/bundle.mdx) | A `--reveal` was asked for without `--confirm`                                                  |
| [`BUNDLE-5`](./codes/bundle.mdx) | The machine could offer no randomness to derive stand-ins from                                  |
| [`BUNDLE-6`](./codes/bundle.mdx) | This run has neither a directory of its own to keep an archive in nor anything to pack one with |

Two more are about asking for a bundle **back**. The web interface has no filesystem to write into and no path it could name, so a bundle asked for there is kept with lemonfiber's own files and then handed over by name. [`BUNDLE-7`](./codes/bundle.mdx) means this run cannot say where those files are; [`BUNDLE-8`](./codes/bundle.mdx) means the name is not one of the bundles kept here — a name carrying a path is refused rather than followed.

One code elsewhere on the site points you here rather than offering advice: [`SEED-3`](./codes/seed.mdx). It means lemonfiber does not recognise what happened and will not guess. Admitting that costs you a bundle; a confident wrong guess would cost you an afternoon.

## Before you share it

Open it and read it. The whole point of writing it locally is that you can read every line before anyone else does.

- **`logs.txt` and `diagnosis.txt`** are where titles, the names of people and devices, and addresses can be. Take out what you would not tell a stranger. `lemonfiber support --logs <lines>` makes the logs shorter.
- **`configuration.env`** is where your own settings are. A password or a key still readable in there is worth reporting on its own.

Then send it to the person helping you, rather than posting it where anybody can read it. [Where to ask](https://lemonfiber.app/docs/contribute/community/where-to-ask) lists the places this project answers questions, and those are public: ask there, and share the bundle privately.

## Related

- [Run the doctor](./run-the-doctor.md) — the diagnosis the bundle carries
- [The support bundle's codes](./codes/bundle.mdx) — the eight `BUNDLE` codes, side by side
- [C4, the support bundle](https://lemonfiber.app/docs/spec/functional/features/c-trust/c4-support-bundle) — the requirement this is written against
