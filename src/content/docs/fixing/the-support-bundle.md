---
title: The support bundle
topic: use
description: Ask for help without publishing your credentials — what a bundle holds, what is replaced in it, what can stay, and how to check it before you share it.
sidebar:
  order: 6
---

When something is wrong beyond what you can diagnose, you post on a forum or open an issue. What you need to share is genuinely sensitive: configuration holding API keys, logs holding indexer URLs with the key inside them, VPN settings.

What most people do is paste a config file with the parts they recognised as secret taken out. That is the problem. Nobody reliably spots every secret in a forty-line file, and the ones people miss — an API key inside a query string in a log line — are exactly the ones that matter, because they do not look like keys.

```sh
$ lemonfiber support
```

## A bare run writes nothing

The first run collects, redacts, reads the result back looking for anything that still resembles a credential, and then tells you what the bundle would hold and how large it is. It does not create a file.

That is deliberate. The decision to make a file worth attaching to a public thread is one to take **after** seeing what goes into it, not before.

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

## Your settings go through an allow-list

A deny-list redacts the patterns known to be secret, and leaks anything nobody anticipated. An **allow-list** emits only the fields known to be safe, and replaces everything else by default. Settings have names, so `configuration.env` goes through one.

New secrets arrive constantly — a service adds a field, an indexer uses an unusual parameter name. Under a deny-list every one of those leaks until somebody notices. Under an allow-list they are replaced automatically, and the cost of being wrong is a missing diagnostic field rather than a published credential.

## Logs and findings are searched

A log line is a sentence. It has no field names for a list to work from, so what is replaced there is what lemonfiber can find:

- **Passwords and keys**: a value named as one, the query of an address, and anything shaped like a key.
- **Media filenames**, whole, with the folders before them.
- **The names lemonfiber knows**: the members of your household and the people you invited, the devices you let in, the places your alerts go, the titles that were asked for, played or cleaned up, and the addresses your household reaches this machine at. Each becomes its kind and a number, such as `<member-1>` or `<title-4>`, the same one everywhere in the bundle, so one title can still be followed through three services' logs.

This is what the bundle says of itself, before it is made and on its first page:

> What looks like a password or a key is replaced, and so are the names of members, devices and alert endpoints, the titles and the addresses lemonfiber knows. This can still be in it: a title only a service holds, somebody who is not a member, a name that is also an ordinary word, a password that nothing marks as one. Read all of it before you share it.

A member called Will or a film called Lost is also an ordinary word. It is replaced where the line shows that it is a name, as in `user=Will` or `Lost.S01E02`, and left alone in "the connection will be lost".

To know your members, lemonfiber asks the media server in your own stack, and waits no longer than five seconds for it. If it does not answer, the bundle is made without their names replaced, and its first page says so. The same goes for a record that cannot be read.

### A replaced secret keeps its likeness

A secret is replaced by a stable stand-in derived from it, so the same key reads identically everywhere in one bundle:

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
| `--filenames`        | Include media filenames and titles, which are replaced by default      |
| `--reveal <setting>` | Show one setting as it really is, named exactly as the bundle names it |
| `--confirm`          | Confirm the settings named by `--reveal`                               |

Two of those are worth a note.

**Media filenames and titles are replaced by default.** A library's contents are not a credential, but they say something about you rather than about the machine. They are replaced by stand-ins, which keeps two mentions of one file recognisable as one file, so a diagnostic is still followable. With `--filenames` both are shown, since a filename holds its title. Members, devices and addresses are still replaced, and the bundle then says:

> Media filenames and titles are shown as they are, as was asked. What looks like a password or a key is replaced, and so are the names of members, devices and alert endpoints and the addresses lemonfiber knows. This can still be in it: somebody who is not a member, a name that is also an ordinary word, a password that nothing marks as one. Read all of it before you share it.

**`--reveal` needs `--confirm` on the same run.** Showing a setting as it is puts the real value into a file people post in public, so it takes saying twice — a flag that publishes a credential is not one to honour because it turned up on a command line somebody copied. Without the confirmation you get [`BUNDLE-4`](./codes/bundle.mdx). The bundle also records which settings were revealed, so whoever reads it knows.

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

Open it. The whole point of writing it locally is that you can read every line before anyone else does. Check three files in particular. `logs.txt` and `diagnosis.txt` hold other programs' sentences, so a title, a name or a password that nothing marks as one can still be in there. `configuration.env` holds your own settings. If you find a credential in any of them, that is worth reporting on its own.

Then take it to [where to ask](https://lemonfiber.app/docs/contribute/community/where-to-ask), which lists the places this project answers questions.

## Related

- [Run the doctor](./run-the-doctor.md) — the diagnosis the bundle carries
- [The support bundle's codes](./codes/bundle.mdx) — the eight `BUNDLE` codes, side by side
- [C4, the support bundle](https://lemonfiber.app/docs/spec/functional/features/c-trust/c4-support-bundle) — the requirement this is written against
