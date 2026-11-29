# Open San Andreas for open.mp

[Open San Andreas](https://libertycity.net/files/gta-san-andreas/97979-open-san-andreas-interiors-in-the-style.html)'s
interiors and furniture as server-side objects on an open.mp server: the rooms, fittings and furniture OSA places in
Los Santos, streamed to every player.

This repository holds the converter only. You run it on your own OSA download and your own copy of the game; no OSA
or Rockstar files are in it.

## Releases

Two ready-made builds, made from Open San Andreas 1.0.7 (HOTFIX):

| Release | For | Contents |
| --- | --- | --- |
| **0.3.7** (`osa-omp-0.3.7.zip`) | SA-MP 0.3.7 clients, or open.mp without custom models | `filterscripts/osa_nodl.pwn` and `.amx`: OSA's furniture and fittings (3,416 objects, the game's own models), without its new rooms |
| **DL** (`osa-omp-dl.zip`) | open.mp, or SA-MP 0.3.DL | `filterscripts/osa.pwn` and `.amx` (all 3,928 objects), `models/osa` (OSA's 268 models with their collisions), `models/artconfig.txt` |

Both need the streamer plugin on the server. The DL release carries OSA's models and some of the game's texture
dictionaries, so it stays in this private repository.

## Making the server files

```sh
python3 tools/osa2omp.py "/path/to/OSA" "/path/to/GTA San Andreas" out
```

- `/path/to/OSA`: the `OSA` folder from the Open San Andreas archive (the one with `OSA.txt`).
- `/path/to/GTA San Andreas`: your game folder (some OSA models use the game's own texture dictionaries).
- `out`: the folder the server files are written to.

It writes:

| File | What it is |
| --- | --- |
| `out/models/osa/*.dff`, `*.txd` | OSA's 268 models, each with its collision embedded (open.mp's custom models take it from the DFF) |
| `out/models/artconfig.txt` | an `AddSimpleModel` line per model, numbered `-<OSA's id>` |
| `out/filterscripts/osa.pwn` | the filterscript placing OSA's 3,928 objects (with the custom models) |
| `out/filterscripts/osa_nodl.pwn` | the same with the game's own models only: 3,416 objects, for SA-MP 0.3.7 clients |

## Installing on the server

1. Copy `out/models/osa` into the server's `models` folder, and add the lines of `out/models/artconfig.txt` to its
   `models/artconfig.txt`.
2. Copy `out/filterscripts/osa.pwn` into `filterscripts`, compile it (it needs the
   [streamer plugin](https://github.com/samp-incognito/samp-streamer-plugin) and its include), and add `osa` to
   `config.json`'s `pawn.side_scripts` (or `filterscripts` in `server.cfg`).
3. Players download the models when they join (about 150 MB, once).

## What it takes, and what it doesn't

Taken: everything OSA places in the world (`OSA.ipl`, `osa_houses.ipl`). The game's own models among them, such as
shelves, chairs and interior pieces, are placed as they are. OSA's new models become custom models.

Not taken:

- OSA's changes to the game's own buildings.
- Its mirrors, the rain stopping under roofs, and its interior lighting.
- The scripts of its plugin (OSAScripts.asi), such as shopkeepers and missions inside the buildings. In multiplayer,
  shops run on the server's own scripts.

## Credits

Open San Andreas is by the **OSA Team and andre500**: Nellsen, VirusMS, andre500, Chel555, Camarov.Denis, xXx2o1o,
Goldfish, Green Goblin, Emsi_Gronson and oglock2018. The 2026 release is by andre500 and VirusMS, with thanks to Vinyl
Scratch, NightMar, Mefisto, SergeDV, GTA_Masters19, little_idiot, alex59, tachionic, bashmak, vladislav87, Wolf66 and
everyone at LibertyCity.net. Support them on their Patreon (linked from the mod's page).

Grand Theft Auto: San Andreas is Rockstar Games' and Take-Two Interactive's.
