# IE1-NTR: licencias

IE1-NTR combina:

- **Motor de IE3** (`ie3ogre-nds-recomp`, de matheus2x): licencia MIT, ver `LICENSE`.
  Se conserva el aviso de autor. Los cambios para Inazuma Eleven 1 (EU) están marcados
  con "IE1-NTR" en el código.
- **melonDS** (renderizador 3D por GPU, `runtime/vendor/melonds` y
  `runtime/src/melonds_compute`): GPL-3.0-or-later, Copyright 2016-2024 melonDS team,
  con las adaptaciones del runner ndsrecomp (ver `runtime/vendor/melonds/patches/README.md`).

Como el programa enlaza código GPL, el ejecutable resultante se distribuye bajo la
GPL-3.0-or-later. El código MIT del motor de IE3 es compatible con ello.

No se incluyen ni se distribuyen la ROM, partidas ni datos del juego.
