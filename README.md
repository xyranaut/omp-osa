# Open San Andreas for open.mp

[Open San Andreas](https://libertycity.net/files/gta-san-andreas/97979-open-san-andreas-interiors-in-the-style.html)'s
interiors and furniture as server-side objects on an open.mp (or SA-MP 0.3.7) server. Everything is placed and removed
by the server: players install nothing and download nothing.

## Release

**v1.0.7** (`osa-omp-1.0.7.zip`), made from Open San Andreas 1.0.7 (HOTFIX):

- `filterscripts/osa.pwn` and `osa.amx`

It goes into the server folder only:

1. Copy `filterscripts/osa.amx` into the server's `filterscripts` folder.
2. Install the [streamer plugin](https://github.com/samp-incognito/samp-streamer-plugin).
3. On open.mp, add `"osa"` to `config.json`'s `pawn.side_scripts`. On SA-MP, add `osa` to the `filterscripts` line
   of `server.cfg`.

## What the filterscript does

- Places the 3,416 objects OSA puts in the world (`OSA.ipl`, `osa_houses.ipl`) that are the game's own models:
  furniture, fittings and interior pieces.
- Makes OSA's changes to the game's own map (its `OSAScripts.ini` `[Map]`), for each player who joins:
  - The 45 doors, trees, lamps and other objects OSA moves out of its rooms are removed where they stood. The 19 that
    OSA moves rather than sinks are placed where it puts them.
  - The 10 street buildings OSA rebuilds are removed, with their far-away versions (20 models), so the rooms behind
    them can be entered. Define `OSA_REMOVE_BUILDINGS 0` to keep them.

Not included, because these would need players' games changed:

- OSA's own new models: its rebuilt facades and room shells (512 objects), which reach players only as custom-model
  downloads.
- The entrance markers OSA removes.
- Its mirrors, the rain stopping under roofs, and its lighting and occluder changes.
- The scripts of its plugin (OSAScripts.asi): shops and missions in multiplayer run on the server's own scripts.

## Making it yourself

```sh
python3 tools/osa2omp.py "/path/to/OSA" "/path/to/GTA San Andreas" out
```

- `/path/to/OSA`: the `OSA` folder from the Open San Andreas archive (the one with `OSAScripts.ini`).
- `/path/to/GTA San Andreas`: your game folder (for the far-away versions of the buildings OSA rebuilds).

It writes `out/filterscripts/osa.pwn`. Compile it with the server's Pawn compiler and the streamer include.

## Credits

Open San Andreas is by the **OSA Team and andre500**: Nellsen, VirusMS, andre500, Chel555, Camarov.Denis, xXx2o1o,
Goldfish, Green Goblin, Emsi_Gronson and oglock2018. The 2026 release is by andre500 and VirusMS, with thanks to Vinyl
Scratch, NightMar, Mefisto, SergeDV, GTA_Masters19, little_idiot, alex59, tachionic, bashmak, vladislav87, Wolf66 and
everyone at LibertyCity.net. Support them on their Patreon (linked from the mod's page).

Grand Theft Auto: San Andreas is Rockstar Games' and Take-Two Interactive's.
