# Making mods for Inazuma Eleven Recomp (universal loader)

The loader accepts two **data** formats (never code: no Python, DLL or EXE; no RAM cheats). Both share load order, validation and conflict detection. Mods are **folders only** (no `.zip`) and are distributed separately from the port, **without the ROM or game files**: patches only.

## Install
Copy the `ext_name` folder into `launcher_v2/ajustes/mods/` and enable it in the Mods tab. It applies when the game restarts. Install only mods you trust. External mods use a separate save.

## Format A: `mod.json` (or `manifest.json`)
Operations with preconditions: `bytes` (fixed-size patch in tables), `piece` (PackNum piece), `file` (replace a resource). Fields: `version` (1–3), `id` (= folder name), `type: "data"`, `languages`, `operations`; optional: `name`, `author`, `description`, `mod_version`, `license`, `game` (`IE1_EUR`), `requires`, `conflicts`, `load_after`. Template: `launcher_v2/plantillas/ext_plantilla_json`. Operation details: `launcher_v2/MODS_UNIVERSALES.md` (Spanish).

## Format B: `mod.ini` + `files/` (NTR engine)
```
ext_my_mod/
  mod.ini           [mod] name, version, author, description, game = IE1_EUR
  files/data_iz/...  the game's resource path; prefer `file.bps` (BPS patch over the original)
```
For logical tables (e.g. `command.dat`) the patch becomes byte changes that **merge** with other mods' changes; the size must stay the same. Other resources are replaced whole. `overlays/`, new files and `hd/` (ignored) are not supported. Optional keys of this loader: `languages`, `requires`, `conflicts`, `load_after`. Template: `launcher_v2/plantillas/ext_plantilla_ini`.

## Common rules
- The folder name is the ID: `ext_` + lowercase letters, digits or `_` (max 52).
- **Order**: dependencies (`requires`) and `load_after` first, then selection order. If two mods change the same bytes or file incompatibly, or a `conflicts` is declared, the game **does not start** and the reason is in `roms_l6.log`.
- **Prefer patches** (`bytes`, `piece` or `.bps`): they combine with other mods; whole-file replacement clashes with any other mod touching that file.
- No new NitroFS files, no ARM code or overlay changes.

## Validate without a ROM
```
python validar_mod.py ajustes/mods/ext_my_mod
```
Checks structure, paths, formats and rules. Hashes and BPS are verified against your ROM when the mod is applied. Self-tests: `python test_mods_universal.py` and `python test_mods_ini.py`.
