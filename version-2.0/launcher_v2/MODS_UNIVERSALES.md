# IE1-NTR — Cargador universal de mods de datos (U1)

Compatible con la exportación del 29/11/2026 y las fuentes exactas de L21 si se aplicó sin cambios. No requiere registrar nombres de mods externos en la DLL. Conserva el compositor L18, el lanzador, los trucos autorizados y el runtime anterior salvo el aislamiento de savestates. Las pruebas Windows y de juego todavía corresponden a la instalación local.

## Instalar un mod

Colocar la carpeta `ext_nombre` dentro de `launcher_v2/ajustes/mods/`. Debe contener `mod.txt`, `manifest.json`, `payload/*.bin` si hay piezas y opcionalmente `imagen.bmp`, `README.txt`. Activar en Mods; los cambios se aplican al reiniciar el juego. No se ejecuta Python, DLL ni EXE suministrado por el mod. Los recursos de guiones son datos interpretados por el juego, no código nativo; instala únicamente mods de confianza.

Formato v2 (ejemplo ilustrativo, no instalar: los bytes deben ser los reales de la edición):

```json
{
  "version": 2, "id": "ext_ejemplo", "type": "data",
  "languages": ["es"], "requires": [], "conflicts": [],
  "operations": [
    {"op":"bytes","path":"data_iz/logic/en/command.dat","lang":"es","offset":16,"before":"01","after":"02"}
  ]
}
```

`bytes`: parche de tamaño fijo, con precondiciones por byte. `piece`: modificar o agregar una pieza PackNum (tipos 0, 1, 2, 3), ID entero explícito, `before_sha256` (null solo si se agrega), `payload` y `sha256` del nuevo contenido. `file`: sustituir un recurso existente permitido, con hashes anterior/nuevo y payload. `lang` puede ser un idioma de `languages` o `all`; rutas de recursos traducidos se normalizan a `data_iz/.../en/...`, igual que en el sistema original. Dependencias activas obligatorias, orden topológico para mods externos y conflictos declarados o de contenido rechazados; las operaciones externas se componen encima del resultado del compositor heredado. No se amplían tablas de longitud fija ni se cambian IDs de archivos NitroFS o ARM/overlays. El formato L21 v1 sigue siendo aceptado.

## Mod Studio (CLI incluido)

Ejecutar desde `launcher_v2` con Python de CLANG64. Ejemplo:

```
python modstudio_universal.py inventario --idioma es
python modstudio_universal.py exportar --idioma es --destino "D:/IE1Mod/base" "data_iz/logic/en/command.*"
python modstudio_universal.py ids --idioma es data_iz/face2d/fac 30000 39999
```

Copiar los recursos que se van a modificar a `D:/IE1Mod/editados/es/`, conservando sus rutas `data_iz/...`. Si es un banco, incluir ambos PKH/PKB. Generar un mod sin copiar archivos completos de tablas:

```
python modstudio_universal.py crear --base "D:/IE1Mod/base" --editados "D:/IE1Mod/editados" --destino "ajustes/mods/ext_ejemplo" --id ext_ejemplo --nombre "Ejemplo" --idiomas es
```

Para varios idiomas, exportar y editar una carpeta por idioma y pasar `--idiomas en es fr de it`. `--requiere` y `--conflictos` aceptan IDs de mods. El generador reconstruye y verifica los recursos resultantes antes de publicar la carpeta. No sobrescribe destinos existentes. La exportación usa el PAK original importado y las traducciones importadas, no la ROM compuesta. Para mods que dependan de datos ya modificados se necesita proporcionar manualmente esos datos como base de comparación.

`ids` lista candidatos no ocupados en el banco base ni en los mods instalados que se pueden inspeccionar. Las referencias de guiones, rangos que el motor acepta, tablas de personajes y técnicas y recursos generados en tiempo de ejecución requieren validación específica. No hay reasignación automática de IDs persistentes: podría invalidar partidas o referencias. `inventario` informa de las filas con ID cero; no declara que todas sean utilizables. El cargador acepta nuevas piezas y parches de registros dentro de la capacidad actual, no genera modelos 3D ni convierte sprites o técnicas automáticamente. Esas operaciones requieren herramientas de autoría específicas y pruebas de juego.

## Protección de partidas

Al activar al menos un mod externo, la combinación exacta de mods, idioma, voz y hashes de los recursos compuestos obtiene un perfil persistente independiente en `build/cmake-rel/game/saves/mods_universales/<sha256>/`. En el primer uso se copia la partida principal válida (si existe); si no existe se inicia una nueva partida. Se aplica la limpieza heredada únicamente a la copia inicial. Las partidas y savestates de cada perfil se conservan cuando se desactivan los mods. Cambiar el contenido de un mod, su combinación o idioma puede crear un perfil diferente; volver a la combinación exacta recupera el anterior. Sin mods externos se sigue utilizando la partida principal y el comportamiento heredado. La vista previa y la importación de SAV del lanzador siguen referidas a la partida principal; el perfil se anuncia al iniciar. No se borran referencias desconocidas de una partida ni se fusiona automáticamente el progreso entre perfiles. Si se jugó con mods externos en L21 sobre la partida principal, verifica su integridad y recupera una copia previa antes de migrar.

## Diagnóstico

`roms_l6.log` indica conflictos y recursos rechazados; `resultado_L10_mods.json` registra las operaciones, y `arranque_L14.log` identifica el perfil. Los errores impiden iniciar el juego. El instalador crea `resultado_Mods_Universal.json`, logs, copia de fuentes/ejecutables y de SAV, con SHA-256 de los originales. `python test_mods_universal.py` ejecuta las pruebas sintéticas de nuevo, sin ROM. No se certifica el funcionamiento 1:1 en el juego sin probarlo en Windows.
