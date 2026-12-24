# Game Library

The well-known games, ready made. Press Add and the egg is in your panel. No more hunting for egg files.

Made by [Zrzur](https://zrzur.com), part of [Byteprint](https://github.com/byteprinthq): extensions and a new look for Pterodactyl v2.

![The Game Library with one card for each game](art/page.webp)

## What you get

A page "Game Library" under Admin:

- **One card for each game**, the famous ones first, with a picture drawn by us, a search and groups: survival, shooters, building, racing, voice, bots and
  apps, web, databases and more. 328 eggs in 242 cards, all packed with the extension: the page needs no internet.
- **Kinds of a game** inside its card: Minecraft has 48 (Paper, Vanilla, Purpur, Fabric, Forge, NeoForge, Bedrock, Velocity and more), Rust, ARK,
  Counter-Strike and others have theirs. Each says in one sentence for whom it is right, and one is recommended to start with.
- **What a game needs**, before you add it: suggested memory and disk (our suggestion, not the maker's figure), ports, processor kind, what you have to fill
  in, and in plain words when an account, a key or a licence is needed. Nothing is ever accepted for you.
- **What was checked** for each egg: is its container image in the registry, is its start line complete, did the download files in its script answer, and
  whether we installed and started it on a test server. What we did not check says so.
- **Where it comes from**: the collection, the exact commit, the author, the licence, the SHA-256, and the installation script to read.
- **In your panel** counts the games whose egg your panel has, whether the library added it or you had it already, with a link to the egg.
- **Add** goes through the panel's own egg importer and sets the tags the panel and our other extensions know. It always makes a new egg. An egg you already
  have is never touched; the page says it is there, and you can add a second copy if you want one.
- **Updates that keep your work.** A newer release of this extension may bring a newer egg. You see every difference first. What only the library changed is
  taken, what you changed stays unless you tick it, and the last update can be taken back.
- **Create a server now**: a short card with owner, node, memory, disk and CPU. Ports are picked for you, the egg's port settings get those numbers, and
  the panel creates the server its own way. It is installed, not started.
- **Works with**: which of your installed extensions are made for that game (from their `plans.json`).

## Every feature in pictures

### Find a game

Search by name or choose a group. Every card says what the game needs.

![The search for voice with four cards](art/search.webp)

### Choose the kind

A game with several kinds shows them in one list, each with a sentence about whom it suits. One is recommended to start with.

![The kinds of Minecraft, with Paper recommended](art/kinds.webp)

### Read before you add it

What the game needs, what was checked, what installing downloads, where the egg comes from and which of your extensions work with it.

![The details of Valheim with its needs, checks, downloads and source](art/details.webp)

### See what your panel has

In your panel shows the games whose egg you have already.

![The seven games whose egg the panel has](art/mine.webp)

### In Arabic and on a phone

<img src="art/arabic.webp" width="66%" alt="The Game Library in Arabic, from right to left"> <img src="art/phone.webp" width="26%" alt="The Game Library on a phone">

## Install

    byp install https://github.com/byteprinthq/library

You need Pterodactyl v2 and [byp](https://github.com/byteprinthq/byteprint). Without byp: take the `.byp` file from a release, rename it to `.pteroext` and upload it
under Admin, Extensions.

Seven languages: English, Arabic, German, French, Spanish, Russian, Chinese. The panel takes the word in its menu from the package, so that one stays
English unless the extension [Languages](https://github.com/byteprinthq/languages) is installed.

## Rights and data

Administrators only. The extension keeps one table (`librx_added`): which egg it added, from which file, and how it looked then. Every change is in the
activity log. Removing the extension drops that table; the eggs and servers stay.

The panel and the page call nothing outside. Installing a server downloads what the egg's script says, from the addresses shown on the page, and pulls its
container image.

## The list and its licences

The eggs come from the public collections of [Pterodactyl](https://github.com/pterodactyl) and [Pelican](https://github.com/pelican-eggs), all under the MIT
licence. Their files are packed unchanged (but for the few under Changes below), each with the commit it was taken from and its SHA-256; the licence texts are in `catalog/licences/`. One egg
(Static website) is our own. The collections contain no nginx egg.

Renew the list for a release with clones of the collections in one folder:

    python -I scripts/renew.py <folder> --commit --registry --addresses

It takes nothing into the list that the panel would refuse or whose download file is gone, and writes why into `catalog/left-out.json`. Read the warnings it
keeps in `catalog/catalog.json` before releasing: it looks for downloads piped into a shell, hidden commands, connections opened back, coin miners, removal
of the whole system, access to the container host, sudo, paste sites, bare IP addresses, unchecked certificates, plain http, cron entries and web hooks.

## Changes we made to eggs

Some eggs did not work, or would not with the newest version of their program. We changed one thing in each, keep the author and licence, and the page says so:

- Redis 5, 6, 7: one `redis-cli ping` added to the start command, or the panel shows Starting for ever.
- Node.js: the start command sent every JavaScript file to the TypeScript runner, which crashed. One condition corrected.
- A newer runtime made the first choice, because the newest version of the program asks for it: Forge, NeoForge, Velocity, Arclight, Quilt, Spigot,
  VanillaCord, Purpur-Geyser-Floodgate, TShock, Mindustry, Reposilite, Clusterio, Muse, KSP LMP. TShock and Mindustry were started this way; the others
  were read from what their makers publish, not run.
- Zrzur is the only messenger this extension names or offers. 14 bots made for another chat service are not in the list; in their place there is an egg
  of our own, Zrzur Bot (Node.js, the official library @zrzur/sdk), and the optional settings for that service were left out of The Isle, Eco and PhantomBot.
- Luanti: the script could not find the game to download, and the panel never saw it start. Both corrected.
- Waterfall, Travertine, Folia: PaperMC closed the address their scripts ask; they use the new one. Meilisearch starts on a newer system image.
- TeamSpeak: two eggs accepted the maker's licence in the start command, two more as the value of the setting. Nothing is accepted now.
- Left out because they did not come up when we started them: RabbitMQ and Uptime Kuma (the newest version needs a newer runtime than they offer).
- Public server lists are off for a new server (26 eggs, for example Valheim, OpenTTD, Teeworlds, Luanti, Squad). The owner turns it on under Startup.
  Games that always tell a list of their maker's and have no setting for it are as their makers ship them.

## Started on a real server

Redis 7, Node.js (on the Node 22 image), Python (on 3.12), MariaDB, PostgreSQL 16, Mumble, TShock, Mindustry, Teeworlds, OpenTTD Server, Velocity, Waterfall, Travertine, BungeeCord, Luanti, Lavalink, Redis 5, Redis 6, Meilisearch, Gitea, Rust (your own program), Static website.
Every other egg in the list was not started by us.

Eggs that ask you to accept something before they run: every Minecraft server egg (Mojang's EULA, asked by the panel; proxies do not), TeamSpeak
(the maker's licence). Eggs that need an account or a key: see the line "Before you add it" on each.

## Checking the list without starting it

    python -I scripts/check.py

asks every download address it can put together, with the egg's own default values, and reads which runtime the newest version needs where the makers
publish it (Mojang, PaperMC, the class version inside a jar, the runtime file of a .NET archive, the engines line of a Node project). Last run: addresses
answered for 274 eggs and could not all be asked for 54; the runtime was checked for 27 and not for the other 301. Two eggs whose files are gone were
left out (Hexxit, HogWarp).

## Remove it

    byp remove library

## Tests

    bash tests/run.sh <panel>            # list, words, units, catalogue, routes; ends non-zero if anything is wrong
    bash tests/real.sh <panel> <slug>... # add, install and start on a test server, then take away

## Limits

- Only the twenty-two above were run. Two of them had gone stale because they download the newest version, so others that do the same may have too.
- The list's memory and disk figures are our suggestion, not the makers'.
- A container image is asked for in its registry, not pulled. Download addresses are checked only where the script writes them out in full (115 of the eggs build
  them from variables, and the page says nothing was checked there).
- The pictures of the famous games are our own scenes; the other games get a scene made from their name, by group.
- Games that need an account, a key or a licence (Mojang's EULA, a Steam account, a FiveM key) still need it. Nothing is accepted for you.
- The collections contain no nginx egg.
- Choosing an owner for a new server searches and shows at most 20 people at a time.

## Made by Zrzur

This is part of [Byteprint](https://github.com/byteprinthq), a volunteer project by [Zrzur](https://zrzur.com), the open-source group chat for friends and communities.
Questions and wishes: the issues here, or the [Zrzur server](https://zrzur.cc/zrzur).

## Licence

[PolyForm Perimeter 1.0.0](LICENSE). Copyright (c) 2026 [Zrzur](https://zrzur.com). In plain words (the licence itself is what counts):

- You may use it for free, also on a panel you earn money with.
- You may read the code, change it for yourself, and send changes back.
- You may not sell it, sell a changed version, or offer something in its place, not even for free.
- The notice with our name stays in every copy.
- Parts that came from others keep their own licence. They are named in the file.

The source is open to read; it is not "open source" in the sense of the Open Source Initiative, because of the third point.
