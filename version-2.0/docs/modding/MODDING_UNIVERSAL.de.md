# Mods für Inazuma Eleven Recomp erstellen (universeller Lader)

Der Lader akzeptiert zwei **Daten**-Formate (nie Code: kein Python, keine DLL/EXE; keine RAM-Cheats). Beide teilen Ladereihenfolge, Validierung und Konflikterkennung. Mods sind **nur Ordner** (keine `.zip`) und werden getrennt vom Port verteilt, **ohne ROM oder Spieldateien**: nur Patches.

## Installieren
Ordner `ext_name` nach `launcher_v2/ajustes/mods/` kopieren und im Reiter Mods aktivieren. Wirkt nach Neustart des Spiels. Nur vertrauenswürdige Mods installieren. Externe Mods nutzen einen eigenen Spielstand.

## Format A: `mod.json` (oder `manifest.json`)
Operationen mit Vorbedingungen: `bytes`, `piece` (PackNum-Stück), `file`. Felder: `version` (1–3), `id` (= Ordnername), `type: "data"`, `languages`, `operations`; optional: `name`, `author`, `description`, `mod_version`, `license`, `game` (`IE1_EUR`), `requires`, `conflicts`, `load_after`. Vorlage: `launcher_v2/plantillas/ext_plantilla_json`.

## Format B: `mod.ini` + `files/` (NTR-Engine)
`mod.ini` mit `[mod] name, version, author, description, game = IE1_EUR` und `files/data_iz/...` mit dem Ressourcenpfad; besser `datei.bps` (BPS-Patch über dem Original). Bei logischen Tabellen wird der Patch zu Byte-Änderungen, die sich mit anderen Mods **zusammenführen** lassen (gleiche Größe). Keine `overlays/`, neuen Dateien oder `hd/`. Optionale Schlüssel: `languages`, `requires`, `conflicts`, `load_after`. Vorlage: `launcher_v2/plantillas/ext_plantilla_ini`.

## Gemeinsame Regeln
- Der Ordnername ist die ID: `ext_` + Kleinbuchstaben, Ziffern oder `_` (max. 52).
- **Reihenfolge**: zuerst `requires` und `load_after`, dann Auswahlreihenfolge. Unvereinbare Änderungen an denselben Bytes/Dateien oder ein deklariertes `conflicts`: das Spiel **startet nicht** (Details in `roms_l6.log`).
- **Patches bevorzugen**: sie lassen sich mit anderen Mods kombinieren; ein Ersetzen ganzer Dateien kollidiert mit jedem anderen Mod an dieser Datei.

## Ohne ROM prüfen
`python validar_mod.py ajustes/mods/ext_mein_mod`. Hashes und BPS werden beim Anwenden gegen deine ROM geprüft.
