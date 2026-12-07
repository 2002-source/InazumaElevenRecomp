# Inazuma Eleven Recomp V2.0.1

[English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md)

> Unofficial fan port. It does NOT include the game: you need your own legal copy of Inazuma Eleven (European DS version).

## What's new in 2.0

Version 2.0 **changes the game engine** compared with 1.0 (which used [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp)). It now runs on NTR-Recomp / NTR-Runtime, the engine of [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) by **matheus2x**, adapted for Inazuma Eleven. The **online mode was removed**; version 1.0 keeps it.

## What's new in 2.0.1

- Fixed the text shown when learning a special move, in all languages.
- Launcher: loading screens with a progress bar, and automatic update check (it asks before installing; set `auto=0` in `ajustes/actualizaciones.cfg` to turn it off).
- The game is compiled on your PC from your own ROM; the package contains no game data.

## Requirements

Windows 10/11 x64, a GPU with OpenGL 4.3, and your own ROM of the game (not included).

## How to play

1. Extract the whole zip into a new folder.
2. Open "Inazuma Eleven Recomp.exe" and follow the first-run screen.
3. Load your ROM from the launcher (Load ROM); it prepares the game data on your PC.
4. Choose language, options and mods in the launcher, then press Play.

## Folders

game: the recompiled game | data: internal launcher resources (do not edit) | licenses: licenses

## Saves

Saves go to game\saves\ie1_eur.sav. Back it up before testing.

## License

GPL-3.0-or-later (includes melonDS); IE3 engine under MIT. See licenses/. Test build, no warranty. Not affiliated with LEVEL-5 or Nintendo. Do not share ROMs, PAKs or saves.

## Credits

- **Dosmildos** ([2002-source](https://github.com/2002-source)) - creator of this port, its mods, tools and launcher.
- Developed with the help of **Claude** (Anthropic).
- [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) by **matheus2x** - the engine this version is based on (NTR-Recomp / NTR-Runtime), MIT licensed. Thank you for the project and the engine.
- [**melonDS**](https://github.com/melonDS-emu/melonDS) - 3D renderer foundations (GPL-3.0-or-later).

_2026-12-07_
