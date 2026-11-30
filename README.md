# ArcticOS packages

ArcticOS is a personal Linux distribution built from source (Linux From Scratch 13.1, systemd) with KDE Plasma and its own package manager, **frost**. This repository is where ArcticOS systems get their updates.

## What is where

| Where | What |
|---|---|
| Release **`repo`** | `repo.index` + `repo.index.sig`: the signed list of packages that frost downloads. `sources.json`: every package's original source files, their SHA-256 and where to download them. |
| Releases **`pkgs-<date>`** | The packages (`.frost`) and their signatures (`.sig`). |
| Releases **`src-<date>`** | The original source files the packages were built from (unchanged upstream tarballs). |
| **`recipes/`** | The build instructions for every package. Changes ArcticOS makes to the upstream build are marked `ArcticOS:` in the recipe. |
| **`frost/`** | frost, the package manager and build tool that reads the recipes. |
| **`LICENSES/`** | Common licence texts (GPL, LGPL, Apache, MPL, …). Every source file also contains its own licence; each package's `license` field names it. |

## Licence, copyright, name and logo

Copyright © 2026 breadisthebestfr-cell. ArcticOS's own work (frost, the recipes, and the `arcticos-*` packages: the look, login screen, boot animation, boot menu theme, sounds, update notifier, settings) is free software under the **GNU GPL, version 3 or later** ([`COPYING`](COPYING)). Everything else is the work of its own authors under its own licence.

**The name "ArcticOS" and the ArcticOS logo are not licensed: all rights reserved.** You may say your work is "based on ArcticOS", but a modified or redistributed system must use its own name and logo and must not present itself as ArcticOS or as made by its author. Unmodified packages may be mirrored as they are. Details: [`NOTICE`](NOTICE).

## Trust

Every package and the package list are signed with ArcticOS's ed25519 key (`frost/etc/keys/arcticos.pub`). frost refuses anything unsigned, badly signed, or with a checksum that doesn't match the signed list, wherever it was downloaded from.

## Using it

On ArcticOS the update notifier checks this repository once a day and nothing is ever installed without the user's say-so. By hand: `sudo frost update`. Undo the last change: `sudo frost rollback`.
