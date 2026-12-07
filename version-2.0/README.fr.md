# Inazuma Eleven Recomp V2.0.1

[English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md)

> Portage non officiel réalisé par des fans. Le jeu n'est PAS inclus : il faut votre propre copie légale d'Inazuma Eleven (version DS européenne).

## Nouveautés de la 2.0

La version 2.0 **change le moteur du jeu** par rapport à la 1.0 (qui utilisait [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp)). Elle fonctionne désormais avec NTR-Recomp / NTR-Runtime, le moteur de [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) de **matheus2x**, adapté à Inazuma Eleven. Le **mode en ligne a été supprimé** ; la version 1.0 le conserve.

## Nouveautés de la 2.0.1

- Texte corrigé lors de l’apprentissage d’une technique spéciale, dans toutes les langues.
- Lanceur : écrans de chargement avec barre de progression et recherche automatique des mises à jour (demande avant d’installer ; `auto=0` dans `ajustes/actualizaciones.cfg` la désactive).
- Le jeu est compilé sur ton PC à partir de ta propre ROM ; le paquet ne contient aucune donnée du jeu.

## Prérequis

Windows 10/11 x64, un GPU compatible OpenGL 4.3 et votre propre ROM du jeu (non fournie).

## Comment jouer

1. Extrayez tout le zip dans un nouveau dossier.
2. Ouvrez "Inazuma Eleven Recomp.exe" et suivez l'écran de premier lancement.
3. Chargez votre ROM depuis le lanceur (Charger la ROM) ; il prépare les données du jeu sur votre PC.
4. Choisissez la langue, les options et les mods dans le lanceur, puis appuyez sur Jouer.

## Dossiers

game : le jeu recompilé | data : ressources internes du lanceur (ne pas modifier) | licenses : licences

## Sauvegardes

Les sauvegardes sont dans game\saves\ie1_eur.sav. Faites-en une copie avant de tester.

## Licence

GPL-3.0-or-later (inclut melonDS) ; moteur IE3 sous licence MIT. Voir licenses/. Version de test, sans garantie. Aucun lien avec LEVEL-5 ni Nintendo. Ne partagez ni ROM, ni PAK, ni sauvegardes.

## Crédits

- **Dosmildos** ([2002-source](https://github.com/2002-source)) : créateur de ce port, de ses mods, outils et lanceur.
- Développé avec l'aide de **Claude** (Anthropic).
- [**ie3ogre-nds-recomp**](https://github.com/matheus2x/ie3ogre-nds-recomp) de **matheus2x** : le moteur sur lequel repose cette version (NTR-Recomp / NTR-Runtime), sous licence MIT. Merci pour le projet et le moteur.
- [**melonDS**](https://github.com/melonDS-emu/melonDS) : base du rendu 3D (GPL-3.0-or-later).

_2026-12-07_
