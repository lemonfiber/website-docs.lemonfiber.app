---
title: Books missing from Calibre-Web
topic: use
description: Calibre-Web shows an empty library after a restart or an update. Where the books are, and how to copy them out.
sidebar:
  order: 7
---

Calibre-Web-Automated shows no books, and it did before. They are most likely still on your disk.

In lemonfiber 0.19.2, Calibre-Web keeps its library in a Docker volume without a name. Each time its container is made anew, it gets a new, empty volume. `lemonfiber down` followed by `lemonfiber up` does that, and so does an update or a changed setting. The old volume stays, with the books in it.

**Do not run `docker volume prune` or `docker system prune --volumes` before your books are copied out.** An old volume counts as unused, and those commands can delete it.

## Copy the books out

The script below looks through your Docker volumes for Calibre libraries and copies each one that holds books into a folder of its own. It only reads the volumes, and compares every copy with the original. It needs as much free space as the libraries take.

Save it as `calibre-books-out.sh`:

```sh
#!/bin/sh
# Copies every Calibre library that lies in a Docker volume into a folder of your own.
# It only reads the volumes. Usage: sh calibre-books-out.sh [folder]
set -eu
into="${1:-$HOME/calibre-books}"
alpine="alpine@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e"
mkdir -p "$into"
into="$(cd "$into" && pwd)"
found=0
whole=0
before=0
for volume in $(docker volume ls -q); do
  files="$(docker run --rm -v "$volume":/old:ro "$alpine" sh -c \
    'if [ -f /old/metadata.db ]; then find /old -type f ! -name "metadata.db*" | wc -l; fi')"
  files="$(echo "$files" | tr -d '[:space:]')"
  [ -n "$files" ] || continue
  used="$(docker ps -a --filter "volume=$volume" --format '{{.Names}} ({{.State}})')"
  if [ -n "$used" ]; then
    echo "$volume: $files files. This is the one in use now, by $used."
  else
    echo "$volume: $files files. An old one: nothing uses it."
  fi
  [ "$files" -gt 0 ] || continue
  found=$((found + 1))
  copy="$into/$volume"
  if [ -e "$copy" ]; then
    before=$((before + 1))
    echo "  Copied whole earlier, to $copy"
    continue
  fi
  if [ -e "$copy.unfinished" ]; then
    echo "  An earlier copy did not finish. Remove $copy.unfinished and run this again."
    continue
  fi
  mkdir "$copy.unfinished"
  if docker run --rm -v "$volume":/old:ro -v "$copy.unfinished":/new "$alpine" \
    sh -c "cp -a /old/. /new/ && chown -R $(id -u):$(id -g) /new && diff -r /old /new"; then
    mv "$copy.unfinished" "$copy"
    whole=$((whole + 1))
    echo "  Copied whole to $copy"
  else
    echo "  NOT copied whole. Is the disk full, or is this library in use? Free some space or stop the service, remove $copy.unfinished and run this again."
  fi
done
echo "Libraries with books: $found. Copied whole now: $whole, earlier: $before. No volume was changed."
[ "$((whole + before))" -eq "$found" ]
```

See that you have the whole script and nothing else, on Linux with the first command and on macOS with the second:

```sh
$ sha256sum calibre-books-out.sh
$ shasum -a 256 calibre-books-out.sh
```

Both print `aa9d666cf41dcc83a8945aad24224e929e55536d903548026f31d5f089d0ac1f` in front of the name.

Then run it. Without a folder it copies to `calibre-books` in your home folder:

```sh
$ sh calibre-books-out.sh
$ sh calibre-books-out.sh /path/with/more/space
```

It names every library it finds, says whether a container uses it now, and says where each copy is. If a copy did not come out whole, it says that too. Run it on the machine Docker runs on.

Two things to know before you start:

- It reads the volumes from a small container, made from the image `alpine`, which the script names by its digest. Docker fetches that image from the internet if it is not on your machine yet, and without it the script cannot start.
- It has been tried on Linux only. Docker Desktop on macOS keeps its volumes inside a virtual machine. The script asks Docker for them, so it should reach them there as well, but nobody has tried that.

## Give them back to Calibre-Web

1. Sign in to Calibre-Web as its administrator. These two commands show the name and the password:

   ```sh
   $ lemonfiber credentials --reveal calibre-web-automated:admin-username --confirm
   $ lemonfiber credentials --reveal calibre-web-automated:admin-password --confirm
   ```

2. In its admin settings, tick "Enable Uploads" and save. The service restarts itself.
3. Upload the books from the copies on its page. Each book lies in a folder named for it, inside a folder named for its author.

Update lemonfiber to 0.20.0 before you upload. From that version on, the library lies in a directory of its own, and a new container finds it again.

Leave the old volumes alone until you have opened the copies and seen your books.

## Where to go next

- [Backup and restore](../running/backup-and-restore.md): what a backup holds.
- [The services](../running/the-services.mdx): what Calibre-Web-Automated does in the stack.
- [When something is wrong](./index.mdx): the other questions.
