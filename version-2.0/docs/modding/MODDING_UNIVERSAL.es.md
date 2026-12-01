# Crear mods para Inazuma Eleven Recomp (cargador universal)

El cargador acepta dos formatos de **datos** (nunca código: sin Python, DLL ni EXE; sin trucos de RAM) y ambos comparten orden de carga, validación y detección de conflictos. Los mods son **solo carpetas** (no `.zip`) y se distribuyen aparte del port, **sin la ROM ni archivos del juego**: solo parches.

## Instalar
Copia la carpeta `ext_nombre` en `launcher_v2/ajustes/mods/` y actívala en la pestaña Mods. Se aplica al reiniciar el juego. Instala solo mods de confianza. Los mods externos usan una partida independiente.

## Formato A: `mod.json` (o `manifest.json`)
Operaciones con comprobación previa: `bytes` (parche de tamaño fijo en tablas), `piece` (pieza PackNum), `file` (sustituir un recurso). Campos: `version` (1–3), `id` (= nombre de la carpeta), `type: "data"`, `languages`, `operations`; opcionales: `name`, `author`, `description`, `mod_version`, `license`, `game` (`IE1_EUR`), `requires`, `conflicts`, `load_after`. Plantilla: `launcher_v2/plantillas/ext_plantilla_json`. Detalle de operaciones: `launcher_v2/MODS_UNIVERSALES.md`.

## Formato B: `mod.ini` + `files/` (motor NTR)
```
ext_mi_mod/
  mod.ini           [mod] name, version, author, description, game = IE1_EUR
  files/data_iz/...  la ruta del recurso del juego; mejor `archivo.bps` (parche BPS sobre el original)
```
Para tablas lógicas (p. ej. `command.dat`) el parche se convierte en cambios de bytes que se **combinan** con los de otros mods; el tamaño debe ser igual. Para otros recursos se sustituye el archivo completo. No se admiten `overlays/`, archivos nuevos ni `hd/` (se ignora). Claves opcionales de este cargador: `languages`, `requires`, `conflicts`, `load_after`. Plantilla: `launcher_v2/plantillas/ext_plantilla_ini`.

## Reglas comunes
- El nombre de la carpeta es el ID: `ext_` + minúsculas, números o `_` (máx. 52).
- **Orden**: dependencias (`requires`) y `load_after` primero; después, el orden de selección. Si dos mods cambian los mismos bytes o el mismo archivo de forma incompatible, o hay un `conflicts` declarado, el juego **no arranca** y el motivo queda en `roms_l6.log`.
- **Prefiere parches** (`bytes`, `piece` o `.bps`): se pueden combinar con otros mods; el reemplazo de archivo completo choca con cualquier otro mod que toque ese archivo.
- No se pueden crear archivos nuevos del NitroFS ni cambiar código ARM/overlays.

## Validar sin ROM
```
python validar_mod.py ajustes/mods/ext_mi_mod
```
Comprueba estructura, rutas, formatos y reglas. Los hashes y BPS se verifican contra tu ROM al aplicar el mod. Pruebas internas: `python test_mods_universal.py` y `python test_mods_ini.py`.
