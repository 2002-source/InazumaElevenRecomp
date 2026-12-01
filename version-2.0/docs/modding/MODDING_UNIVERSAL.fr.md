# Créer des mods pour Inazuma Eleven Recomp (chargeur universel)

Le chargeur accepte deux formats de **données** (jamais de code : ni Python, ni DLL, ni EXE ; pas de cheats RAM). Ils partagent l'ordre de chargement, la validation et la détection de conflits. Les mods sont **uniquement des dossiers** (pas de `.zip`) et se distribuent séparément du port, **sans la ROM ni fichiers du jeu** : seulement des patchs.

## Installer
Copie le dossier `ext_nom` dans `launcher_v2/ajustes/mods/` et active-le dans l'onglet Mods. Il s'applique au redémarrage du jeu. N'installe que des mods de confiance. Les mods externes utilisent une sauvegarde séparée.

## Format A : `mod.json` (ou `manifest.json`)
Opérations avec préconditions : `bytes`, `piece` (pièce PackNum), `file`. Champs : `version` (1–3), `id` (= nom du dossier), `type: "data"`, `languages`, `operations` ; optionnels : `name`, `author`, `description`, `mod_version`, `license`, `game` (`IE1_EUR`), `requires`, `conflicts`, `load_after`. Modèle : `launcher_v2/plantillas/ext_plantilla_json`.

## Format B : `mod.ini` + `files/` (moteur NTR)
`mod.ini` avec `[mod] name, version, author, description, game = IE1_EUR`, et `files/data_iz/...` avec le chemin de la ressource ; préfère `fichier.bps` (patch BPS sur l'original). Pour les tables logiques le patch devient des changements d'octets **fusionnables** avec d'autres mods (même taille). Pas d'`overlays/`, de nouveaux fichiers ni de `hd/`. Clés optionnelles : `languages`, `requires`, `conflicts`, `load_after`. Modèle : `launcher_v2/plantillas/ext_plantilla_ini`.

## Règles communes
- Le nom du dossier est l'ID : `ext_` + minuscules, chiffres ou `_` (max 52).
- **Ordre** : `requires` et `load_after` d'abord, puis l'ordre de sélection. Deux mods incompatibles sur les mêmes octets/fichier, ou un `conflicts` déclaré : le jeu **ne démarre pas** (détails dans `roms_l6.log`).
- **Préfère les patchs** : ils se combinent avec d'autres mods ; le remplacement complet d'un fichier entre en conflit avec tout autre mod qui le touche.

## Valider sans ROM
`python validar_mod.py ajustes/mods/ext_mon_mod`. Les hachages et les BPS sont vérifiés avec ta ROM à l'application.
