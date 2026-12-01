# Creare mod per Inazuma Eleven Recomp (caricatore universale)

Il caricatore accetta due formati di **dati** (mai codice: niente Python, DLL o EXE; niente trucchi RAM). Condividono ordine di caricamento, validazione e rilevamento dei conflitti. Le mod sono **solo cartelle** (niente `.zip`) e si distribuiscono separatamente dal port, **senza ROM né file del gioco**: solo patch.

## Installare
Copia la cartella `ext_nome` in `launcher_v2/ajustes/mods/` e attivala nella scheda Mod. Si applica al riavvio del gioco. Installa solo mod di cui ti fidi. Le mod esterne usano un salvataggio separato.

## Formato A: `mod.json` (o `manifest.json`)
Operazioni con precondizioni: `bytes`, `piece` (pezzo PackNum), `file`. Campi: `version` (1–3), `id` (= nome cartella), `type: "data"`, `languages`, `operations`; opzionali: `name`, `author`, `description`, `mod_version`, `license`, `game` (`IE1_EUR`), `requires`, `conflicts`, `load_after`. Modello: `launcher_v2/plantillas/ext_plantilla_json`.

## Formato B: `mod.ini` + `files/` (motore NTR)
`mod.ini` con `[mod] name, version, author, description, game = IE1_EUR` e `files/data_iz/...` con il percorso della risorsa; meglio `file.bps` (patch BPS sull'originale). Per le tabelle logiche la patch diventa modifiche di byte **combinabili** con altre mod (stessa dimensione). Niente `overlays/`, nuovi file o `hd/`. Chiavi opzionali: `languages`, `requires`, `conflicts`, `load_after`. Modello: `launcher_v2/plantillas/ext_plantilla_ini`.

## Regole comuni
- Il nome della cartella è l'ID: `ext_` + minuscole, cifre o `_` (max 52).
- **Ordine**: prima `requires` e `load_after`, poi l'ordine di selezione. Modifiche incompatibili agli stessi byte/file o un `conflicts` dichiarato: il gioco **non parte** (dettagli in `roms_l6.log`).
- **Preferisci le patch**: si combinano con altre mod; sostituire un file intero entra in conflitto con ogni altra mod che lo tocca.

## Validare senza ROM
`python validar_mod.py ajustes/mods/ext_mia_mod`. Hash e BPS vengono verificati con la tua ROM all'applicazione.
