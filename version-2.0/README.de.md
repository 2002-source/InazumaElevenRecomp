# Inazuma Eleven Recomp V2.0.1

[English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md)

> Inoffizieller Fan-Port. Das Spiel ist NICHT enthalten: Du brauchst deine eigene legale Kopie von Inazuma Eleven (europäische DS-Version).

## Neu in 2.0

Version 2.0 **wechselt die Spiel-Engine** gegenüber 1.0 (die [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp) nutzte). Sie läuft jetzt auf NTR-Recomp / NTR-Runtime, der Engine von [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) von **matheus2x**, angepasst für Inazuma Eleven. Der **Online-Modus wurde entfernt**; Version 1.0 behält ihn.

## Neu in 2.0.1

- Der Text beim Erlernen einer Spezialtechnik wurde in allen Sprachen korrigiert.
- Launcher: Ladebildschirme mit Fortschrittsbalken und automatische Update-Suche (fragt vor der Installation; `auto=0` in `ajustes/actualizaciones.cfg` schaltet sie aus).
- Das Spiel wird auf deinem PC aus deiner eigenen ROM kompiliert; das Paket enthält keine Spieldaten.

## Voraussetzungen

Windows 10/11 x64, eine GPU mit OpenGL 4.3 und deine eigene ROM des Spiels (nicht enthalten).

## So spielst du

1. Entpacke das gesamte Zip in einen neuen Ordner.
2. Öffne "Inazuma Eleven Recomp.exe" und folge dem Startbildschirm.
3. Lade deine ROM im Launcher (ROM laden); er bereitet die Spieldaten auf deinem PC vor.
4. Wähle Sprache, Optionen und Mods im Launcher und drücke Spielen.

## Ordner

game: das rekompilierte Spiel | data: interne Launcher-Ressourcen (nicht ändern) | licenses: Lizenzen

## Spielstände

Spielstände liegen in game\saves\ie1_eur.sav. Sichere sie vor dem Testen.

## Lizenz

GPL-3.0-or-later (enthält melonDS); IE3-Engine unter MIT. Siehe licenses/. Testversion ohne Gewähr. Keine Verbindung zu LEVEL-5 oder Nintendo. Teile keine ROMs, PAKs oder Spielstände.

## Danksagung

- **Dosmildos** ([2002-source](https://github.com/2002-source)): Ersteller dieses Ports, seiner Mods, Werkzeuge und des Launchers.
- Entwickelt mit Hilfe von **Claude** (Anthropic).
- [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) von **matheus2x**: die Engine, auf der diese Version basiert (NTR-Recomp / NTR-Runtime), unter MIT-Lizenz. Danke für Projekt und Engine.
- [**melonDS**](https://github.com/melonDS-emu/melonDS): Grundlage des 3D-Renderers (GPL-3.0-or-later).

_2026-12-07_
