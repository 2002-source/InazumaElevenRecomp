# Inazuma Eleven Recomp V2.0.1

[English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md)

> Port no oficial hecho por fans. NO incluye el juego: necesitas tu propia copia legal de Inazuma Eleven (versión europea de DS).

## Novedades de la 2.0

La versión 2.0 **cambia el motor del juego** respecto a la 1.0 (que usaba [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp)). Ahora funciona con NTR-Recomp / NTR-Runtime, el motor de [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) de **matheus2x**, adaptado a Inazuma Eleven. El **modo online fue removido**; la versión 1.0 lo conserva.

## Novedades de la 2.0.1

- Corregido el texto de aprender una supertécnica, en todos los idiomas.
- Lanzador: pantallas de carga con barra de progreso y búsqueda automática de actualizaciones (pregunta antes de instalar; pon `auto=0` en `ajustes/actualizaciones.cfg` para desactivarla).
- El juego se compila en tu PC con tu propia ROM; el paquete no contiene datos del juego.

## Requisitos

Windows 10/11 x64, una GPU con OpenGL 4.3 y tu propia ROM del juego (no incluida).

## Cómo jugar

1. Descomprime todo el zip en una carpeta nueva.
2. Abre "Inazuma Eleven Recomp.exe" y sigue la pantalla de primera vez.
3. Carga tu ROM desde el lanzador (Cargar ROM); prepara los datos del juego en tu PC.
4. Elige idioma, opciones y mods en el lanzador y pulsa Jugar.

## Carpetas

game: el juego recompilado | data: recursos internos del lanzador (no tocar) | licenses: licencias

## Partidas

Las partidas se guardan en game\saves\ie1_eur.sav. Haz una copia antes de probar.

## Licencia

GPL-3.0-or-later (incluye melonDS); motor de IE3 bajo MIT. Ver licenses/. Versión de pruebas, sin garantía. Sin afiliación con LEVEL-5 ni Nintendo. No compartas ROM, PAK ni partidas.

## Créditos

- **Dosmildos** ([2002-source](https://github.com/2002-source)): creador de este port, sus mods, herramientas y lanzador.
- Desarrollado con la ayuda de **Claude** (Anthropic).
- [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) de **matheus2x**: el motor en el que se basa esta versión (NTR-Recomp / NTR-Runtime), con licencia MIT. Gracias por el proyecto y por el motor.
- [**melonDS**](https://github.com/melonDS-emu/melonDS): base del renderizador 3D (GPL-3.0-or-later).

_2026-12-07_
