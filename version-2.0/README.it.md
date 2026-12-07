# Inazuma Eleven Recomp V2.0.1

[English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md)

> Port non ufficiale realizzato da fan. Il gioco NON è incluso: serve la tua copia legale di Inazuma Eleven (versione DS europea).

## Novità della 2.0

La versione 2.0 **cambia il motore di gioco** rispetto alla 1.0 (che usava [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp)). Ora funziona con NTR-Recomp / NTR-Runtime, il motore di [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) di **matheus2x**, adattato a Inazuma Eleven. La **modalità online è stata rimossa**; la versione 1.0 la mantiene.

## Novità della 2.0.1

- Corretto il testo mostrato quando si impara una supertecnica, in tutte le lingue.
- Launcher: schermate di caricamento con barra di avanzamento e ricerca automatica degli aggiornamenti (chiede prima di installare; `auto=0` in `ajustes/actualizaciones.cfg` la disattiva).
- Il gioco viene compilato sul tuo PC dalla tua ROM; il pacchetto non contiene dati del gioco.

## Requisiti

Windows 10/11 x64, una GPU con OpenGL 4.3 e la tua ROM del gioco (non inclusa).

## Come giocare

1. Estrai tutto lo zip in una cartella nuova.
2. Apri "Inazuma Eleven Recomp.exe" e segui la schermata di primo avvio.
3. Carica la tua ROM dal launcher (Carica ROM); prepara i dati del gioco sul tuo PC.
4. Scegli lingua, opzioni e mod nel launcher e premi Gioca.

## Cartelle

game: il gioco ricompilato | data: risorse interne del launcher (non modificare) | licenses: licenze

## Salvataggi

I salvataggi sono in game\saves\ie1_eur.sav. Fanne una copia prima di provare.

## Licenza

GPL-3.0-or-later (include melonDS); motore IE3 sotto MIT. Vedi licenses/. Versione di prova, senza garanzie. Nessun legame con LEVEL-5 o Nintendo. Non condividere ROM, PAK o salvataggi.

## Crediti

- **Dosmildos** ([2002-source](https://github.com/2002-source)): creatore di questo port, dei suoi mod, strumenti e launcher.
- Sviluppato con l'aiuto di **Claude** (Anthropic).
- [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) di **matheus2x**: il motore su cui si basa questa versione (NTR-Recomp / NTR-Runtime), con licenza MIT. Grazie per il progetto e per il motore.
- [**melonDS**](https://github.com/melonDS-emu/melonDS): base del renderer 3D (GPL-3.0-or-later).

_2026-12-07_
