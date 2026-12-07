#!/usr/bin/env python3
"""
Mod 'Fichajes imposibles': jugadores que normalmente no se pueden fichar. Se buscan con
Nelly como cualquier fichaje, pero te esperan en un sitio especial y antes de unirse te
retan a una pachanga. Primero: Byron Love (Nelly > por equipo > Zeus), que te espera en
lo alto de la Torre (mapa mr02b13). NO toca la ROM: lee tus archivos y escribe
mods/fichajes_imposibles/.

  python scripts/crear_fichajes_imposibles.py

Como fichan los jugadores en el juego (estados del usuario del 2026-11-21 y su documento
del hackroom, MOD003 F37):
  - logic/en/usearch.dat (uno por idioma, ordenado por nombre): registros de 56 bytes con
    la unidad en +42. +44 = FF -> no sale en la busqueda (asi estan Byron, King, Siddon...).
    Si no, +44 es su "rango" de fichaje: el nivel que muestra la lista de Nelly es
    logic/HeadhuntData.dat[rango - 1] (ov15 0x02160A40; tabla de 120 entradas
    (nivel, coste), la ultima de nivel 40). +52 (u32) = su guion de fichaje.
  - Al elegirlo con Nelly: variable 0x10016 = unidad, 0x10027 = ese nivel, 0x1001B = 3
    ("fichaje pendiente") y se apunta su guion. El guion (eve 1001xxxx) hace el resto:
      funcion 2 (8192 -> 4131): Nelly dice "le he dicho que te espere en <sitio>";
      funciones 5 y 6 (4119): en el mapa del sitio (0x7011 con su nombre) lo coloca;
      funcion 7 (4116): al hablar con el, su frase, Si/No y la llamada 0x2000 (a su
        funcion 1: Charactor, Name, Lv, EventNo, EventFlag, MatchRevenge) que lo ficha.

Como se lanza una pachanga (estados del usuario del 2026-11-21, encuentro en el mapa):
  - Instruccion 0x4046 [n]: juega el partido n de logic/en/games.dat (registros de 48
    bytes, n * 48). Lo usan las pachangas de la historia (4046 [49]...) y los encuentros
    del mapa (4046 [<sorteado por 0x4075 en rpgencount.dat>]). Antes: 0x4058 [4] y
    0x7001 [0x1001F, 1] (encuentro), despues 0x4016 [2].
  - games.dat: +0 equipo (logic/en/team.pkb, registros de 320 bytes por id), +2/+3
    nivel (+2 = 1: nivel fijo +3; el juego le suma 1 o 2 a cada jugador), +8 formacion,
    +10 regla (logic/en/gamerule.dat: 0x19 = "Win by two goals!", el primero que mete
    2), +18 musica (5 = la de Zeus, 7 = la de las pachangas), +20 guion del partido
    (script/mch.pkb, 942xxxxx), +46 texto de la condicion en games.STR (28 = "Score two
    goals before the other team!").
  - Guion del partido (mch 94200134, el de una pachanga normal): funcion 0x1003 = frase
    del rival antes de empezar; funcion 0x1005 = resultado (0x406C = has ganado ->
    variable 0x10024 = 1, si no 3).

Lo que hace este mod con Byron:
  - usearch.dat de cada idioma: en su fila, +44 = rango nuevo (121) y +52 = 10010064.
  - HeadhuntData.dat: entrada nueva 121 = nivel 45 (la lista de Nelly muestra 45).
  - Guion 10010064 = copia del 10010044 con: Nelly dice que te espera en lo alto de la
    Torre; mapa mr02b13 y la posicion de la plataforma (lado contrario al entrenador, de
    espaldas); nivel 45 fijo al unirse. Como los guiones de ojeo del juego que te retan
    (10020001): al hablar con el, su frase, Si/No, "Pero un dios..." y la pachanga
    (0x10007 = 1, 0x40A4, 0x4046, 0x4058, 0x4016, efecto de entrada); al volver del
    partido, su funcion 0x1013: si has ganado (0x10024 = 1) frase de victoria y se une;
    si no, "Eso es todo?..." y la siguiente vez que le hables te vuelve a retar.
    La variable 0x10036 (ningun guion del juego la usa) = 3 mientras se juega contra el.
  - Textos de los guiones: entradas ordenadas por (instruccion, argumento); el argumento
    de tipo 3 es el numero de la entrada (las anadidas al final no salian).
  - Partido 99 de games.dat (vacio en el juego): equipo 700 = Zeus con Poseidon
    (portero y capitan), Dionisio (defensa), Byron (medio) y Demeter (delantero), sin ropa
    de pachanga (games +8 = 0) ni orden al azar (+30 = 0), formacion 107
    (1-1-1), nivel 55, regla y texto de condicion del partido 24
    de cada idioma (2 goles), musica de Zeus, guion del partido 94200099.
  - Guion del partido 94200099 = copia del 94200134 con la frase de Byron antes de empezar
    y la musica de antes del partido P05 (la de Zeus) en vez de P07.

Poseidon y Maddie Moonlight: lo mismo (ver FICHAJES). El NPC normal de Maddie (campo del
rio) no sale mientras su fichaje este pendiente (ocultar_npc, guiones 9101xxxx-9111xxxx).
"""
import argparse, os, shutil, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crear_npc_entrenador as N

IE1 = N.IE1
MOD = "fichajes_imposibles"
REG = 56                                       # registro de usearch.dat
VAR_RESULTADO = 0x10036                        # 3 = jugando contra el, 1 = ganada sin unirse aun, 0 = nada
GUION_ENCUENTRO = 10000309                     # encuentro normal del mapa (efecto de entrada)
GUION_OJEO = 10020001                          # ojeo del juego que te reta a una pachanga
GUION_TRAS_PARTIDO = 61000001                  # lo llaman los de ojeo al volver del partido
GUION_HISTORIA = 92051600                      # pachanga de la historia (4046 [49])
GAMES_BASE = 134                               # pachanga normal (Smash Servers)
# Campos de las pachangas (games +4 = registro de logic/en/fieldinf.dat, 384 bytes, nombre
# en +0x90): 23 patio de Raimon (el de la pachanga 134 que se copia), 25 barrio de tiendas,
# 26 ribera, 27 estacion, 28 torre, 29 viviendas, 43 almacen, 44 hospital.
CAMPO_TIENDAS = 25
EQUIPO_BASE = 134
EQUIPO_ZEUS = 10
TEAM_REG = 320

# Numeros de los guiones de fichaje: NO se anaden guiones nuevos al paquete eve. Con
# guiones nuevos (10010064-10010072 o 10110064-10110072; bastaba uno, incluso una copia
# exacta de uno del juego) la lista de fichajes de Nelly salia con la pantalla de arriba en
# negro o el juego se cerraba (pruebas del usuario del 2026-11-22); con solo piezas que
# sustituyen a guiones que ya existen, funciona. Se usan guiones del juego que nada llama
# (ningun guion, tabla ni el ARM9 tiene su numero; parecen de pruebas) y, para Maddie, su
# propio guion de fichaje (10010048 solo lo usa ella).
GUIONES_REUSADOS = {3999901, 3999902, 10010048, 99991000, 99000000, 99000002, 95100000, 96009999, 93311021}
FICHAJES = [{
    "nombre": "Byron Love", "unidad": 0xBE, "nivel": 45,
    "guion_base": 10010044, "guion": 3999901,
    "mapa_viejo": "mr02b07", "mapa": "mr02b13",
    # posicion: donde estaba Mark en el estado del usuario, lado contrario al entrenador
    # (que esta en x 1.66, z 0.72); 270 grados = de espaldas (le gusto asi al usuario)
    "x": -1.66, "y": 7.98, "z": 0.49, "angulo": 270,
    "sitio": {
        "en": "I told him to wait for you\\non top of the Tower.",
        "es": "Le he dicho que te espere\\nen lo alto de la Torre.",
        "fr": "Je lui ai dit de t'attendre\\nen haut de la Tour.",
        "de": "Ich habe ihm gesagt, er soll\\noben auf dem Turm warten.",
        "it": "Gli ho detto di farsi trovare\\nin cima alla Torre.",
    },
    "pachanga": {
        "partido": 99, "equipo": 700, "guion": 94200099,
        # En la pachanga el capitan va el primero y es el portero; los demas van en el orden
        # de los huecos (con games +30 = 0; con 2 el juego los sortea). Probado por el
        # usuario (2026-11-21): portero, defensa, medio, delantero.
        "jugadores": [0xB5, 0xB9, 0xBE, 0xBD],      # Poseidon, Dionisio, Byron, Demeter
        "capitan": 0xB5,
        # formacion 107 = "ミニゲーム廊下(1-1-1)" (logic/fmt.pkb), la de las pachangas de
        # 1 defensa, 1 medio y 1 delantero (Yokozuna, Mach 1 Athletic...)
        "formacion": 107,
        # regla y texto de la condicion: los del partido 24 de cada idioma (el de "meter 2
        # goles"; el numero del texto cambia con el idioma)
        "partido_regla": 24, "regla": 0x19,
        # nivel de cada rival = nivel del partido + el byte 4 de su hueco del equipo
        # (0x01FFC904); en los huecos de Zeus ese byte es 0-10, aqui se pone a 0
        "nivel": 55, "musica": 5, "premio": 0x0A,
    },
    "textos": {
        # tras su frase de siempre y el Si
        "reto": {
            "en": "But a god doesn't play with just\\nanyone. Show me your power...\\non the pitch!",
            "es": "Pero un dios no juega con\\ncualquiera. Demuéstrame tu\\npoder... ¡en el campo!",
            "fr": "Mais un dieu ne joue pas avec\\nn'importe qui. Montre-moi ta\\npuissance... sur le terrain !",
            "de": "Aber ein Gott spielt nicht mit\\njedem. Zeig mir deine Kraft...\\nauf dem Platz!",
            "it": "Ma un dio non gioca con chiunque.\\nMostrami il tuo potere...\\nin campo!",
        },
        # al hablar con el despues de perder
        "derrota": {
            "en": "Is that all? Come back\\nwhen you're worthy.",
            "es": "¿Eso es todo? Vuelve\\ncuando seas digno.",
            "fr": "C'est tout ? Reviens quand\\ntu en seras digne.",
            "de": "Ist das alles? Komm wieder,\\nwenn du würdig bist.",
            "it": "Tutto qui? Torna quando\\nne sarai degno.",
        },
        # al hablar con el despues de ganar (luego sale el mensaje normal de fichaje)
        "victoria": {
            "en": "Impressive... You've proven\\nyourself worthy. I'll play\\nby your side.",
            "es": "Impresionante... Has demostrado\\nser digno. Jugaré a tu lado.",
            "fr": "Impressionnant... Tu as prouvé\\nque tu étais digne. Je jouerai\\nà tes côtés.",
            "de": "Beeindruckend... Du hast dich\\nals würdig erwiesen. Ich spiele\\nan deiner Seite.",
            "it": "Notevole... Ti sei dimostrato\\ndegno. Giocherò al tuo fianco.",
        },
        # en el partido, antes de empezar
        "partido": {
            "en": "Let's see if you can stand\\nagainst the gods.",
            "es": "Veamos si estás a la altura\\nde los dioses.",
            "fr": "Voyons si tu es à la hauteur\\ndes dieux.",
            "de": "Mal sehen, ob du es mit\\nden Göttern aufnehmen kannst.",
            "it": "Vediamo se sei all'altezza\\ndegli dei.",
        },
    },
}, {
    # Poseidon (Paul Siddon): en su sitio de siempre (su fila de usearch ya apunta al guion
    # 10010044, el de Byron: delante de la estacion, mapa mr02b07). Pedido el 2026-11-21.
    "nombre": "Paul Siddon (Poseidon)", "unidad": 0xB5, "nivel": 40, "portero": True,
    "guion_base": 10010044, "guion": 3999902,
    "pachanga": {
        "partido": 98, "equipo": 701, "guion": 94200098,
        "jugadores": [0xB5, 0xB8, 0xBB, 0xBD],      # Poseidon, Ares, Hermes, Demeter
        "capitan": 0xB5,
        # 1 gol (pedido el 2026-11-21): regla 0x1A "Score the first goal!" y su texto, los
        # del partido 134 (la pachanga normal) de cada idioma
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 50, "musica": 5, "premio": 0x0A,
    },
    "textos": {
        "reto": {
            "en": "But no mortal has ever got\\npast my goal. Try to score\\njust one goal on me, if you can!",
            "es": "Pero ning\u00fan mortal ha superado\\nnunca mi porter\u00eda. \u00a1Intenta\\nmarcarme un solo gol, si puedes!",
            "fr": "Mais aucun mortel n'a jamais\\nbattu mes buts. Essaie de me\\nmarquer un seul but, si tu peux !",
            "de": "Aber kein Sterblicher hat je\\nmein Tor bezwungen. Versuch mal,\\nnur ein Tor gegen mich zu machen!",
            "it": "Ma nessun mortale ha mai\\nsuperato la mia porta. Prova a\\nsegnarmi anche un solo gol!",
        },
        "derrota": {
            "en": "Ha! My wall can't be broken.\\nCome back when you're stronger.",
            "es": "\u00a1Ja! Mi muralla es infranqueable.\\nVuelve cuando seas m\u00e1s fuerte.",
            "fr": "Ha ! Ma muraille est imprenable.\\nReviens quand tu seras plus fort.",
            "de": "Ha! Meine Mauer ist unbezwingbar.\\nKomm wieder, wenn du st\u00e4rker bist.",
            "it": "Ah! Il mio muro \u00e8 invalicabile.\\nTorna quando sarai pi\u00f9 forte.",
        },
        "victoria": {
            "en": "You broke through my wall...\\nI never thought a mortal could.\\nI'll guard your goal from now on.",
            "es": "Has atravesado mi muralla...\\nNunca pens\u00e9 que un mortal pudiera.\\nCuidar\u00e9 de tu porter\u00eda.",
            "fr": "Tu as perc\u00e9 ma muraille...\\nJe n'aurais jamais cru \u00e7a possible.\\nJe garderai tes buts.",
            "de": "Du hast meine Mauer bezwungen...\\nDas h\u00e4tte ich nie gedacht.\\nAb jetzt h\u00fcte ich dein Tor.",
            "it": "Hai superato il mio muro...\\nNon credevo fosse possibile.\\nOra difender\u00f2 la tua porta.",
        },
        "partido": {
            "en": "Prepare to face the might\\nof the ocean!",
            "es": "\u00a1Prep\u00e1rate para la fuerza\\ndel oc\u00e9ano!",
            "fr": "Pr\u00e9pare-toi \u00e0 affronter\\nla force de l'oc\u00e9an !",
            "de": "Mach dich bereit f\u00fcr die\\nMacht des Ozeans!",
            "it": "Preparati ad affrontare\\nla forza dell'oceano!",
        },
    },}, {
    # Maddie Moonlight (Inazuma Kids FC, unidad 0xD3; usearch +44 = FF, guion 10010048).
    # Pedido el 2026-11-21: te espera en el barrio de tiendas (mr02b08, donde estaba Mark en
    # el estado del usuario), nivel 40, pachanga a 1 gol y nivel 45 con Muller (portero),
    # Silver (defensa), Randall (medio) y Maddie (delantera), con la ropa y la musica de los
    # Kids FC. Su frase de siempre ("Mark! I'm your biggest fan!") se queda.
    # Su NPC normal (guiones 9101xxxx-9111xxxx, campo del rio mr02b03) se oculta mientras
    # este pendiente su fichaje (ver ocultar_npc).
    "nombre": "Maddie Moonlight", "unidad": 0xD3, "nivel": 40,
    "guion_base": 10010048, "guion": 10010048,
    "mapa_viejo": "mr02b03", "mapa": "mr02b08",
    # 90 grados = mirando hacia abajo (con 270 salia de espaldas, probado por el usuario)
    "x": 14.72, "y": 0.21, "z": -16.48, "angulo": 90,
    "sitio": {
        "en": "I told her to wait for you\\non the street in the\\nshopping district.",
        "es": "Le he dicho que te espere\\nen la calle del barrio\\nde tiendas.",
        "fr": "Je lui ai dit de t'attendre\\ndans la rue du quartier\\ncommer\u00e7ant.",
        "de": "Ich habe ihr gesagt, sie soll\\nim Einkaufsviertel warten.",
        "it": "Le ho detto di farsi trovare\\nnel quartiere dei negozi.",
    },
    # su frase del sitio es la misma en todas las ramas de Nelly: se cambian las que son
    # iguales a la primera (el 10010004, con el que se comparan los demas, es del mismo sitio)
    "sitio_repetido": True,
    "ocultar_npc": True,
    "ropa_npc": 0x29,                               # su NPC de la ribera sigue con la de los Kids
    "ropa_mapa": 0x195,                             # chica: uniforme gris de la escuela (ver chicas_grises)
    "pachanga": {
        "partido": 97, "equipo": 702, "guion": 94200097,
        "equipo_origen": 11,                         # Inazuma Kids FC: escudo, ropa y huecos
        "jugadores": [0xC9, 0xCB, 0xD1, 0xD3],      # Muller, Silver, Randall, Maddie
        "capitan": 0xC9,                            # reta el portero (va el primero)
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 45, "musica": 2, "premio": 0x0A,   # musica 2 = la de los Kids FC (games 11)
    },
    "textos": {
        "reto": {
            "en": "But first I want to see if\\nyou're as good as ever!\\nFirst one to score wins!",
            "es": "¡Pero antes quiero ver si eres\\ntan bueno como siempre!\\n¡El primero que marque gana!",
            "fr": "Mais d'abord, je veux voir si\\ntu es toujours aussi fort !\\nLe premier qui marque gagne !",
            "de": "Aber erst will ich sehen, ob du\\nso gut bist wie immer!\\nWer zuerst trifft, gewinnt!",
            "it": "Ma prima voglio vedere se sei\\nbravo come sempre!\\nVince chi segna per primo!",
        },
        "derrota": {
            "en": "Hee hee! I beat you!\\nCome back for a rematch\\nwhenever you want!",
            "es": "¡Je, je! ¡Te he ganado!\\nVuelve cuando quieras\\nla revancha.",
            "fr": "Hi hi ! Je t'ai battu !\\nReviens quand tu veux\\npour la revanche !",
            "de": "Hihi! Ich hab gewonnen!\\nKomm wieder, wenn du eine\\nRevanche willst!",
            "it": "Eh eh! Ti ho battuto!\\nTorna quando vuoi\\nper la rivincita!",
        },
        "victoria": {
            "en": "You're amazing, Mark!\\nFrom now on I'll play on\\nyour team! I'll do my best!",
            "es": "¡Eres increíble, Mark!\\n¡A partir de ahora juego en\\ntu equipo! ¡Daré lo mejor!",
            "fr": "Tu es génial, Mark !\\nMaintenant, je joue dans\\nton équipe ! À fond !",
            "de": "Du bist super, Mark!\\nAb jetzt spiele ich in\\ndeinem Team! Ich geb alles!",
            "it": "Sei fantastico, Mark!\\nDa ora gioco nella tua\\nsquadra! Darò il massimo!",
        },
        "partido": {
            "en": "The Inazuma Kids never lose!\\nHere we go!",
            "es": "¡Los Inazuma Kids nunca\\nperdemos! ¡Allá vamos!",
            "fr": "Les Inazuma KFT ne perdent\\njamais ! C'est parti !",
            "de": "Die Inazuma Kids verlieren\\nnie! Los geht's!",
            "it": "Gli Inazuma Kids non perdono\\nmai! Si comincia!",
        },
    },
}, {
    # Samantha Moonlight (Street Sally's, unidad 0xF9; usearch +44 = FF, guion 10010056, que
    # la pone en la plaza del barrio de tiendas). Pedido el 2026-11-22: te espera en el
    # descampado (mr02b12, donde estaba Mark en el estado del usuario), nivel 40, pachanga a
    # 1 gol y nivel 45 con Yuma (portera), Lovely (defensa), Squirrel (medio) y Samantha
    # (delantera), equipo "Samantha y sus amigas". Condicion (como en el IE2): solo se une
    # si su hija Maddie ya es tuya; si no, te lo dice y no hay pachanga.
    # Su NPC normal (calle de bares, guion de mapa 80000430; y el capitulo 5, 91050000) se
    # oculta mientras su fichaje este pendiente.
    "nombre": "Samantha Moonlight", "unidad": 0xF9, "nivel": 40,
    "guion_base": 10010056, "guion": 99991000,
    "mapa_viejo": "mr02b08", "mapa": "mr02b12",
    "x": 6.32, "y": 0.21, "z": -32.47, "angulo": 90,
    "sitio": {
        "en": "I told her to wait for you\\nat the vacant lot.",
        "es": "Le he dicho que te espere\\nen el descampado.",
        "fr": "Je lui ai dit de t'attendre\\nsur le terrain vague.",
        "de": "Ich habe ihr gesagt, sie soll\\nauf dem Brachland warten.",
        "it": "Le ho detto di farsi trovare\\nnello spiazzo.",
    },
    "sitio_repetido": True,
    "ocultar_npc": True,
    "ropa_npc": 0x133,                              # su ropa de siempre en la calle de bares
    "ropa_mapa": 0x195,                             # chica: uniforme gris de la escuela (ver chicas_grises)
    "requisito": {"unidad": 0xD3},                  # Maddie tiene que ser tuya (0x404A [unidad] = su nivel)
    # cortos: el nombre del equipo cabe hasta unas 18 letras ("Aphrodite y amigos" cabia;
    # "Samantha y sus amigas" no, probado por el usuario)
    "nombre_equipo": {"en": "%s & Friends", "es": "%s y amigas", "fr": "%s et amies",
                      "de": "%s & Co.", "it": "%s e amiche"},
    "pachanga": {
        "partido": 96, "equipo": 703, "guion": 94200096,
        "equipo_origen": 13,                         # Street Sally's: escudo, ropa y huecos
        "jugadores": [0xF1, 0xF3, 0xF6, 0xF9],      # Yuma, Lovely, Squirrel, Samantha
        "capitan": 0xF1,                            # reta la portera (va la primera)
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 45, "musica": 2, "premio": 0x0A,
    },
    "textos": {
        # al hablar con ella sin tener a Maddie
        "requisito": {
            "en": "My daughter Maddie comes first.\\nUntil she plays on your team,\\nI won't join you.",
            "es": "Mi hija Maddie es lo primero.\\nHasta que no juegue en tu\\nequipo, yo no me uniré.",
            "fr": "Ma fille Maddie passe avant tout.\\nTant qu'elle n'est pas dans ton\\néquipe, je ne viendrai pas.",
            "de": "Meine Tochter Maddie geht vor.\\nSolange sie nicht in deinem\\nTeam spielt, komme ich nicht.",
            "it": "Mia figlia Maddie viene prima.\\nFinché non gioca nella tua\\nsquadra, io non mi unisco.",
        },
        "reto": {
            "en": "But first you'll have to\\nbeat us! Whoever scores\\nfirst wins!",
            "es": "¡Pero antes tendrás que\\nganarnos! ¡Quien marque\\nprimero, gana!",
            "fr": "Mais d'abord, il faudra nous\\nbattre ! Le premier qui\\nmarque gagne !",
            "de": "Aber zuerst musst du uns\\nschlagen! Wer zuerst\\ntrifft, gewinnt!",
            "it": "Ma prima dovrai batterci!\\nChi segna per primo\\nvince!",
        },
        "derrota": {
            "en": "Ha ha! You've still got a lot\\nto learn. Come back anytime.",
            "es": "¡Ja, ja! Aún te falta mucho.\\nVuelve cuando quieras.",
            "fr": "Ha ha ! Tu as encore beaucoup\\nà apprendre. Reviens quand\\ntu veux.",
            "de": "Haha! Da fehlt noch einiges.\\nKomm wieder, wann du willst.",
            "it": "Ah ah! Hai ancora tanto da\\nimparare. Torna quando vuoi.",
        },
        "victoria": {
            "en": "Well played! Now I see why\\nMaddie looks up to you.\\nCount me in!",
            "es": "¡Bien jugado! Ya veo por qué\\nMaddie te admira tanto.\\n¡Cuenta conmigo!",
            "fr": "Bien joué ! Je vois pourquoi\\nMaddie t'admire tant.\\nCompte sur moi !",
            "de": "Gut gespielt! Jetzt verstehe\\nich, warum Maddie dich mag.\\nIch bin dabei!",
            "it": "Ben giocato! Ora capisco\\nperché Maddie ti ammira.\\nConta su di me!",
        },
        "partido": {
            "en": "The Street Sally's are\\ngoing all out!",
            "es": "¡Las Sallys vamos\\na por todas!",
            "fr": "Les Street Sally's vont\\ntout donner !",
            "de": "Die Street Sally's geben\\nalles!",
            "it": "Le Street Sally's daranno\\nil massimo!",
        },
    },
}, {
    # Kippy Jones (Street Sally's, unidad 0xF7; usearch +44 = FF, guion 10010059, que lo pone
    # en una calle junto a la galeria, mr02b09). Pedido el 2026-11-22: te espera en el barrio
    # de tiendas (mr02b08, donde estaba Mark en el estado del usuario), nivel 38, pachanga a
    # 1 gol y nivel 40 con Holmes (portero), Sheldon (defensa), Kippy (medio) y Prentice
    # (delantero), con la ropa y la musica de los Sallys. Su frase de siempre se queda.
    # Su NPC normal (descampado, guiones de capitulo 9101xxxx-9111xxxx) se oculta mientras
    # su fichaje este pendiente.
    "nombre": "Kippy Jones", "unidad": 0xF7, "nivel": 38,
    "guion_base": 10010059, "guion": 99000000,
    "mapa_viejo": "mr02b09", "mapa": "mr02b08",
    "x": 7.24, "y": 0.21, "z": -5.21, "angulo": 90,
    "sitio": {
        "en": "I told him to wait for you\\nin the shopping district.",
        "es": "Le he dicho que te espere\\nen el barrio de tiendas.",
        "fr": "Je lui ai dit de t'attendre\\ndans le quartier commerçant.",
        "de": "Ich habe ihm gesagt, er soll\\nim Einkaufsviertel warten.",
        "it": "Gli ho detto di farsi trovare\\nnel quartiere dei negozi.",
    },
    "sitio_repetido": True,
    "ocultar_npc": True,
    "ropa_npc": 0x133,                              # su NPC del descampado sigue con la suya
    "pachanga": {
        "partido": 95, "equipo": 704, "guion": 94200095,
        "equipo_origen": 13,                         # Street Sally's: escudo, ropa y huecos
        "jugadores": [0xFC, 0xF5, 0xF7, 0xFB],      # Holmes, Sheldon, Kippy, Prentice
        "capitan": 0xFC,                            # reta el portero (va el primero)
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 40, "musica": 2, "premio": 0x0A,
    },
    "textos": {
        "reto": {
            "en": "But first show me what\\nyou've got, kids! First one\\nto score wins!",
            "es": "¡Pero antes enseñadme lo que\\nvaléis, chavales! ¡El primero\\nque marque gana!",
            "fr": "Mais d'abord, montrez-moi ce\\nque vous valez, les jeunes !\\nLe premier qui marque gagne !",
            "de": "Aber zuerst zeigt mir, was\\nihr drauf habt, Kinder! Wer\\nzuerst trifft, gewinnt!",
            "it": "Ma prima fatemi vedere cosa\\nsapete fare, ragazzini! Vince\\nchi segna per primo!",
        },
        "derrota": {
            "en": "Ha! You lot still need more\\nexperience. Come back anytime.",
            "es": "¡Ja! Os falta calle, chavales.\\nVolved cuando queráis.",
            "fr": "Ha ! Il vous manque encore\\nde l'expérience. Revenez\\nquand vous voulez.",
            "de": "Ha! Euch fehlt noch Erfahrung.\\nKommt wieder, wann ihr wollt.",
            "it": "Ah! Vi manca ancora esperienza.\\nTornate quando volete.",
        },
        "victoria": {
            "en": "Not bad, kids! All right,\\nI'm in. Let's give it\\neverything!",
            "es": "¡No está mal, chavales!\\nVale, me uno a vosotros.\\n¡Vamos a darlo todo!",
            "fr": "Pas mal, les jeunes ! C'est\\nbon, je suis avec vous.\\nOn va tout donner !",
            "de": "Nicht schlecht, Kinder! Na\\ngut, ich bin dabei. Geben\\nwir alles!",
            "it": "Niente male, ragazzini!\\nVa bene, mi unisco a voi.\\nDiamoci dentro!",
        },
        "partido": {
            "en": "Let's see what you youngsters\\ncan do!",
            "es": "¡A ver qué sabéis hacer,\\nmozalbetes!",
            "fr": "Voyons ce que vous savez\\nfaire, les jeunes !",
            "de": "Mal sehen, was ihr Kinder\\ndrauf habt!",
            "it": "Vediamo cosa sapete fare,\\nragazzini!",
        },
    },
}, {
    # Lou Edmonds (Umbrella, unidad 0xE5; usearch +44 = FF, guion 10010052, que lo pone en la
    # carretera junto al campo del rio, mr02b04). Pedido el 2026-11-22: te espera cerca de la
    # torre (mr02b02, donde estaba Mark en el estado del usuario), nivel 40, pachanga a 1 gol
    # y nivel 45 con Ingram (portero), Sefton (defensa), Chaney (medio) y Edmonds (delantero),
    # con la ropa y la musica del Umbrella. Su frase de siempre ("Yo tambien quiero saber lo
    # que es jugar en un campeonato...") se queda.
    # Su NPC normal (ribera del rio, mr02b03, con su ropa 0x2D) se oculta mientras su fichaje
    # este pendiente.
    "nombre": "Lou Edmonds", "unidad": 0xE5, "nivel": 40,
    "guion_base": 10010052, "guion": 99000002,
    "mapa_viejo": "mr02b04", "mapa": "mr02b02",
    "x": 2.37, "y": 3.3, "z": -10.17, "angulo": 90,
    "sitio": {
        "en": "I told him to wait for you\\nnear the tower.",
        "es": "Le he dicho que te espere\\ncerca de la torre.",
        "fr": "Je lui ai dit de t'attendre\\npr\u00e8s de la tour.",
        "de": "Ich habe ihm gesagt, er soll\\nbeim Turm warten.",
        "it": "Gli ho detto di farsi trovare\\nvicino alla torre.",
    },
    "sitio_repetido": True,
    "ocultar_npc": True,
    "ropa_npc": 0x2D,                               # su NPC de la ribera sigue con la suya
    "pachanga": {
        "partido": 94, "equipo": 705, "guion": 94200094,
        "equipo_origen": 12,                         # Umbrella: escudo, ropa y huecos
        "jugadores": [0xDD, 0xDE, 0xE2, 0xE5],      # Ingram, Sefton, Chaney, Edmonds
        "capitan": 0xDD,                            # reta el portero (va el primero)
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 45, "musica": 2, "premio": 0x0A,   # musica 2 = la del Umbrella (games 12)
    },
    "textos": {
        "reto": {
            "en": "But first let me prove I'm\\ngood enough! First one\\nto score wins!",
            "es": "¡Pero antes deja que te\\ndemuestre lo que valgo!\\n¡El primero que marque gana!",
            "fr": "Mais d'abord, laisse-moi te\\nmontrer ce que je vaux ! Le\\npremier qui marque gagne !",
            "de": "Aber zuerst zeige ich dir,\\nwas ich kann! Wer zuerst\\ntrifft, gewinnt!",
            "it": "Ma prima lascia che ti mostri\\nquanto valgo! Vince chi\\nsegna per primo!",
        },
        "derrota": {
            "en": "I won! For a championship\\nyou'll need more than that.\\nCome back anytime!",
            "es": "¡He ganado! Para un campeonato\\nhace falta más que eso.\\n¡Vuelve cuando quieras!",
            "fr": "J'ai gagné ! Pour un tournoi,\\nil faudra mieux que ça.\\nReviens quand tu veux !",
            "de": "Gewonnen! Für ein Turnier\\nmusst du besser werden.\\nKomm wieder, wann du willst!",
            "it": "Ho vinto! Per un torneo\\nserve di più. Torna\\nquando vuoi!",
        },
        "victoria": {
            "en": "What a team! With you lot\\nI'll finally play in a real\\nchampionship! Count me in!",
            "es": "¡Qué equipazo! ¡Con vosotros\\npor fin jugaré un campeonato\\nde verdad! ¡Cuenta conmigo!",
            "fr": "Quelle équipe ! Avec vous, je\\nvais enfin jouer un vrai\\ntournoi ! Compte sur moi !",
            "de": "Was für ein Team! Mit euch\\nspiele ich endlich ein echtes\\nTurnier! Ich bin dabei!",
            "it": "Che squadra! Con voi giocherò\\nfinalmente un vero torneo!\\nContate su di me!",
        },
        "partido": {
            "en": "Umbrella can play football\\ntoo! Here we go!",
            "es": "¡El Umbrella también sabe\\njugar al fútbol! ¡Vamos!",
            "fr": "Umbrella aussi sait jouer\\nau foot ! C'est parti !",
            "de": "Auch Umbrella kann Fussball\\nspielen! Los geht's!",
            "it": "Anche l'Umbrella sa giocare\\na calcio! Si comincia!",
        },
    },
}, {
    # Seymour Hillman (Veteranos = el Inazuma Eleven original, unidad 0x105; usearch +44 =
    # FF, guion 10010060, el mismo que Island y Sweet: cerca de la puerta de Raimon,
    # mr01b01/b51/b52). Pedido el 2026-11-22: te espera en su restaurante (mr02i05, donde
    # estaba Mark en el estado del usuario), nivel 45, pachanga a nivel 55 con Hillman
    # (portero), Sweet (defensa), Gladstone (medio) y Builder (delantero). Condicion (como
    # Maddie en el IE2): solo se une si tienes al menos 3 veteranos (0x106-0x114).
    # Tras la historia no sale como NPC, pero se aplican las mismas reglas (ocultar_npc y
    # personaje [unidad, 1] en los guiones donde sale).
    "nombre": "Seymour Hillman", "unidad": 0x105, "nivel": 45,
    "guion_base": 10010060, "guion": 95100000,
    "mapa_viejo": ["mr01b01", "mr01b51", "mr01b52"], "mapa": "mr02i05",
    "x": 6.01, "y": 0.14, "z": -3.85, "angulo": 90,
    "sitio": {
        "en": "The coach told me he'll wait\\nfor you at the restaurant.",
        "es": "El entrenador me ha dicho que\\nte espera en el restaurante.",
        "fr": "L'entra\u00eeneur m'a dit qu'il\\nt'attend au restaurant.",
        "de": "Der Trainer sagt, er wartet\\nim Restaurant auf dich.",
        "it": "L'allenatore mi ha detto che\\nti aspetta al ristorante.",
    },
    "sitio_repetido": True,
    "ocultar_npc": True,
    "ropa_npc": 0x1CB,                              # su ropa de siempre
    "requisito": {"unidades": list(range(0x106, 0x115)), "minimo": 3},
    "pachanga": {
        "partido": 93, "equipo": 706, "guion": 94200093,
        "equipo_origen": 14,                         # Veteranos: escudo, ropa y huecos
        "jugadores": [0x105, 0x108, 0x10B, 0x10F],  # Hillman, Sweet, Gladstone, Builder
        "capitan": 0x105,                           # reta el portero (va el primero)
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 55, "musica": 2, "premio": 0x0A,   # musica 2 = la de los Veteranos (games 14)
        "campo": CAMPO_TIENDAS,                     # su restaurante esta en el barrio de tiendas
    },
    "textos": {
        "requisito": {
            "en": "First I want to see my old\\nteammates on your team.\\nBring at least three of them.",
            "es": "Antes quiero ver en tu equipo\\na mis viejos compañeros.\\nTrae al menos a tres de ellos.",
            "fr": "D'abord, je veux voir mes\\nanciens coéquipiers chez toi.\\nAu moins trois d'entre eux.",
            "de": "Erst will ich meine alten\\nKameraden in deinem Team\\nsehen. Mindestens drei!",
            "it": "Prima voglio vedere i miei\\nvecchi compagni nella tua\\nsquadra. Almeno tre!",
        },
        "reto": {
            "en": "But first, let's see if the new\\nInazuma Eleven is up to it.\\nFirst one to score wins!",
            "es": "Pero antes, veamos si el nuevo\\nInazuma Eleven está a la altura.\\n¡El primero que marque gana!",
            "fr": "Mais voyons d'abord si le\\nnouvel Inazuma Eleven assure.\\nLe premier qui marque gagne !",
            "de": "Aber erst sehen wir, ob die\\nneue Inazuma Eleven was taugt.\\nWer zuerst trifft, gewinnt!",
            "it": "Ma prima vediamo se la nuova\\nInazuma Eleven è all'altezza.\\nVince chi segna per primo!",
        },
        "derrota": {
            "en": "Ha! You've still got a lot\\nto learn, kid. Train harder\\nand try again.",
            "es": "¡Ja! Todavía os falta mucho,\\nchaval. Entrenad más\\ny volved a intentarlo.",
            "fr": "Ha ! Il te reste beaucoup à\\napprendre, petit. Entraîne-toi\\net reviens !",
            "de": "Ha! Du musst noch viel lernen,\\nJunge. Trainiere mehr und\\nversuch es wieder.",
            "it": "Ah! Hai ancora molto da\\nimparare, ragazzo. Allenati\\ne riprova!",
        },
        "victoria": {
            "en": "That's how it's done, kid!\\nYou remind me of the old days.\\nCount me in!",
            "es": "¡Así se juega, chaval!\\nMe recordáis a los viejos\\ntiempos. ¡Cuenta conmigo!",
            "fr": "Voilà comment on joue, petit !\\nÇa me rappelle le bon vieux\\ntemps. Compte sur moi !",
            "de": "So spielt man, Junge! Das\\nerinnert mich an alte Zeiten.\\nIch bin dabei!",
            "it": "Così si gioca, ragazzo! Mi\\nricordate i vecchi tempi.\\nContate su di me!",
        },
        "partido": {
            "en": "Us veterans still have\\nplenty of fight left!",
            "es": "¡Los veteranos aún tenemos\\nmucha guerra que dar!",
            "fr": "Les vétérans ont encore\\nde la ressource !",
            "de": "Wir Veteranen haben noch\\nviel Kampfgeist!",
            "it": "Noi veterani abbiamo ancora\\ntanta grinta!",
        },
    },
}, {
    # Charles Island (Veteranos, unidad 0x106; usearch +44 = FF, guion 10010060, el de
    # Hillman y Sweet: cerca de la puerta de Raimon). Pedido el 2026-11-22: te espera junto
    # a la tienda de chucherias (mr01i17, donde estaba Mark en el estado del usuario), nivel
    # 40, pachanga a 1 gol y nivel 45 con Hillman (portero), Island (defensa), Nathaniel
    # (medio) y Yosemite (delantero). Su reto: la senorita Nelly le deja unirse, pero antes
    # quiere ver si sois capaces. Su NPC normal (almacen secreto mr02i10, progreso >= 8000,
    # tambien tras la historia; habla con 97000009) se oculta mientras su fichaje este pendiente.
    "nombre": "Charles Island", "unidad": 0x106, "nivel": 40,
    "guion_base": 10010060, "guion": 96009999,
    "mapa_viejo": ["mr01b01", "mr01b51", "mr01b52"], "mapa": "mr01i17",
    "x": 11.59, "y": 0.1, "z": -8.69, "angulo": 90,
    "sitio": {
        "en": "I told him to wait for you\\nby the sweet shop.",
        "es": "Le he dicho que te espere\\njunto a la tienda de\\nchucherías.",
        "fr": "Je lui ai dit de t'attendre\\nprès de la confiserie.",
        "de": "Ich habe ihm gesagt, er soll\\nam Bonbonladen warten.",
        "it": "Gli ho detto di farsi trovare\\nvicino al negozio di dolci.",
    },
    "sitio_repetido": True,
    "ocultar_npc": True,
    "ropa_npc": 0x1CB,                              # su NPC del almacen secreto sigue con la suya
    "pachanga": {
        "partido": 92, "equipo": 707, "guion": 94200092,
        "equipo_origen": 14,                         # Veteranos: escudo, ropa y huecos
        "jugadores": [0x105, 0x106, 0x10A, 0x10D],  # Hillman, Island, Nathaniel, Yosemite
        "capitan": 0x105,                           # reta el portero (va el primero)
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 45, "musica": 2, "premio": 0x0A,
    },
    "textos": {
        "reto": {
            "en": "Miss Nelly says I can join,\\nbut first let's see if you're\\nup to it, you brats.",
            "es": "La señorita Nelly me deja\\nentrar, pero antes veré si\\nsois capaces, mocosos.",
            "fr": "Mlle Nelly me laisse entrer,\\nmais voyons d'abord si vous\\nen êtes capables, morveux.",
            "de": "Fräulein Nelly lässt mich\\nmitmachen, aber erst sehe ich,\\nob ihr was könnt, ihr Gören.",
            "it": "La signorina Nelly mi fa\\nentrare, ma prima vediamo se\\nne siete capaci, mocciosi.",
        },
        "derrota": {
            "en": "Is that it? You're not giving\\nit your all, brats.\\nCome back anytime.",
            "es": "¿Eso es todo? No lo estáis\\ndando todo, mocosos.\\nVolved cuando queráis.",
            "fr": "C'est tout ? Vous ne donnez\\npas tout, morveux.\\nRevenez quand vous voulez.",
            "de": "Das war's? Ihr gebt nicht\\nalles, ihr Gören.\\nKommt wieder, wann ihr wollt.",
            "it": "Tutto qui? Non state dando\\nil massimo, mocciosi.\\nTornate quando volete.",
        },
        "victoria": {
            "en": "Well, well... not bad at all.\\nAll right, count me in,\\nyou brats.",
            "es": "Vaya, vaya... Nada mal.\\nDe acuerdo, contad conmigo,\\nmocosos.",
            "fr": "Tiens, tiens... Pas mal.\\nD'accord, comptez sur moi,\\nmorveux.",
            "de": "Sieh mal an... nicht schlecht.\\nGut, ich bin dabei,\\nihr Gören.",
            "it": "Bene, bene... niente male.\\nD'accordo, contate su di me,\\nmocciosi.",
        },
        "partido": {
            "en": "Let's see if you can keep up\\nwith us veterans!",
            "es": "¡A ver si aguantáis el ritmo\\nde los veteranos!",
            "fr": "Voyons si vous suivez le\\nrythme des vétérans !",
            "de": "Mal sehen, ob ihr mit uns\\nVeteranen mithaltet!",
            "it": "Vediamo se reggete il ritmo\\ndei veterani!",
        },
    },
}, {
    # Arthur Sweet (Veteranos, unidad 0x108; usearch +44 = FF, guion 10010060). Pedido el
    # 2026-11-22: te espera cerca del campo de futbol del rio (mr02b03, donde estaba Mark en el estado
    # del usuario), nivel 40, pachanga a 1 gol y nivel 45 con Hillman (portero), Sweet
    # (defensa), Mildred (medio) y Builder (delantero). Como NPC solo sale en la ribera en
    # algunos momentos de la historia; se aplican las mismas reglas.
    "nombre": "Arthur Sweet", "unidad": 0x108, "nivel": 40,
    "guion_base": 10010060, "guion": 93311021,
    "mapa_viejo": ["mr01b01", "mr01b51", "mr01b52"], "mapa": "mr02b03",
    "x": 1.24, "y": 0.21, "z": -1.99, "angulo": 90,
    "sitio": {
        "en": "I told him to wait for you\\nnear the riverside pitch.",
        "es": "Le he dicho que te espere\\ncerca del campo de fútbol\\ndel río.",
        "fr": "Je lui ai dit de t'attendre\\nprès du terrain de la rivière.",
        "de": "Ich habe ihm gesagt, er soll\\nbeim Platz am Fluss warten.",
        "it": "Gli ho detto di farsi trovare\\nvicino al campo del fiume.",
    },
    "sitio_repetido": True,
    "ocultar_npc": True,
    "ropa_npc": 0x1CB,
    "pachanga": {
        "partido": 91, "equipo": 708, "guion": 94200091,
        "equipo_origen": 14,
        "jugadores": [0x105, 0x108, 0x109, 0x10F],  # Hillman, Sweet, Mildred, Builder
        "capitan": 0x105,
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 45, "musica": 2, "premio": 0x0A,
    },
    "textos": {
        "reto": {
            "en": "But first show me what\\nyou're made of, kids!\\nFirst one to score wins!",
            "es": "¡Pero antes enseñadme de qué\\nestáis hechos, chicos!\\n¡El primero que marque gana!",
            "fr": "Mais d'abord, montrez-moi de\\nquoi vous êtes capables !\\nLe premier qui marque gagne !",
            "de": "Aber zuerst zeigt mir, was in\\neuch steckt, Kinder! Wer\\nzuerst trifft, gewinnt!",
            "it": "Ma prima fatemi vedere di che\\npasta siete fatti, ragazzi!\\nVince chi segna per primo!",
        },
        "derrota": {
            "en": "Ho ho! You've still got a way\\nto go, kids. Come back anytime!",
            "es": "¡Jo, jo! Aún os queda camino,\\nchicos. ¡Volved cuando queráis!",
            "fr": "Ho ho ! Il vous reste du\\nchemin à faire. Revenez\\nquand vous voulez !",
            "de": "Hoho! Ihr habt noch einen\\nweiten Weg vor euch. Kommt\\nwieder, wann ihr wollt!",
            "it": "Oh oh! Avete ancora strada\\nda fare, ragazzi. Tornate\\nquando volete!",
        },
        "victoria": {
            "en": "Ho ho! What a match! I haven't\\nhad this much fun in years.\\nCount me in!",
            "es": "¡Jo, jo! ¡Qué buen partido!\\nHacía años que no disfrutaba\\ntanto. ¡Contad conmigo!",
            "fr": "Ho ho ! Quel match ! Ça faisait\\ndes années ! Comptez\\nsur moi !",
            "de": "Hoho! Was für ein Spiel! So\\nviel Spass hatte ich lange\\nnicht. Ich bin dabei!",
            "it": "Oh oh! Che partita! Non mi\\ndivertivo così da anni.\\nContate su di me!",
        },
        "partido": {
            "en": "Us old-timers still know\\nhow to play!",
            "es": "¡Los veteranos todavía\\nsabemos jugar!",
            "fr": "Les anciens savent encore\\njouer !",
            "de": "Wir Alten können\\nimmer noch spielen!",
            "it": "Noi vecchietti sappiamo\\nancora giocare!",
        },
    },
}]


# ---------------------------------------------------------------- MOD GERENTES ----
# Mod aparte (mods/gerentes): las gerentes como fichajes de OJEO (Celia, busqueda por
# nombre), con su ropa de NPC. Pedido el 2026-11-22, empezando por Nelly.
# El juego ya trae a las gerentes preparadas como jugadoras, con unidad propia (unitbase
# +0x42) y la de la historia como clave de graficos (+0x44): Nelly 0x9A9 (0x0D), Celia
# 0x9AA (0x0E), Silvia 0x9AB (0x0F); Aurelia 0x9A5. Sus filas de usearch existen con +44 FF
# (no sale) y guion 0; la de la historia (0x0D...) es otra fila y no se toca.
# Ojeo de Celia (codigo del juego, ov del menu de ojeo):
#   - busqueda por nombre: el texto escrito se compara con el APODO de la fila (+0, sin
#     tildes; 0x02115C40..0x02115E28); "Nelly" la encuentra;
#   - sale si (fila +48 == 1, +49 sin 4|8, no es tuya) y su rango (+44) <= el nivel de ojeo
#     (0x020CA6E0+0x4D9; 101 en la partida terminada del usuario) o 202..200+[+0x4F6];
#     201, 212 y 215 nunca. Los rangos de los jugadores van de 10 en 10 (3, 11 ... 91, 101,
#     111, 121): el 101 son los que salen tras el final -> rango 100 (ninguna fila lo usa):
#     solo con la historia terminada.
#   - nivel y coste del resultado: logic/ScoutData.dat[rango - 1] (u16 numero, (nivel,
#     coste) x 255) -> la entrada 100 pasa a (10, coste); ninguna fila la usaba.
#   - al elegirlo: 0x10011 = unidad, 0x10015 = 4 (buscando; 3 = encontrado), 0x10026 =
#     nivel; guion de Celia 1007xxxx: funcion 2 Celia dice donde esta, 4 la llamada
#     ("Diga? Mark?"), 5/6 lo colocan, 7 al hablarle.
MOD_GERENTES = "gerentes"
GERENTES = [{
    # Nelly Raimon (jugadora 0x9A9). Te espera en su despacho (mr01i03, estado del usuario),
    # nivel 10, solo con la historia terminada. Pachanga a 1 gol y nivel 50: Silvia
    # (portera, reta), Aurelia (defensa), Celia (media) y Nelly (delantera), con la ropa de
    # Raimon. Su NPC de la caseta del club (91100000/91110000, mr01i11, unidad 0x0D) no sale
    # mientras la buscas.
    "nombre": "Nelly Raimon", "unidad": 0x9A9, "nivel": 10,
    "tipo": "ojeo", "rango_ojeo": 100,
    "guion_base": 10070014,                        # ojeo de Celia: "esta cerca de la direccion" (mr01i03)
    "guion": 91000000,                             # guion del juego que nada llama (24 bytes)
    "mapa_viejo": "mr01i03", "mapa": "mr01i03",
    "x": 12.45, "y": 0.14, "z": -6.8, "angulo": 90,
    "sitio": {
        "en": "Nelly is waiting for you in\\nher office. So don't keep\\nher waiting!",
        "es": "Nelly te está esperando en\\nsu despacho. ¡Así que no\\nla hagas esperar!",
        "fr": "Nelly t'attend dans son\\nbureau. Alors ne la fais\\npas attendre !",
        "de": "Nelly wartet in ihrem Büro\\nauf dich. Lass sie also\\nnicht warten!",
        "it": "Nelly ti aspetta nel suo\\nufficio. Quindi non farla\\naspettare!",
    },
    "sitio_repetido": True,
    "ocultar_npc": True, "npc_unidad": 0x0D, "npc_guiones": [91100000, 91110000],
    "npc_cond": [(0x7004, 0x10011, 0x9A9), (0x7006, 0x10015, 2)],
    "ropa_mapa": 0x19B,                            # la suya de siempre (uniforme de Nelly)
    "nombre_equipo": {"en": "%s & Friends", "es": "%s y amigas", "fr": "%s et amies",
                      "de": "%s & Co.", "it": "%s e amiche"},
    "pachanga": {
        "partido": 90, "equipo": 709, "guion": 94200090,
        "equipo_origen": 1, "jugadores_sueltos": True,   # Raimon: escudo y ropa; huecos nuevos
        "jugadores": [0x9AB, 0x9A5, 0x9AA, 0x9A9],     # Silvia, Aurelia, Celia, Nelly
        "capitan": 0x9AB,
        "formacion": 107, "partido_regla": 134, "regla": 0x1A,
        "nivel": 50, "musica": 7, "premio": 0x0A,
        "campo": 20,                                   # Raimon (delante del club; mf50)
    },
    "textos": {
        "previas": [{
            "en": "Do you seriously think I'd\\nplay football with you?",
            "es": "¿En serio crees que voy\\na jugar contigo?",
            "fr": "Tu crois sérieusement que\\nje vais jouer avec toi ?",
            "de": "Glaubst du im Ernst, dass\\nich mit dir spiele?",
            "it": "Credi davvero che giocherò\\ncon te?",
        }, {
            "en": "You really want me\\nto join the team?",
            "es": "¿De verdad quieres que\\nentre en el equipo?",
            "fr": "Tu veux vraiment que je\\nrejoigne l'équipe ?",
            "de": "Willst du wirklich, dass\\nich ins Team komme?",
            "it": "Vuoi davvero che entri\\nnella squadra?",
        }],
        "reto": {
            "en": "Hmph. If you can beat me,\\nI'll think about it.\\nFirst to score wins!",
            "es": "Hmpf. Si puedes vencerme,\\nme lo pensaré. ¡El primero\\nque marque gana!",
            "fr": "Hmpf. Si tu me bats,\\nj'y réfléchirai. Le premier\\nqui marque gagne !",
            "de": "Hmpf. Wenn du mich schlägst,\\ndenke ich darüber nach.\\nWer zuerst trifft, gewinnt!",
            "it": "Hmpf. Se riesci a battermi,\\nci penserò. Chi segna\\nper primo vince!",
        },
        "derrota": {
            "en": "Is that all? The chairman's\\ndaughter doesn't play with\\njust anyone.",
            "es": "¿Eso es todo? La hija del\\ndirector no juega con\\ncualquiera.",
            "fr": "C'est tout ? La fille du\\ndirecteur ne joue pas avec\\nn'importe qui.",
            "de": "Das war alles? Die Tochter\\ndes Direktors spielt nicht\\nmit jedem.",
            "it": "Tutto qui? La figlia del\\npreside non gioca con\\nchiunque.",
        },
        "victoria": {
            "en": "If it's you asking, Mark...\\nI accept. But don't get\\nany ideas!",
            "es": "Si me lo pides tú, Mark...\\nacepto. ¡Pero no te hagas\\nilusiones!",
            "fr": "Si c'est toi qui demandes,\\nMark... j'accepte. Mais ne\\nte fais pas d'idées !",
            "de": "Wenn du fragst, Mark...\\nnehme ich an. Aber bild\\ndir nichts ein!",
            "it": "Se me lo chiedi tu, Mark...\\naccetto. Ma non farti\\nstrane idee!",
        },
        "partido": {
            "en": "Raimon's managers are\\ngoing all out!",
            "es": "¡Las gerentes del Raimon\\nvamos a por todas!",
            "fr": "Les managers de Raimon\\nvont tout donner !",
            "de": "Raimons Managerinnen\\ngeben alles!",
            "it": "Le manager della Raimon\\ndaranno il massimo!",
        },
    },
}]
def dialogo_gerente(en, es, fr, de, it):
    return dict(en=en, es=es, fr=fr, de=de, it=it)


# Slot 01: actor de campo 0x100, posición actual (+0x78), en mr02b05.
GERENTES.append({
    "nombre": "Silvia Woods", "unidad": 0x9AB, "nivel": 10,
    "tipo": "ojeo", "rango_ojeo": 99, "guion_base": 10070014, "guion": 10070031,
    "mapa_viejo": "mr01i03", "mapa": "mr02b05",
    "x": -10208 / 4096, "y": 856 / 4096, "z": -50968 / 4096, "angulo": 90,
    "sitio": dialogo_gerente(
        "Silvia said she'd wait\\nnear your house, Mark.",
        "Silvia dijo que te espera\\ncerca de tu casa, Mark.",
        "Silvia t'attend près de\\nchez toi, Mark.",
        "Silvia wartet in der Nähe\\nvon deinem Haus, Mark.",
        "Silvia ti aspetta vicino\\na casa tua, Mark."),
    "sitio_repetido": True,
    "ocultar_npc": True, "npc_unidad": 0x0F, "npc_guiones": [91100000, 91110000],
    "npc_cond": [(0x7004, 0x10011, 0x9AB), (0x7006, 0x10015, 2)],
    "ropa_mapa": 0x197,
    "nombre_equipo": dict(GERENTES[0]["nombre_equipo"], es="%s y Amigas"),
    "pachanga": dict(GERENTES[0]["pachanga"], partido=89, equipo=710, guion=94200089),
    "textos": {
        "previas": [
            dialogo_gerente("I haven't played since\\nwhat happened to Erik...",
                           "Desde lo que pasó con Erik,\\nno he vuelto a jugar...",
                           "Depuis l'accident d'Erik,\\nje n'ai plus joué...",
                           "Seit Eriks Unfall habe ich\\nnicht mehr gespielt...",
                           "Dopo quello che è successo\\na Erik non ho più giocato..."),
            dialogo_gerente("Do you still want me on\\nyour team, Mark?",
                           "¿Aun así quieres que\\njuegue contigo, Mark?",
                           "Tu veux quand même de moi\\ndans ton équipe, Mark ?",
                           "Willst du mich trotzdem\\nin deinem Team, Mark?",
                           "Mi vuoi lo stesso nella\\ntua squadra, Mark?")],
        "reto": dialogo_gerente("Then let's play a game!\\nFirst goal wins!",
                               "¡Pues juguemos, Mark!\\n¡Quien marque primero gana!",
                               "Alors, on joue ?\\nLe premier but gagne !",
                               "Dann lass uns spielen!\\nDas erste Tor entscheidet!",
                               "Allora giochiamo!\\nVince chi segna per primo!"),
        "partido": dialogo_gerente("Let's have fun out there!", "¡Vamos a divertirnos!",
                                  "Amusons-nous bien !", "Habt Freude am Spiel!",
                                  "Divertiamoci!"),
        "derrota": dialogo_gerente("I missed this! Shall we\\nplay again sometime?",
                                  "¡Cuánto extrañaba jugar!\\n¿Jugamos otra vez, Mark?",
                                  "Ça m'avait manqué !\\nOn remet ça, Mark ?",
                                  "Das hat mir gefehlt!\\nSpielen wir bald wieder?",
                                  "Quanto mi mancava!\\nGiochiamo ancora, Mark?"),
        "victoria": dialogo_gerente("I've always wanted to be\\non your team, Mark!",
                                   "Siempre quise jugar en\\ntu equipo, Mark. ¡Gracias!",
                                   "J'ai toujours voulu jouer\\ndans ton équipe, Mark !",
                                   "Ich wollte schon immer in\\ndeinem Team spielen, Mark!",
                                   "Ho sempre sognato di\\ngiocare con te, Mark!"),
    },
})

DESPEDIDA_CELIA = dialogo_gerente(
    "Scout me, Mark? All right!\\nBut first, come find me!",
    "¿Quieres ficharme, Mark?\\n¡Primero tendrás que\\nencontrarme!",
    "Tu veux me recruter, Mark ?\\nAlors, trouve-moi d'abord !",
    "Du willst mich anwerben?\\nDann such mich erst, Mark!",
    "Vuoi reclutarmi, Mark?\\nPrima devi trovarmi!")

GERENTES.append({
    "nombre": "Celia Hills", "unidad": 0x9AA, "nivel": 10,
    "tipo": "ojeo", "rango_ojeo": 98, "guion_base": 10070014, "guion": 10050010,
    "mapa_viejo": "mr01i03", "mapa": "mr01i24",
    "x": 5488 / 4096, "y": 572 / 4096, "z": -4726 / 4096, "angulo": 90,
    "sitio": dialogo_gerente(
        "My whereabouts? A reporter\\nnever reveals her sources!\\nYou'll have to find me.",
        "¿Dónde estoy? ¡Eso se queda\\nfuera de la entrevista!\\nTendrás que buscarme.",
        "Où je suis ? Une journaliste\\nprotège ses sources !\\nÀ toi de me trouver.",
        "Wo ich bin? Das bleibt\\nmein Geheimnis. Du musst\\nmich schon suchen!",
        "Dove sono? Una giornalista\\nprotegge le sue fonti!\\nTocca a te trovarmi."),
    "sitio_repetido": True, "ocultar_npc": True, "npc_unidad": 14,
    "npc_guiones": [91100000, 91110000],
    "npc_cond": [(0x7004, 0x10011, 0x9AA), (0x7006, 0x10015, 2)],
    "ropa_mapa": 0x19C,
    "nombre_equipo": GERENTES[1]["nombre_equipo"].copy(),
    "pachanga": dict(GERENTES[0]["pachanga"], partido=88, equipo=711, guion=94200088, campo=23),
    "textos": {
        "previas": [dialogo_gerente(
            "You found me! Jude says\\nI ask too many questions.",
            "¡Me encontraste! Mi hermano\\nJude dice que hago\\ndemasiadas preguntas.",
            "Trouvée ! Mon frère Jude dit\\nque je pose trop de questions.",
            "Gefunden! Mein Bruder Jude\\nmeint, ich frage zu viel.",
            "Mi hai trovata! Mio fratello\\nJude dice che faccio\\ntroppe domande."),
            dialogo_gerente(
            "Just one more, Mark. Got\\nroom for me on your team?",
            "Solo una más, Mark. ¿Tienes\\nsitio para mí en el equipo?",
            "Une dernière, Mark. Tu as\\nune place pour moi ?",
            "Eine letzte Frage, Mark.\\nIst Platz für mich im Team?",
            "Una domanda ancora, Mark.\\nC'è posto per me in squadra?")],
        "reto": dialogo_gerente(
            "Grab a ball, then! First\\ngoal makes the headlines!",
            "¡Vamos al campo! Quien meta\\nel primer gol se lleva\\nel titular.",
            "Au terrain ! Le premier but\\nfera la une !",
            "Auf zum Platz! Das erste Tor\\nschafft es in die Zeitung!",
            "In campo! Il primo gol\\nfinisce in prima pagina!"),
        "partido": dialogo_gerente(
            "Who's got today's scoop?", "¡A ver quién da la noticia!",
            "Qui fera la une ?", "Wer macht Schlagzeilen?", "Chi farà notizia oggi?"),
        "derrota": dialogo_gerente(
            "I can see the headline now!\\nFancy a rematch, Mark?",
            "¡Ya tengo mi titular!\\n¿Quieres la revancha, Mark?",
            "J'ai mon titre ! Tu veux\\nta revanche, Mark ?",
            "Ich habe meinen Titel!\\nNoch eine Runde, Mark?",
            "Ho già il titolo! Vuoi\\nla rivincita, Mark?"),
        "victoria": dialogo_gerente(
            "Hold the front page! Jude,\\nyour sister made the team!",
            "¡Paren las rotativas!\\n¡Jude, tu hermana acaba\\nde entrar al equipo!",
            "Stoppez les rotatives !\\nJude, ta sœur fait partie\\nde l'équipe !",
            "Stoppt die Presse! Jude,\\ndeine Schwester ist im Team!",
            "Fermate le rotative! Jude,\\ntua sorella è in squadra!"),
    },
})

# Slot 02: pista de tenis. Slot 03: alumna Raimon 19, NPC de conversación.
GERENTES.append({
    "nombre": "Aurelia Dingle", "unidad": 0x9A5, "nivel": 10,
    "tipo": "ojeo", "rango_ojeo": 97, "guion_base": 10070014, "guion": 10050009,
    "mapa_viejo": "mr01i03", "mapa": "mr01b02",
    "x": 79728 / 4096, "y": 1136 / 4096, "z": 28984 / 4096, "angulo": 90,
    "ropa_mapa": 0x195,
    "sitio_repetido": True,
    "sitio": dialogo_gerente(
        "Aurelia is under the tree\\nby the tennis courts.",
        "Aurelia te espera bajo el\\nárbol de la pista de tenis.",
        "Aurelia est sous l'arbre,\\nprès du court de tennis.",
        "Aurelia wartet unterm Baum\\nam Tennisplatz.",
        "Aurelia ti aspetta sotto\\nl'albero al campo da tennis."),
    "nombre_equipo": GERENTES[1]["nombre_equipo"].copy(),
    "pachanga": dict(GERENTES[0]["pachanga"], partido=87, equipo=712, guion=94200087,
                     partido_regla=111, regla=0x17, campo=23),
    "textos": {
        "previas": [dialogo_gerente(
            "Mark! Have you heard?\\nRaimon wants a new player!",
            "¡Mark! ¿Ya te enteraste?\\n¡El Raimon busca jugadora!",
            "Mark ! Tu sais quoi ? Raimon\\ncherche une joueuse !",
            "Mark, schon gehört? Raimon\\nsucht eine Spielerin!",
            "Mark, hai sentito? La Raimon\\ncerca una giocatrice!"),
            dialogo_gerente(
            "Hang on. You came for ME?",
            "Un momento... ¿Viniste\\na buscarme a mí?",
            "Attends... C'est moi que\\ntu veux recruter ?",
            "Moment... Du meinst mich?",
            "Aspetta... Cerchi proprio me?")],
        "reto": dialogo_gerente(
            "Let's see how quick you are!\\nTry taking the ball off us!",
            "¡A ver esos reflejos, Mark!\\nIntenta robarnos el balón.",
            "Voyons tes réflexes ! Viens\\nnous prendre le ballon !",
            "Zeig mal, wie flink du bist!\\nNimm uns den Ball ab!",
            "Vediamo quanto sei svelto!\\nProva a rubarci la palla!"),
        "partido": dialogo_gerente("Eyes on the ball, Mark!", "¡Ojo al balón, Mark!",
            "Suis le ballon, Mark !", "Augen auf den Ball, Mark!", "Occhio alla palla, Mark!"),
        "derrota": dialogo_gerente("Looking for this, Mark?\\nFancy another try?",
            "¿Buscabas esto, Mark?\\n¿Lo intentamos de nuevo?",
            "Tu cherches ça, Mark ?\\nOn recommence ?", "Suchst du den Ball, Mark?\\nNoch ein Versuch?",
            "Cercavi questa, Mark?\\nCi riproviamo?"),
        "victoria": dialogo_gerente("You got it! Wait till Silvia\\nhears I'm on the team!",
            "¡Me la quitaste! ¡Qué cara\\npondrá Silvia cuando sepa\\nque estoy en el equipo!",
            "Bien joué ! J'ai hâte de dire\\nà Silvia que je suis prise !",
            "Erwischt! Silvia wird Augen\\nmachen, wenn sie das hört!",
            "Presa! Chissà che faccia farà\\nSilvia quando lo saprà!"),
    },
})

GUIONES_REUSADOS |= {g["guion"] for g in GERENTES}
UNIDADES_GERENTES = {0x9A9, 0x9AA, 0x9AB, 0x9A5}   # Nelly, Celia, Silvia y Aurelia (jugadoras)

MOD_TXT_GERENTES = {
    'nombre': 'Gerentes',
    'nombre_en': 'Managers',
    'nombre_fr': 'Managers',
    'nombre_de': 'Managerinnen',
    'nombre_it': 'Manager',
    'descripcion': 'Permite fichar a las gerentes al terminar la historia.',
    'descripcion_en': 'Lets you recruit the managers after finishing the story.',
    'descripcion_fr': "Permet de recruter les managers après avoir terminé l'histoire.",
    'descripcion_de': 'Ermöglicht es, die Managerinnen nach dem Ende der Geschichte anzuwerben.',
    'descripcion_it': 'Permette di reclutare le manager dopo aver finito la storia.',
    'desbloqueo': 'Al terminar la historia.',
    'desbloqueo_en': 'After finishing the story.',
    'desbloqueo_fr': "Après avoir terminé l'histoire.",
    'desbloqueo_de': 'Nach dem Ende der Geschichte.',
    'desbloqueo_it': 'Dopo aver finito la storia.',
}


ROPA_MAPA = 0x191          # uniforme azul de la escuela Raimon en el mapa (ficha de personaje +0xA8)
ROPA_CHICAS = 0x195        # uniforme gris de las alumnas de Raimon (mismo cuerpo que Nelly y Silvia)


# BGR555 nativo de la opción C. Columna de origen: Silvia 0x197.
# Los índices se mantienen; cada entrada empareja un color original y su destino.
MARINO_MAPA = {
    (4,12,7): (4,5,8), (6,18,11): (7,8,12),
    (7,11,4): (3,5,11), (9,18,6): (5,8,16), (12,25,10): (8,12,21),
}
MARINO_LAZO = {
    (8,8,5): (3,4,10), (10,12,6): (4,7,16),
    (12,16,6): (7,11,22), (15,18,8): (12,17,27),
}


def paleta_marino(pieza, tonos):
    def color(rgb):
        return rgb[0] | rgb[1] << 5 | rgb[2] << 10

    comprimida = pieza[:1] == b"\x10" and 0 < int.from_bytes(pieza[1:4], "little") <= 1024
    pal = bytearray(N.lz10_des(pieza) if comprimida else pieza)
    convertir = {color(a): color(b) for a, b in tonos.items()}
    # Solo trabajar sobre la paleta. Algunas piezas tienen una cabecera de paquete.
    if 8 <= len(pal) <= 32 and len(pal) % 2 == 0:
        offset, longitud = 0, len(pal)
    elif len(pal) >= 44 and struct.unpack_from("<I", pal, 8)[0] == 32:
        offset, longitud = struct.unpack_from("<I", pal, 4)[0], 32
    else:
        raise ValueError(f"Formato inesperado de paleta de uniforme ({len(pal)} bytes)")
    valores = struct.unpack_from(f"<{longitud // 2}H", pal, offset)
    if not convertir.keys() <= {v & 0x7FFF for v in valores}:
        raise ValueError("La paleta de origen no coincide con la columna Silvia de la referencia")
    for i, v in enumerate(valores):
        if v & 0x7FFF in convertir:
            struct.pack_into("<H", pal, offset + 2*i, convertir[v & 0x7FFF] | (v & 0x8000))
    return N.lz10_com(pal) if comprimida else bytes(pal)


def leer_banco_paletas(rom, paquete):
    base = "/data_iz/" + paquete
    h = N.archivo_rom(rom, base + ".pkh")
    b = N.archivo_rom(rom, base + ".pkb")
    if len(h) < 48 or h[:16] != b"PackNum 20080626":
        raise ValueError(f"{base}: cabecera PackNum inesperada")
    tam, tipo, _, n, alineacion, fijo = struct.unpack_from("<4H2I", h, 16)
    if tipo > 3 or tam != len(h) or not n:
        raise ValueError(f"{base}: indice de paletas invalido")
    ancho = (12, 8, 8, 4)[tipo]
    fin = 48 + n * ancho
    if fin > len(h):
        raise ValueError(f"{base}: indice truncado")
    ids = []
    piezas = {}
    for k in range(n):
        p = 48 + k * ancho
        ident = struct.unpack_from("<I", h, p)[0]
        of = struct.unpack_from("<I", h, p + 4)[0] if tipo in (0, 1) else k * fijo
        sz = struct.unpack_from("<I", h, p + ancho - 4)[0] if tipo in (0, 2) else fijo
        if (ids and ident <= ids[-1]) or of + sz > len(b) or (tipo == 2 and sz > fijo):
            raise ValueError(f"{base}: entrada {ident} invalida")
        ids.append(ident)
        piezas[ident] = b[of:of + sz]
    return h, b, tipo, fijo, alineacion, fin, piezas


def ampliar_banco_paletas(banco, nuevo, datos):
    h, b, tipo, fijo, alineacion, fin, piezas = banco
    n = len(piezas)
    if nuevo <= max(piezas) or (tipo in (1, 3) and len(datos) != fijo):
        raise ValueError("Entrada incompatible con el banco de paletas")
    entrada = struct.pack("<I", nuevo)
    if tipo in (0, 1):
        of = len(b) + (-len(b) % max(1, alineacion))
        cuerpo = b.ljust(of, b"\0") + datos
        entrada += struct.pack("<I", of)
    else:
        if len(datos) > fijo:
            raise ValueError("Paleta mayor que el espacio reservado")
        of = n * fijo
        cuerpo = b[:of].ljust(of, b"\0") + datos.ljust(fijo, b"\0") + b[of:]
    if tipo in (0, 2):
        entrada += struct.pack("<I", len(datos))
    cab = bytearray(h[:fin] + entrada + h[fin:])
    cab.extend(bytes(-len(cab) % 16))
    struct.pack_into("<H", cab, 16, len(cab))
    struct.pack_into("<H", cab, 22, n + 1)
    if tipo == 0:
        struct.pack_into("<I", cab, 28, max(fijo, len(datos)))
    return bytes(cab), cuerpo


def paleta_lazo_celia(rom, pieza):
    # El cuerpo FAB proporciona los índices de los cuatro tonos de la pajarita.
    # En la PPU el mismo índice representa la misma zona del dibujo.
    if len(pieza) != 32:
        return paleta_marino(pieza, MARINO_LAZO)
    pac = fab_pac(rom, FAB_GRIS_NORMAL)
    offset = struct.unpack_from("<I", pac, 4)[0]
    colores = struct.unpack_from("<16H", pac, offset)
    lazo_fab = [(8, 2, 5), (13, 2, 8), (18, 2, 11), (23, 3, 15)]
    pal = bytearray(pieza)
    for rgb, destino in zip(lazo_fab, MARINO_LAZO.values()):
        original = rgb[0] | rgb[1] << 5 | rgb[2] << 10
        indice = [v & 0x7fff for v in colores].index(original)
        previo = struct.unpack_from("<H", pal, 2 * indice)[0]
        r, g, b = destino
        struct.pack_into("<H", pal, 2 * indice, (previo & 0x8000) | r | g << 5 | b << 10)
    return bytes(pal)


def crear_uniforme_celia(rom):
    ruta = "data_iz/logic/wearset.dat"
    tabla = N.archivo_rom(rom, "/" + ruta)
    if len(tabla) % 12 or len(tabla) < 0x198 * 12:
        raise ValueError("wearset.dat no contiene la ropa 0x197 completa")
    ropa = len(tabla) // 12
    registro = bytearray(tabla[0x197 * 12:0x198 * 12])
    bancos = [(campo, paquete, leer_banco_paletas(rom, paquete))
              for campo, paquete in [(2, "face2d/ppu"), (6, "spr/char/ppb")]]
    nuevo = 1 + max(max(banco[-1]) for _, _, banco in bancos)
    if nuevo > 0xffff:
        raise ValueError("El identificador de paleta excede el campo de wearset.dat")
    salida = {}
    for campo, paquete, banco in bancos:
        origen = struct.unpack_from("<H", registro, campo)[0]
        piezas = banco[-1]
        if origen not in piezas:
            raise ValueError(f"{paquete}: la ropa 0x197 pide la paleta {origen}, ausente en la ROM")
        pal = (paleta_lazo_celia(rom, piezas[origen]) if campo == 2 else
               paleta_marino(piezas[origen], MARINO_MAPA))
        base = "data_iz/" + paquete
        salida[base + ".pkh"], salida[base + ".pkb"] = ampliar_banco_paletas(banco, nuevo, pal)
        struct.pack_into("<H", registro, campo, nuevo)
    salida[ruta] = tabla + registro
    print(f"Celia C marino: ropa 0x{ropa:X}, paletas {nuevo}")
    return ropa, salida


def chicas_grises(rom, ub, mas_fab=(), mas_pcb=()):
    """Chicas fichables (unitbase +0x52 = 2 y con fila en usearch) que pueden llevar el
    uniforme gris: hace falta el cuerpo del retrato (face2d/fab: w0*1000000 + w1*10000 +
    tamano*100 + forma, 0x021344AC) y el del mapa (spr/char/pcb: (tamano == 1 ? 10000 : 0)
    + w4*100 + 50, 0x021349C4). Sin ellos (8 de cuerpo grande y 7 con el retrato de forma de
    chico) se quedan con la ropa de siempre hasta que se dibujen. Pedido del usuario el
    2026-11-22. En el 3D el gris no tiene modelo: el juego usa el cuerpo 0 (wearset +8 = 0),
    como con la ropa de Nelly o Silvia."""
    w = N.archivo_rom(rom, "/data_iz/logic/wearset.dat")
    fab = {i for i, _ in N.pk_leer(N.archivo_rom(rom, "/data_iz/face2d/fab.pkh"), N.archivo_rom(rom, "/data_iz/face2d/fab.pkb"))}
    pcb = {i for i, _ in N.pk_leer(N.archivo_rom(rom, "/data_iz/spr/char/pcb.pkh"), N.archivo_rom(rom, "/data_iz/spr/char/pcb.pkb"))}
    fab |= set(mas_fab); pcb |= set(mas_pcb)            # dibujos que anade este mod
    us = N.archivo_rom(rom, "/data_iz/logic/en/usearch.dat")
    fichables = {struct.unpack_from("<H", us, j * 56 + 42)[0] for j in range(len(us) // 56)}
    e = w[ROPA_CHICAS * 12:ROPA_CHICAS * 12 + 12]
    si, no, vistas = [], [], set()
    for k in range(len(ub) // 96):
        r = ub[k * 96:(k + 1) * 96]
        u = struct.unpack_from("<H", r, 0x42)[0]
        if u in vistas or u not in fichables or r[0x52] != 2: continue
        vistas.add(u)
        tam, forma = r[0x54], r[0x46]
        # solo las que van con el uniforme azul de Raimon (no Nelly, Silvia, Celia ni las
        # que ya llevan el gris o su propia ropa)
        if struct.unpack_from("<H", r, 0x50)[0] != ROPA_MAPA: continue
        ok = (e[0] * 1000000 + e[1] * 10000 + tam * 100 + forma in fab
              and (10000 if tam == 1 else 0) + struct.unpack_from("<H", e, 4)[0] * 100 + 50 in pcb)
        (si if ok else no).append(u)
    return si, no
# ---- Uniforme gris para las chicas de cuerpo grande (pedido del usuario, 2026-11-22) ----
# El juego no trae el cuerpo grande del uniforme gris ni en el mapa (spr/char/pcb 17050)
# ni en el retrato (face2d/fab 1700100), asi que esas 8 chicas (Yuma, Daisy, Brook...)
# se quedaban con el azul. El mod los anade como piezas nuevas de esos paquetes
# (pk/spr/char/pcb/17050.lz, pk/face2d/fab/1700100.lz; el complemento las mete en el
# paquete de la ROM que se llama igual).
PCB_GRIS = 7050            # cuerpo normal del uniforme gris en el mapa (wearset +4 = 70, variante 50)
PCB_GRIS_GRANDE = 17050    # el grande: 10000 + 70 * 100 + 50 (0x021349C4)
FAB_GRIS_NORMAL = 1700005  # retrato: cuerpo normal de chica (forma 5)
FAB_GRIS_GRANDE = 1700100  # retrato: cuerpo grande (tamano 1, forma 0: las 8 tienen forma 0)


def pcb_estirar(c, frac=0.8, fijas=4):
    """Una pieza de 32 filas un pixel mas alta: sube lo de arriba y repite una fila de la
    cintura. Es lo que separa el cuerpo grande del normal en el uniforme azul (9050 ->
    19050: mismas piernas, el resto 1 px mas arriba); con estos valores el 9050 estirado
    es el que mas se parece al 19050 de verdad."""
    filas = [y for y in range(len(c)) if any(c[y])]
    if not filas or filas[0] == 0: return [r[:] for r in c]
    top, bot = filas[0], filas[-1]
    lim = bot - fijas
    if lim <= top: return [r[:] for r in c]
    m = top + int((lim - top) * frac)
    n = [r[:] for r in c]
    for y in range(top - 1, m): n[y] = c[y + 1][:]
    n[m] = c[m][:]
    return n


def pcb_gris_grande(rom):
    """pcb 17050 a partir del 7050. Formato del pcb (spr/char/pcb.pkb, LZ10):
    cabecera de 6 u32 [2, 0x20, 0x10F8, 0x1120, tamano de los pixeles, el mismo + 0x1100];
    en 0x20: [0x10, 0x7F4, 0x10F8, 0x1118], animaciones (iguales en todos los cuerpos) y en
    0x20 + 0x7F4 la tabla de 72 cuadros (u16 numero, u16 3, desplazamientos). Cada cuadro
    (28 bytes): 16, 31, ancho, alto, 1, x, y, atributos OAM, tamano, desplazamiento de sus
    pixeles desde 0x1120 (4bpp lineales; piezas de 32x32 o 16x32 y la sombra de 8x8).
    Se estira cada pieza de 32 filas (la sombra no) y se deja todo lo demas igual."""
    pk = dict(N.pk_leer(N.archivo_rom(rom, "/data_iz/spr/char/pcb.pkh"), N.archivo_rom(rom, "/data_iz/spr/char/pcb.pkb")))
    d = bytearray(N.lz10_des(pk[PCB_GRIS]))
    cab = struct.unpack_from("<6I", d, 0)
    if cab[:4] != (2, 0x20, 0x10F8, 0x1120) or len(d) != 0x20 + cab[5]:
        sys.exit(f"pcb {PCB_GRIS}: formato inesperado")
    B, P = cab[1], cab[3]
    tabla = B + struct.unpack_from("<I", d, B + 4)[0]
    n = struct.unpack_from("<H", d, tabla)[0]
    piezas = {}
    for k in range(n):
        r = struct.unpack_from("<4H I 2H 3I", d, B + struct.unpack_from("<I", d, tabla + 4 + 4 * k)[0])
        if r[3] == 32: piezas[r[9]] = r[2]
    for off, w in piezas.items():
        base = P + off
        c = [[(d[base + (y * w + x) // 2] >> (4 * (x & 1))) & 15 for x in range(w)] for y in range(32)]
        s = pcb_estirar(c)
        for y in range(32):
            for x in range(0, w, 2):
                d[base + (y * w + x) // 2] = s[y][x] | (s[y][x + 1] << 4)
    return N.lz10_com(bytes(d))


def png_leer(ruta):
    """PNG sin librerias: devuelve (ancho, alto, filas de (r, g, b, a))."""
    import zlib
    d = open(ruta, "rb").read()
    if d[:8] != b"\x89PNG\r\n\x1a\n": sys.exit(f"{ruta}: no es un PNG")
    o, idat, pal, trns = 8, b"", None, None
    while o < len(d):
        ln, tp = struct.unpack_from(">I4s", d, o); cu = d[o + 8:o + 8 + ln]; o += 12 + ln
        if tp == b"IHDR": w, h, bits, tipo, _, _, inter = struct.unpack(">IIBBBBB", cu)
        elif tp == b"PLTE": pal = [tuple(cu[i:i + 3]) for i in range(0, len(cu), 3)]
        elif tp == b"tRNS": trns = cu
        elif tp == b"IDAT": idat += cu
    if bits != 8 or inter or tipo not in (2, 3, 6):
        sys.exit(f"{ruta}: guardalo como PNG de 8 bits (RGB, RGBA o con paleta), sin entrelazar")
    bpp = {2: 3, 3: 1, 6: 4}[tipo]
    raw = zlib.decompress(idat); filas, prev, o = [], bytearray(w * bpp), 0
    for _ in range(h):
        f = raw[o]; lin = bytearray(raw[o + 1:o + 1 + w * bpp]); o += 1 + w * bpp
        for i in range(len(lin)):
            a = lin[i - bpp] if i >= bpp else 0; b = prev[i]; c = prev[i - bpp] if i >= bpp else 0
            if f == 1: lin[i] = (lin[i] + a) & 255
            elif f == 2: lin[i] = (lin[i] + b) & 255
            elif f == 3: lin[i] = (lin[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                lin[i] = (lin[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = lin
        if tipo == 3:
            filas.append([pal[v] + ((trns[v] if trns and v < len(trns) else 255),) for v in lin])
        elif tipo == 2:
            filas.append([tuple(lin[i:i + 3]) + (255,) for i in range(0, len(lin), 3)])
        else:
            filas.append([tuple(lin[i:i + 4]) for i in range(0, len(lin), 4)])
    return w, h, filas


def fab_pac(rom, fab_id):
    pk = dict(N.pk_leer(N.archivo_rom(rom, "/data_iz/face2d/fab.pkh"), N.archivo_rom(rom, "/data_iz/face2d/fab.pkb")))
    return bytearray(N.lz10_des(pk[fab_id]))


def fab_colores(pac):
    """PAC del retrato: [4, (desp, tam) x 4] = paleta (16 BGR555), mapa de 64 tiles,
    tiles 4bpp (64x64 en tiles de 8x8, en orden), cierre."""
    po = struct.unpack_from("<I", pac, 4)[0]
    cols = []
    for k in range(16):
        v = struct.unpack_from("<H", pac, po + 2 * k)[0]
        cols.append(((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31))
    return cols


def fab_desde_png(rom, ruta):
    """Retrato del cuerpo grande gris (1700100) desde un PNG de 64x64 del usuario. Usa la
    paleta del cuerpo gris normal (1700005): cada pixel va al color mas parecido; los
    transparentes (alfa < 128) o del color 0 de la paleta, al fondo."""
    pac = fab_pac(rom, FAB_GRIS_NORMAL)
    if struct.unpack_from("<I", pac, 0)[0] != 4 or len(pac) != 2288:
        sys.exit(f"fab {FAB_GRIS_NORMAL}: formato inesperado")
    w, h, filas = png_leer(ruta)
    if (w, h) != (64, 64): sys.exit(f"{ruta}: tiene que ser de 64x64 (es de {w}x{h})")
    cols = fab_colores(pac)
    def indice(p):
        if p[3] < 128: return 0
        return min(range(1, 16), key=lambda k: sum((p[i] - cols[k][i]) ** 2 for i in range(3)))
    to = struct.unpack_from("<I", pac, 4 + 8 * 2)[0]
    for t in range(64):
        tx, ty = t % 8, t // 8
        for y in range(8):
            for x in range(0, 8, 2):
                a = indice(filas[ty * 8 + y][tx * 8 + x]); b = indice(filas[ty * 8 + y][tx * 8 + x + 1])
                pac[to + t * 32 + y * 4 + x // 2] = a | (b << 4)
    return N.lz10_com(bytes(pac))


def fuente_nftr(v):
    """Anchos de una fuente NFTR del juego: {codigo: avance}."""
    mapa, anchos, cw = {}, {}, 0
    o = 0x10
    while o + 8 <= len(v):
        tag, sz = v[o:o + 4], struct.unpack_from("<I", v, o + 4)[0]
        if tag == b"PLGC": cw = v[o + 8]
        elif tag == b"HDWC":
            wf, wl = struct.unpack_from("<HH", v, o + 8)
            for g in range(wf, wl + 1): anchos[g] = v[o + 16 + 3 * (g - wf) + 2]
        elif tag == b"PAMC":
            a, b, t = struct.unpack_from("<HHH", v, o + 8); q = o + 20
            if t == 0:
                base = struct.unpack_from("<H", v, q)[0]
                for k in range(a, b + 1): mapa[k] = base + k - a
            elif t == 1:
                for k in range(a, b + 1):
                    g = struct.unpack_from("<H", v, q + 2 * (k - a))[0]
                    if g != 0xFFFF: mapa[k] = g
            else:
                for i in range(struct.unpack_from("<H", v, q)[0]):
                    c, g = struct.unpack_from("<HH", v, q + 2 + 4 * i); mapa[c] = g
        if not sz: break
        o += sz
    return lambda t: sum(anchos.get(mapa.get(c, -1), cw) for c in t)


def nombre_corto(nombre, ancho, limite):
    """Como hace el juego con los nombres que no caben en la lista de Nelly ("A. Lovely",
    "T. Fielding"): la inicial del nombre y el apellido."""
    if ancho(nombre) <= limite or b" " not in nombre: return nombre
    nom, ape = nombre.split(b" ", 1)
    return nom[:1] + b". " + ape


def fab_indices(pac):
    to = struct.unpack_from("<I", pac, 4 + 8 * 2)[0]
    return [[(pac[to + ((y // 8) * 8 + x // 8) * 32 + (y % 8) * 4 + (x % 8) // 2] >> (4 * (x & 1))) & 15
             for x in range(64)] for y in range(64)]


def fab_gris_grande(rom, escala=1.45, arriba=50):
    """Retrato del cuerpo grande gris (1700100), hecho por el script: la forma y las sombras
    son las del cuerpo grande azul (1900100: chaqueta, cuello y piel donde va la barbilla de
    las cabezas grandes) con los colores del gris (1700005): azul oscuro -> marrones del
    cuello, azul -> beis de la chaqueta, adornos dorados -> beis; y el lazo rosa del gris
    ampliado (x escala) debajo de la barbilla, con su borde oscuro. Probado encima de las
    cabezas de las 8 (Yuma, Daisy, Brook, Cramer, Pullens, Choker, Henshaw, Hugland)."""
    pac = fab_pac(rom, FAB_GRIS_NORMAL)
    if struct.unpack_from("<I", pac, 0)[0] != 4 or len(pac) != 2288:
        sys.exit(f"fab {FAB_GRIS_NORMAL}: formato inesperado")
    azul = fab_pac(rom, 1900100)
    G, B = fab_indices(pac), fab_indices(azul)
    cg, cb = fab_colores(pac), fab_colores(azul)
    PIEL, LAZO = (12, 13, 14, 15), (8, 9, 10, 11)
    ropa = {1: 1, 2: 3, 3: 4, 4: 5, 5: 6, 6: 6, 7: 6, 8: 7}
    piel = {k: min(PIEL, key=lambda j: sum((cg[j][i] - cb[k][i]) ** 2 for i in range(3))) for k in PIEL}
    out = [[(piel[v] if v in PIEL else ropa[v]) if v else 0 for v in fila] for fila in B]
    lazo = [(x, y) for y in range(64) for x in range(64) if G[y][x] in LAZO]
    cx = (min(x for x, _ in lazo) + max(x for x, _ in lazo)) / 2
    y0 = min(y for _, y in lazo)
    for y in range(64):
        for x in range(64):
            a, b = int(round(cx + (x - 31.5) / escala - 0.5)), int(y0 + (y - arriba) / escala)
            if out[y][x] and 0 <= a < 64 and 0 <= b < 64 and G[b][a] in LAZO:
                out[y][x] = G[b][a]
    for y in range(64):                    # borde del lazo
        for x in range(64):
            if out[y][x] in (5, 6, 7) and any(0 <= x + dx < 64 and 0 <= y + dy < 64 and out[y + dy][x + dx] in (9, 10, 11)
                                              for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                out[y][x] = 8
    to = struct.unpack_from("<I", pac, 4 + 8 * 2)[0]
    for t in range(64):
        for y in range(8):
            for x in range(0, 8, 2):
                fila = out[(t // 8) * 8 + y]
                pac[to + t * 32 + y * 4 + x // 2] = fila[(t % 8) * 8 + x] | (fila[(t % 8) * 8 + x + 1] << 4)
    return N.lz10_com(bytes(pac))


def fab_a_png(rom, fab_id, ruta, pac=None):
    """Plantilla para dibujar: un retrato de cuerpo como PNG de 64x64 (RGBA)."""
    import zlib
    pac = pac or fab_pac(rom, fab_id); cols = fab_colores(pac)
    to = struct.unpack_from("<I", pac, 4 + 8 * 2)[0]
    raw = bytearray()
    for y in range(64):
        raw.append(0)
        for x in range(64):
            t = (y // 8) * 8 + x // 8
            v = (pac[to + t * 32 + (y % 8) * 4 + (x % 8) // 2] >> (4 * (x & 1))) & 15
            raw += bytes(cols[v]) + (b"\x00" if v == 0 else b"\xff")
    def trozo(tp, cu): return struct.pack(">I", len(cu)) + tp + cu + struct.pack(">I", zlib.crc32(tp + cu))
    open(ruta, "wb").write(b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0))
                          + trozo(b"IDAT", zlib.compress(bytes(raw))) + trozo(b"IEND", b""))


GUION_ROPA = 92020800      # tiene 0x3058 [unidad, 0, ropa] (Maddie con la de los Kids, 0x29)


def guion_nuevo(f, base, plantilla_ropa):
    """Copia del guion de fichaje con el nuevo sitio, posicion y nivel. Devuelve
    (instrucciones, cabecera, claves de los textos de Nelly de las funciones 2-4).
    Ropa en el mapa: los guiones de fichaje crean al jugador con 0x3058 [0x20006, 0] y el
    juego le pone su ropa de siempre (a Maddie la de los Kids, 0x29; a los de los Sallys,
    el uniforme azul de Raimon, 0x191, el mismo que llevan Mark y los suyos en el mapa).
    Con un tercer argumento (como hace la historia: 0x3058 [unidad, 0, ropa]) todos salen
    con el uniforme de Raimon (pedido por el usuario el 2026-11-21)."""
    cab, ins = N.ssd_leer(base)
    for k, x in enumerate(ins):
        if not x.etiqueta and x.op == 0x3058 and x.argc == 2 and x.tipo(0) == 5 and x.arg(0) == 0x20006:
            y = con_tipo(plantilla_ropa.copia(), 0, 5)
            y.idx = x.idx
            y.set(0, 0x20006); y.set(1, x.arg(1)); y.set(2, f.get("ropa_mapa", ROPA_MAPA))
            ins[k] = y
    for x in ins:
        if x.op == 0x7001 and x.argc == 2 and x.arg(0) == 0x20009:          # EventNo
            x.set(1, f["guion"])
        elif x.op == 0x7001 and x.argc == 2 and x.arg(0) == 0x20008:        # Lv (de Nelly) -> fijo
            x.raw[8] = (x.raw[8] & 0x0F) | (1 << 4)                          # arg 1: variable -> numero
            x.set(1, f["nivel"])
        elif x.op == 0x305A and x.arg(0) == 0x20006 and "x" in f:            # posicion
            x.set(2, int(f["x"] * 4096)); x.set(3, int(f["y"] * 4096)); x.set(4, int(f["z"] * 4096))
        elif x.op == 0x305C and x.arg(0) == 0x20006 and "x" in f:            # orientacion
            x.set(2, f["angulo"] * 4096)
    fun = 0
    textos = []
    for x in ins:
        if x.op == 0x3001: fun = x.arg(0)
        if x.op == 0x301D and fun in (2, 3, 4): textos.append(x.idx)
    return ins, cab, textos


def con_tipo(x, k, tipo):
    """Cambia el tipo del argumento k (nibble de la cabecera de tipos)."""
    b = 8 + k // 2
    x.raw[b] = (x.raw[b] & 0x0F) | (tipo << 4) if k % 2 else (x.raw[b] & 0xF0) | tipo
    return x


def funcion_hablar(ins, f, E):
    """Reescribe la funcion 7 (al hablar con el, 0x1014), que es la ultima del guion, y
    anade detras la funcion 8 (0x1013, vuelta del partido). Copia lo que hacen los guiones
    de ojeo del juego que te retan a una pachanga (1002xxxx, p. ej. 10020001):
      antes:   0x10007 = 1, marca propia, 0x40A4 [unidad], 0x4046 [partido], 0x4058 [4],
               0x4016 [2] y el efecto de entrada del encuentro;
      despues: funcion 0x1013 del mismo guion; 0x10024 = 1 si has ganado (lo pone el guion
               del partido) -> 0x3003 [1, 61000001, 0x2000], 0x3004 [1], dialogo y fichaje;
               al final 0x10007 = 0 y 0x10024 = 0.
    Devuelve (instrucciones, cambio de clave del texto de la pregunta, textos nuevos
    [(clave, posicion del argumento, nombre del texto o (indice, posicion) del encuentro)]).
    Los argumentos de texto se numeran despues (numerar_textos)."""
    p = f["pachanga"]
    k7 = next(k for k, x in enumerate(ins) if x.op == 0x3001 and x.arg(0) == 7)
    kb = next(k for k in range(k7, len(ins)) if ins[k].op == 0x6001 and ins[k].arg(0) == 0)
    viejo = ins[kb:]
    if not (viejo[-1].op == 0x6002 and viejo[-1].arg(0) == 0 and viejo[-1].arg(1) == viejo[0].idx):
        sys.exit("La funcion 7 del guion de fichaje no es la ultima: no la puedo reescribir")
    busca = lambda op, cond=lambda x: True: next(x for x in viejo if x.op == op and cond(x)).copia()
    hablante = busca(0x301A)
    # sus frases de antes del Si/No (Byron: la pregunta; Maddie: "Mark! I'm your biggest
    # fan!" y la pregunta), cada una con su 301A (quien habla y su cara)
    k_si_no = next(k for k, x in enumerate(viejo) if x.op == 0x3057)
    previas = [(viejo[k - 1].copia() if viejo[k - 1].op == 0x301A else hablante.copia(), x.copia(), x.idx)
               for k, x in enumerate(viejo[:k_si_no]) if x.op == 0x301D]
    if not previas or previas[-1][1].raw[7] != 0:
        sys.exit("La frase de antes del Si/No del guion de fichaje no es la esperada")
    unir = busca(0x2000)
    si_no, si, cierra = busca(0x3057), busca(0x4020), busca(0x301E)
    guarda = ins[k7 + 1].copia()                              # 6012 [4:condicion]
    if guarda.op != 0x6012:
        sys.exit("La funcion 7 del guion de fichaje no empieza como se esperaba")
    frase = next(x for x in ins if x.op == 0x301D and x.raw[7] == 1 and x.tipo(0) == 3).copia()
    plant = {op: next(x for x in ins if x.op == op).copia() for op in (0x6001, 0x6002, 0x6008, 0x600C)}
    asigna = next(x for x in ins if x.op == 0x7001 and [x.tipo(0), x.tipo(1)] == [6, 1]).copia()
    compara = next(x for x in ins if x.op == 0x7003 and [x.tipo(0), x.tipo(1)] == [5, 1]).copia()
    # del guion de ojeo con pachanga
    _, ojeo = N.ssd_leer(N.lz10_des(E[GUION_OJEO]))
    # 0x40A4 [unidad] = quien reta: el juego lo pone el primero del rival (de portero) y
    # llama al equipo con su mensaje 0x15B ("%s's Team" / "%s y amigos") y el apodo de esa
    # unidad (0x01FFD684). Sin el, el portero sale como "Ayuda" y el equipo "Amiguetes"
    # (probado por el usuario el 2026-11-21). Reta el portero (capitan) y, si el equipo
    # tiene que llevar el nombre de otro (Byron), lo cambia el complemento (fichajes.cfg).
    retar = con_tipo(next(x for x in ojeo if x.op == 0x40A4).copia(), 0, 1)
    retar.set(0, p["capitan"])
    vuelta = next(x for x in ojeo if x.op == 0x3001 and x.argc == 2 and x.arg(1) == 0x1013).copia()
    llama = next(x for x in ojeo if x.op == 0x3003 and x.arg(1) == GUION_TRAS_PARTIDO).copia()
    aparece = next(x for x in ojeo if x.op == 0x3004).copia()
    # efecto de entrada del encuentro normal del mapa y el 0x4046 con numero
    _, enc = N.ssd_leer(N.lz10_des(E[GUION_ENCUENTRO]))
    _, his = N.ssd_leer(N.lz10_des(E[GUION_HISTORIA]))
    i_enc = next(k for k, x in enumerate(enc) if x.op == 0x4058 and x.arg(0) == 4)
    efectos = [x.copia() for x in enc[i_enc - 10:i_enc]]      # 3013 ... 3032 (entrada del encuentro)
    if [x.op for x in efectos] != [0x3013, 0x3014, 0x3015, 0x3031, 0x303B, 0x3033, 0x3037, 0x3038, 0x3005, 0x3032]:
        sys.exit("El efecto de entrada del encuentro (guion %d) no es el esperado" % GUION_ENCUENTRO)
    ini_encuentro = enc[i_enc].copia()                        # 4058 [4]
    fin_encuentro = enc[i_enc + 4].copia()                    # 4016 [2]
    if fin_encuentro.op != 0x4016:
        sys.exit("El final del encuentro (guion %d) no es el esperado" % GUION_ENCUENTRO)
    jugar = next(x for x in his if x.op == 0x4046 and x.tipo(0) == 1).copia()
    nivel_de = compara_ref = None
    if f.get("requisito"):
        # 0x404A [unidad] (copia de un 0x404B [unidad] de la historia, mismos argumentos) y
        # 0x7003 [referencia, numero] (de 91100000: 7003 [4:..., 1:...])
        _, h90 = N.ssd_leer(N.lz10_des(E[90000000]))
        nivel_de = next(x for x in h90 if not x.etiqueta and x.op == 0x404B and x.argc == 1 and x.tipo(0) == 1).copia()
        struct.pack_into("<H", nivel_de.raw, 4, 0x404A)
        _, h91 = N.ssd_leer(N.lz10_des(E[91100000]))
        compara_ref = next(x for x in h91 if not x.etiqueta and x.op == 0x7003 and x.argc == 2
                           and [x.tipo(0), x.tipo(1)] == [4, 1]).copia()
        distinto_ref = compara_ref.copia(); struct.pack_into("<H", distinto_ref.raw, 4, 0x7004)
        menor_igual = compara_ref.copia(); struct.pack_into("<H", menor_igual.raw, 4, 0x7006)
        suma = next(x for x in h91 if not x.etiqueta and x.op == 0x700E and x.argc == 2
                    and [x.tipo(0), x.tipo(1)] == [4, 4]).copia()
        struct.pack_into("<H", suma.raw, 4, 0x7009)

    base = viejo[0].idx
    nuevas = []
    def e(x, *args):
        x = x.copia()
        for k, v in enumerate(args): x.set(k, v)
        nuevas.append(x); return base + len(nuevas) - 1
    def at(i): return nuevas[i - base]
    textos = []                                               # (clave, posicion, contenido)
    def di(nombre):
        i = e(frase); textos.append((i, 1, nombre)); return i
    def bloque_si(var, valor, nivel):
        c = e(plant[0x6008], 0); k = e(compara, var, valor); at(c).set(0, k)
        return e(plant[0x6001], nivel, 0)

    # ---------------- funcion 7: al hablar con el
    b0 = e(plant[0x6001], 0, 0)
    # requisito (Samantha: que su hija Maddie ya sea tuya). 0x404A [unidad] (ov15
    # 0x021585E0) da el nivel de tu ficha de esa unidad (0x02130B14) o 0 si no es tuya.
    # Si no se cumple: su frase y nada mas; lo de siempre va dentro del "si no", un nivel
    # de bloque mas adentro (L).
    req = f.get("requisito")
    L = 1 if req else 0
    if req:
        # las expresiones van como en los guiones del juego: primero la de arriba y detras
        # sus partes (6008, 7003 [ref, 0], 404A [unidad]); al reves el juego se quedaba parado
        c = e(plant[0x6008], 0)
        if "unidad" in req:
            k = e(compara_ref, 0, 0); at(c).set(0, k)
            r = e(nivel_de, req["unidad"]); at(k).set(0, r)
        else:
            # Hillman: al menos N de esas unidades tuyas. 7006 [suma, N - 1] (a <= b, ov15
            # 0x0215F990) con suma = 7009 (a + b, 0x0215FB10) de 7004 [404A [unidad], 0]
            # (distinto: 1 si es tuya). Todo en el orden del juego: cada expresion delante
            # de sus partes.
            k = e(menor_igual, 0, req["minimo"] - 1); at(c).set(0, k)
            us = req["unidades"]
            padre, q = k, 0
            for n, u in enumerate(us):
                if n < len(us) - 1:
                    sm = e(suma, 0, 0); at(padre).set(q, sm); padre, q = sm, 0
                t = e(distinto_ref, 0, 0); at(padre).set(q, t)
                r = e(nivel_de, u); at(t).set(0, r)
                q = 1
        oq = e(plant[0x6001], 1, 0)
        e(hablante); di("requisito"); e(cierra)
        cq = e(plant[0x6002], 1, oq); at(oq).set(1, cq)
        e(plant[0x600C], 1)
        oz = e(plant[0x6001], 1, 0)
    # por si acaso: ganada pero sin pasar por la vuelta del partido -> se une al hablarle
    o1 = bloque_si(VAR_RESULTADO, 1, 1 + L)
    e(hablante); di("victoria"); e(cierra)
    e(asigna, VAR_RESULTADO, 0)
    e(unir)
    c1 = e(plant[0x6002], 1 + L, o1); at(o1).set(1, c1)
    e(plant[0x600C], 1 + L)
    o2 = e(plant[0x6001], 1 + L, 0)
    # su frase de siempre, Si/No y, si dices que si, el reto y la pachanga
    claves_previas = {}
    for habla, frase_vieja, clave in previas:
        e(habla); claves_previas[clave] = e(frase_vieja)
    e(si_no)
    c = e(plant[0x6008], 0); k = e(si); at(c).set(0, k)
    o5 = e(plant[0x6001], 2 + L, 0)
    e(hablante); di("reto"); e(cierra)
    e(asigna, 0x10007, 1)                                     # volver a este guion tras el partido
    e(asigna, VAR_RESULTADO, 3)                               # 3 = jugando contra el
    e(retar)
    e(jugar, p["partido"])
    e(ini_encuentro)
    e(fin_encuentro)
    for x in efectos:
        i = e(x)
        for kk in range(x.argc):
            if x.tipo(kk) == 3: textos.append((i, kk + 1, (x.idx, kk + 1)))
    c5 = e(plant[0x6002], 2 + L, o5); at(o5).set(1, c5)
    e(plant[0x600C], 2 + L)
    o6 = e(plant[0x6001], 2 + L, 0); e(cierra)
    c6 = e(plant[0x6002], 2 + L, o6); at(o6).set(1, c6)
    c2 = e(plant[0x6002], 1 + L, o2); at(o2).set(1, c2)
    if req:
        cz = e(plant[0x6002], 1, oz); at(oz).set(1, cz)
    fin = e(plant[0x6002], 0, b0); at(b0).set(1, fin)

    # ---------------- funcion 8: vuelta del partido (0x1013), solo si era el suyo
    e(vuelta, 8, 0x1013)
    g = e(guarda, 0); k = e(compara, VAR_RESULTADO, 3); at(g).set(0, k)
    b1 = e(plant[0x6001], 0, 0)
    o7 = bloque_si(0x10024, 1, 1)                             # ganada
    e(llama); e(aparece)
    e(hablante); di("victoria"); e(cierra)
    e(asigna, VAR_RESULTADO, 0)
    e(unir)
    c7 = e(plant[0x6002], 1, o7); at(o7).set(1, c7)
    e(plant[0x600C], 1)
    o8 = e(plant[0x6001], 1, 0)                               # perdida
    e(llama); e(aparece)
    e(hablante); di("derrota"); e(cierra)
    e(asigna, VAR_RESULTADO, 0)
    c8 = e(plant[0x6002], 1, o8); at(o8).set(1, c8)
    e(asigna, 0x10007, 0)
    e(asigna, 0x10024, 0)
    fin1 = e(plant[0x6002], 0, b1); at(b1).set(1, fin1)

    for k, x in enumerate(nuevas): x.idx = base + k
    return ins[:kb] + nuevas, claves_previas, textos, {x.idx for x in viejo}


def numerar_textos(ins, ents):
    """Ordena las entradas de texto por (instruccion, argumento), como en los guiones del
    juego (el juego no encontraba los textos anadidos al final), y pone a cada argumento
    de texto su numero de entrada. Devuelve las entradas ordenadas."""
    ents = sorted(ents, key=lambda e: (e[0], e[1]))
    pos = {(e[0], e[1]): k for k, e in enumerate(ents)}
    if len(pos) != len(ents):
        sys.exit("Hay dos textos para el mismo argumento")
    # cada entrada tiene que caer en un argumento de texto: el juego la pone ahi sin mirar
    por_idx = {x.idx: x for x in ins if not x.etiqueta}
    for i, p_ in pos:
        x = por_idx.get(i)
        if x is None or p_ > x.argc or x.tipo(p_ - 1) != 3:
            sys.exit(f"El texto de la instruccion {i} (argumento {p_}) no cae en un argumento de texto")
    for x in ins:
        for k in range(x.argc):
            if x.tipo(k) == 3:
                if (x.idx, k + 1) not in pos:
                    sys.exit(f"Falta el texto del argumento {k + 1} de la instruccion {x.idx}")
                x.set(k, pos[(x.idx, k + 1)])
    return ents


def textos_encuentro(T_lang):
    """Textos (no traducibles: nombres de efectos) del encuentro normal, por (indice, posicion)."""
    return {(ent[0], ent[1]): ent[2] for ent in N.evet_leer(N.lz10_des(T_lang[GUION_ENCUENTRO]))}


# Mensaje 0x15B del juego en cada idioma (el que pone el juego al equipo de quien reta;
# sacados del arm9 de cada version)
NOMBRE_EQUIPO = {"en": "%s's Team", "es": "%s y amigos", "fr": "%s & co.", "de": "%s & Co.",
                 "it": "%s & co."}


def nombre_equipo(lang, unitbase, unidad, plantillas=None):
    """'<apodo> y amigos' (32 bytes) con el apodo de la unidad en unitbase.dat de ese idioma
    (registros de 96 bytes, apodo en +32, unidad en +0x44)."""
    for k in range(len(unitbase) // 96):
        r = unitbase[k * 96:(k + 1) * 96]
        if struct.unpack_from("<H", r, 0x42)[0] == unidad:
            apodo = r[32:64].split(b"\0")[0]
            break
    else:
        sys.exit(f"[{lang}] la unidad {unidad:#x} no esta en unitbase.dat")
    pl = plantillas or NOMBRE_EQUIPO
    a, b = pl.get(lang, pl["en"]).split("%s")
    nombre = a.encode("latin-1") + apodo + b.encode("latin-1")
    if len(nombre) > 31:
        sys.exit(f"[{lang}] nombre de equipo demasiado largo: {nombre!r}")
    return nombre.ljust(32, b"\0")


def guion_partido(base_ssd, f, ropa):
    """Copia del guion de la pachanga normal: Byron habla antes de empezar, con la ropa
    de su equipo (team +38 de Zeus) en vez de la del club de tenis (0x16D)."""
    cab, ins = N.ssd_leer(base_ssd)
    # ropa de cada equipo (team +38): 4 seguidas (Raimon 1, Royal 5... Zeus 0x25); la
    # siguiente a la base es la de portero
    x = next(x for x in ins if x.op == 0x7001 and x.arg(0) == 0x20008 and x.tipo(1) == 1)
    x.set(1, ropa + (1 if f.get("portero") else 0))
    # quien habla antes del partido: 7001 [0x20007, <rival 1>] -> la unidad de Byron
    x = next(x for x in ins if x.op == 0x7001 and x.arg(0) == 0x20007 and x.tipo(1) == 4)
    con_tipo(x, 1, 1); x.set(1, f["unidad"])
    return cab, ins


def ojeo_retirar_al_aceptar(datos, capitulo):
    """Gerentes 006. El slot04 está en Aceptar/Salir, dentro del menú nativo.
    Al regresar de la ventana, comprobar la selección antes de restaurar la
    escena. 106 es el resultado que el guion de Celia convierte en estado 3.
    Mantener los índices originales porque los textos también los usan.
    """
    cab, ins = N.ssd_leer(N.lz10_des(datos))
    _, actores = N.ssd_leer(N.lz10_des(capitulo))
    # Gestoras de la caseta: identidad de jugadora, NPC, memoria local y
    # posición original. Esta última distingue la caseta de otras escenas.
    gerentes = [(0x9A9, 13, 0x20008, 16179), (0x9AB, 15, 0x20009, 4301)]
    for _, _, local, _ in gerentes:
        if any(x.arg(k) == local for x in ins for k in range(x.argc)):
            raise ValueError("Variable local ocupada en el guion de Celia")
    anclas = []
    for i, x in enumerate(ins):
        if x.op != 0x7003 or x.args() != [0x20006, 106]:
            continue
        if ins[i + 2].op != 0x7001 or ins[i + 2].args() != [0x10015, 3]:
            raise ValueError("Resultado de ojeo 106 sin transición al estado encontrado")
        ventana = max(j for j in range(i) if ins[j].op in (0x2004, 0x2005))
        bloque = next(y for y in reversed(ins[:ventana]) if y.op == 0x6001
                      and y.arg(1) > ins[ventana].idx)
        anclas.append((ventana, bloque.arg(0) + 1))
    if len(set(j for j, _ in anclas)) != 5 or len(anclas) != 5:
        raise ValueError("Estructura inesperada del guion de ojeo de Celia")
    sig = max(x.idx for x in ins) + 1
    def copiar(op, tipos, args):
        plantilla_op = 0x700E if op == 0x700F else op
        x = next(y for y in ins + actores if y.op == plantilla_op and
                 [y.tipo(k) for k in range(y.argc)] == tipos).copia()
        struct.pack_into("<H", x.raw, 4, op)
        for k, v in enumerate(args):
            x.set(k, v)
        return x
    for j, nivel in reversed(anclas):
        for unidad, npc, _, _ in gerentes:
            quitar = copiar(0x3059, [1, 1], [npc, 0])
            grupo = [
                copiar(0x6008, [4], [sig + 1]),
                copiar(0x700F, [4, 4], [sig + 2, sig + 3]),
                copiar(0x7003, [5, 1], [0x20006, 106]),
                copiar(0x7003, [5, 1], [0x10011, unidad]),
                copiar(0x6001, [1, 1], [nivel, sig + 6]),
                quitar.copia(),
                copiar(0x6002, [1, 1], [nivel, sig + 4]),
            ]
            for k, x in enumerate(grupo):
                x.idx = sig + k
            sig += len(grupo)
            ins[j + 1:j + 1] = grupo
    def numerar(grupo):
        nonlocal sig
        for x in grupo:
            x.idx = sig
            sig += 1
        return grupo

    # El campo +0x10015 vale 3 o 4 mientras Nelly está localizada o en búsqueda.
    for fn in (12, 13, 14, 15):
        ini = next(i for i, x in enumerate(ins) if x.op == 0x3001 and x.args() == [fn, 0x1023])
        abrir = next(i for i in range(ini + 1, len(ins)) if ins[i].op == 0x6001 and ins[i].arg(0) == 0)
        cerrar = next(i for i in range(abrir + 1, len(ins)) if ins[i].idx == ins[abrir].arg(1))
        if ins[cerrar].op != 0x6002 or ins[cerrar].args() != [0, ins[abrir].idx]:
            raise ValueError("Cierre desconocido en el diálogo de Celia")
        al_abrir, al_cerrar = [], []
        for unidad, npc, local, x_caseta in gerentes:
            origen = next(i for i, x in enumerate(actores[:-2])
                          if x.op == 0x3058 and x.args() == [npc, 0]
                          and actores[i + 1].op == 0x305A
                          and actores[i + 1].args() == [npc, 0, x_caseta, 819, 0xFFFFFD48]
                          and actores[i + 2].op == 0x305C and actores[i + 2].args() == [npc, 0, 90 * 4096])
            # Al entrar: recordar si Nelly era el objetivo activo.
            guardar = numerar([
                copiar(0x7001, [6, 4], [local, sig + 1]),
                copiar(0x700F, [4, 4], [sig + 2, sig + 3]),
                copiar(0x7003, [5, 1], [0x10011, unidad]),
                copiar(0x7006, [1, 5], [3, 0x10015]),
            ])
            # Al terminar: si dejó de ser el objetivo, reponer el NPC tal como
            # lo crea el capítulo, con el mismo índice, posición y orientación.
            restaurar = numerar([
                copiar(0x6008, [4], [sig + 1]),
                copiar(0x700F, [4, 4], [sig + 2, sig + 3]),
                copiar(0x7003, [5, 1], [local, 1]),
                copiar(0x700E, [4, 4], [sig + 4, sig + 5]),
                copiar(0x7004, [5, 1], [0x10011, unidad]),
                copiar(0x7006, [5, 1], [0x10015, 2]),
                copiar(0x6001, [1, 1], [1, sig + 10]),
                *(x.copia() for x in actores[origen:origen + 3]),
                copiar(0x6002, [1, 1], [1, sig + 6]),
            ])
            al_cerrar.extend(restaurar)
            al_abrir.extend(guardar)
        ins[cerrar:cerrar] = al_cerrar
        ins[abrir + 1:abrir + 1] = al_abrir
    return N.lz10_com(N.ssd_escribir(cab, ins, struct.unpack_from("<I", cab, 20)[0],
                                     struct.unpack_from("<H", cab, 14)[0]))


def salida_periodista(datos, original, textos_originales):
    """Reproducir la despedida nativa dentro de las ramas de aceptación.
    Conservar también las claves antiguas de EVET: Ojeo instantáneo conserva
    sus índices incluso para instrucciones que convierte en relleno.
    """
    cab, ins = N.ssd_leer(N.lz10_des(datos))
    _, nativo = N.ssd_leer(N.lz10_des(original))
    donor = [x for x in nativo if 516 <= x.idx <= 523]
    if len(donor) != 8 or sum(x.op == 0x301D for x in donor) != 1:
        raise ValueError("Despedida original de Celia (516–523) desconocida")
    # La rutina normal también puede poner a cero el objetivo del encargo.
    # Aquí el objetivo ya está aceptado; solo trasplantar la escena.
    escena = [x for x in donor if x.op != 0x7001]
    if len(escena) < 4:
        raise ValueError("Faltan los movimientos originales de Celia")
    def copia(op, args):
        # 6008 admite tanto variable (5) como referencia a expresión (4).
        # Solo la referencia evalúa la comparación con la identidad de Celia.
        tipos = {0x6008: [4], 0x7003: [5, 1], 0x6001: [1, 1], 0x6002: [1, 1]}[op]
        x = N.plantilla(ins, op, tipos).copia()
        for k, v in enumerate(args):
            x.set(k, v)
        return x

    bancos = {l: N.evet_leer(N.lz10_des(t)) for l, t in textos_originales.items()}
    indices = {l: {(i, pos): b for i, pos, b in ents} for l, ents in bancos.items()}
    sig = max(x.idx for x in ins) + 1
    anclas = [j for j, x in enumerate(ins) if x.op == 0x7001 and x.args() == [0x10015, 3]
              and j >= 2 and ins[j-2].op == 0x7003 and ins[j-2].args() == [0x20006, 106]]
    if len(anclas) != 5:
        raise ValueError("No se reconocen las cinco confirmaciones de fichaje")
    for j in reversed(anclas):
        nivel = ins[j-1].arg(0) + 1
        sec = [x.copia() for x in escena]
        remap = {x.idx: sig + 3 + k for k, x in enumerate(sec)}
        for x in sec:
            for k in range(x.argc):
                if N.es_referencia(x, k):
                    x.set(k, remap[x.arg(k)])
                if x.tipo(k) == 3:
                    idx = remap[x.idx]
                    for lang, ents in bancos.items():
                        entrada = (N.entrada_texto(idx, DESPEDIDA_CELIA[lang]) if x.op == 0x301D else
                                   [idx, k + 1, indices[lang][x.idx, k + 1]])
                        x.set(k, len(ents))
                        ents.append(entrada)
        if not any(x.op == 0x3059 and x.args() == [14, 0] for x in sec):
            rem = next(x for x in ins if x.op == 0x3059 and x.args() == [13, 0]).copia()
            rem.set(0, 14)
            sec.append(rem)
        fin = sig + 3 + len(sec)
        grupo = [copia(0x6008, [sig + 1]), copia(0x7003, [0x10011, 0x9AA]),
                 copia(0x6001, [nivel, fin]), *sec, copia(0x6002, [nivel, sig + 2])]
        for x in grupo:
            x.idx = sig
            sig += 1
        ins[j+1:j+1] = grupo

    # El cargador asocia cada texto a una instrucción. Las cinco despedidas
    # se insertaron en mitad de rutinas ya existentes. Normalizar la numeración
    # al orden físico, tanto en el SSD como en los bancos por idioma.
    nuevos = {x.idx: i for i, x in enumerate(ins, 1)}
    por_id = {x.idx: x for x in ins}
    for lang, entradas in bancos.items():
        validas = []
        for i, pos, contenido in entradas:
            x = por_id.get(i)                 # L25c: instruccion que el guion rehecho ya no tiene
            if x is None:
                continue
            if 1 <= pos <= x.argc and x.tipo(pos - 1) == 3:
                validas.append([nuevos[i], pos, contenido])
        bancos[lang] = validas
    for x in ins:
        x.idx = nuevos[x.idx]
        for k in range(x.argc):
            if N.es_referencia(x, k):
                x.set(k, nuevos[x.arg(k)])
    for lang, entradas in bancos.items():
        bancos[lang] = numerar_textos(ins, entradas)

    evet = {l: N.evet_escribir(e) for l, e in bancos.items()}
    tamanio = max(len(t) - 4 for t in evet.values())
    cantidad = len(next(iter(bancos.values())))
    return (N.lz10_com(N.ssd_escribir(cab, ins, tamanio, cantidad)),
            {l: N.lz10_com(t) for l, t in evet.items()})


def club_aurelia(tabla, busqueda, fila, lang):
    # El campo Club del ojeo usa usearch +0x2E y registros de 32 bytes.
    # Mantener los atributos del club original y asignar una etiqueta propia.
    nombres = {"en": "Raimon Junior High", "es": "Instituto Raimon",
               "fr": "Collège Raimon", "de": "Raimon Jr. High", "it": "Raimon Junior High"}
    usados = set(busqueda[46::REG])
    nuevo = next((i for i in range(19, min(30, len(tabla) // 32)) if i not in usados), None)
    if nuevo is None or len(tabla) % 32:
        raise ValueError(f"[{lang}] clubinfo.dat: falta una entrada libre para Aurelia")
    original = busqueda[fila + 46]
    datos = bytearray(tabla)
    entrada = bytearray(tabla[32*original:32*(original+1)])
    if len(entrada) != 32:
        raise ValueError(f"[{lang}] índice de club inválido: {original}")
    etiqueta = N.a_juego(nombres[lang])
    if lang == "es":
        # El ojeo español separa el club en el byte 8 (overlay 19).
        # Reservar la primera línea para que el nombre completo quede en la segunda.
        etiqueta = etiqueta + b"    "      # el ojeo parte el club en len-4: 4 espacios al final y sale en una linea (como equipo_layton.arreglar_clubes)
    if lang == "fr":
        etiqueta = etiqueta + b"    "
    entrada[:31] = etiqueta.ljust(31, bytes(1))
    datos[32*nuevo:32*(nuevo+1)] = entrada
    busqueda[fila + 46] = nuevo
    return bytes(datos)


def filtrar_apariciones_aurelia(ssd):
    """Aplicar el filtro en el guion que realmente crea a la alumna en mr01i02."""
    cab, ins = N.ssd_leer(ssd)
    npc = [0x62B, 0]
    inicios = [i for i, x in enumerate(ins) if x.op == 0x3058 and x.args() == npc]
    if len(inicios) != 4:
        raise ValueError("80000090: no se reconocen las cuatro apariciones de Aurelia")
    sig = max(x.idx for x in ins) + 1
    for i in reversed(inicios):
        fin = i + 1
        while fin < len(ins) and ins[fin].op in (0x305A, 0x305C, 0x307A) and ins[fin].args()[:2] == npc:
            fin += 1
        bloque = ins[i:fin]
        if [x.op for x in bloque] not in ([0x3058, 0x305A, 0x305C], [0x3058, 0x305A, 0x305C, 0x307A]):
            raise ValueError("80000090: secuencia de colocación de Aurelia desconocida")
        exterior = next(x for x in reversed(ins[:i]) if x.op == 0x6001 and x.arg(1) >= bloque[-1].idx)
        nivel = exterior.arg(0) + 1
        antes = []
        for op, tipos, args in [
            (0x6008, [4], [sig + 1]),
            (0x700E, [4, 4], [sig + 2, sig + 3]),
            (0x7004, [5, 1], [0x10011, 0x9A5]),
            (0x7006, [5, 1], [0x10015, 2]),
            (0x6001, [1, 1], [nivel, sig + 5]),
            (0x6002, [1, 1], [nivel, sig + 4]),
        ]:
            x = N.plantilla(ins, op, tipos).copia()
            x.idx = sig + len(antes)
            for k, valor in enumerate(args):
                x.set(k, valor)
            antes.append(x)
        ins[i:fin] = antes[:-1] + bloque + antes[-1:]
        sig += len(antes)
    return N.ssd_escribir(cab, ins, struct.unpack_from("<I", cab, 20)[0],
                          struct.unpack_from("<H", cab, 14)[0])


def ocultar_npc(ssd, unidad, plantilla_ropa=None, ropa=0, npc=None, cond=None):
    """El NPC normal del jugador (los guiones de cada capitulo 9101xxxx-9111xxxx lo crean
    con 0x3058/0x305A/0x305C [unidad] en una funcion del evento 0x1017, con la condicion
    6012 [mapa (7011), progreso (7006)]) no sale mientras su fichaje este pendiente: al
    elegirlo con Nelly el juego pone 0x10016 = unidad y 0x1001B = 3 (1 al unirse). A la
    condicion se le anade (0x10016 != unidad) OR (0x1001B != 3): 7004 = distinto, 700E = o
    (ov15 0x0215F890 y 0x0215FDE4). Las instrucciones nuevas van detras de la condicion con
    numeros nuevos (el juego busca las referencias por numero, ov15 0x02149784), asi que no
    cambia ningun numero ni ningun texto. Devuelve el guion nuevo o None si no lo tiene.
    npc: unidad del NPC si no es la del fichaje (Nelly jugadora 0x9A9, su NPC 0x0D).
    cond: las dos partes del O como [(op, variable, valor), ...] (por defecto las de Nelly:
    0x10016 != unidad, 0x1001B != 3; las de Celia: 0x10011 != unidad, 0x10015 <= 2)."""
    npc = unidad if npc is None else npc
    cond = cond or [(0x7004, 0x10016, unidad), (0x7004, 0x1001B, 3)]
    cab, ins = N.ssd_leer(ssd)
    k = next((k for k, x in enumerate(ins) if not x.etiqueta and x.op == 0x3058 and x.argc >= 2
              and x.tipo(0) == 1 and x.arg(0) == npc), None)
    if k is None: return None
    f = max(j for j in range(k) if not ins[j].etiqueta and ins[j].op == 0x3001)
    por_idx = {x.idx: j for j, x in enumerate(ins)}
    plant_c = N.plantilla(ins, 0x7003, [5, 1])
    plant_o = N.plantilla(ins, 0x700E, [4, 4])
    sig = max(x.idx for x in ins) + 1
    def distinto(op, var, valor):
        nonlocal sig
        x = plant_c.copia(); struct.pack_into("<H", x.raw, 4, op)
        x.set(0, var); x.set(1, valor); x.idx = sig; sig += 1
        return x
    a, b = distinto(*cond[0]), distinto(*cond[1])
    o = plant_o.copia(); o.set(0, a.idx); o.set(1, b.idx); o.idx = sig; sig += 1
    # orden de los guiones del juego: cada expresion delante de sus partes (700E, 7004, 7004).
    # Con las partes delante (como en la primera version) el juego se quedaba parado en la
    # funcion y la pantalla en negro (estado del usuario en la calle de bares, 2026-11-22)
    nuevas = [o, a, b]
    # Caso 1 (guiones de capitulo, 9101xxxx): la funcion empieza con 6012 [condiciones] -> se
    # le anade una mas. Caso 2 (guiones de mapa, 80000430 con Samantha): el NPC esta dentro de
    # un bloque 6008 [condicion] / 6001 -> la condicion pasa a ser 700F (Y) [la de antes, o].
    j6 = max(j for j in range(f, k) if not ins[j].etiqueta and ins[j].op == 0x6001)
    j8 = j6 - 1
    while j8 > f and not ins[j8].etiqueta and 0x7000 <= ins[j8].op <= 0x7FFF: j8 -= 1
    g = ins[f + 1]
    if not ins[j8].etiqueta and ins[j8].op == 0x6008 and j8 > f + 1:
        y = N.plantilla(ins, 0x700F, [4, 4]).copia()
        y.set(0, ins[j8].arg(0)); y.set(1, o.idx); y.idx = sig; sig += 1
        ins[j8].set(0, y.idx)
        ins[j6:j6] = nuevas                                    # 700E y sus partes, delante del bloque
        ins[j8 + 1:j8 + 1] = [y]                               # el 700F nuevo, justo detras del 6008
    elif not g.etiqueta and g.op == 0x6012 and all(g.tipo(q) == 4 for q in range(g.argc)):
        refs = [g.arg(q) for q in range(g.argc)]
        if not any(not ins[por_idx[r]].etiqueta and ins[por_idx[r]].op == 0x7011 for r in refs):
            sys.exit("La condicion del NPC no mira el mapa (7011)")
        plant_g = next((x for x in ins if not x.etiqueta and x.op == 0x6012 and x.argc == len(refs) + 1
                        and all(x.tipo(q) == 4 for q in range(x.argc))), None)
        if plant_g is None:
            # Celia ya tiene cinco condiciones. Combinar la última con el
            # filtro de ojeo para respetar la aridad original del 6012.
            i = por_idx[refs[-1]]
            y = N.plantilla(ins, 0x700F, [4, 4]).copia()
            y.idx = sig; y.set(0, refs[-1]); y.set(1, o.idx)
            g.set(g.argc - 1, y.idx)
            ins[j6:j6] = nuevas
            ins[i:i] = [y]
        else:
            g2 = plant_g.copia(); g2.idx = g.idx
            for q, r in enumerate(refs + [o.idx]): g2.set(q, r)
            ins[f + 1] = g2
            fin = max(por_idx[r] for r in refs)                    # detras de la ultima parte
            ins[fin + 1:fin + 1] = nuevas
    else:
        sys.exit("No reconozco la condicion que crea el NPC")
    # su ropa de siempre puesta en el NPC: el complemento cambia la de su ficha (la que se
    # usa sin tercer argumento) cuando ya es tuyo, para que te siga con el uniforme de Raimon
    k = next(j for j, x in enumerate(ins) if not x.etiqueta and x.op == 0x3058 and x.tipo(0) == 1 and x.arg(0) == npc)
    if plantilla_ropa is not None and ropa and ins[k].argc == 2:
        y = plantilla_ropa.copia(); y.idx = ins[k].idx
        y.set(0, npc); y.set(1, ins[k].arg(1)); y.set(2, ropa)
        ins[k] = y
    return N.ssd_escribir(cab, ins, struct.unpack_from("<I", cab, 0x14)[0], struct.unpack_from("<H", cab, 0x0E)[0])


def caras_ropa(E, MCH, rom, npc_guiones, guardar, otras=(), plantilla_ropa=None, lista=None):
    """Personajes cuya ropa de siempre (unitbase +0x50) cambia el mod: los fichajes y las
    chicas del uniforme gris. Donde los guiones los usan sin decir la ropa, se les pone la de
    la ROM: caras de los dialogos (0x301A) y, en los del mapa, al crearlos (0x3058 [unidad, n]).
    Asi sus NPC y sus escenas siguen como siempre."""
    unidades = {f["unidad"] for f in (FICHAJES if lista is None else lista)} | set(otras)
    ub = N.archivo_rom(rom, "/data_iz/logic/en/unitbase.dat")
    ropa_rom = {}
    for k in range(len(ub) // 96):
        u = struct.unpack_from("<H", ub, k * 96 + 0x42)[0]
        if u in unidades and u not in ropa_rom:
            ropa_rom[u] = struct.unpack_from("<H", ub, k * 96 + 0x50)[0]
    th = N.archivo_rom(rom, "/data_iz/logic/en/team.pkh"); tb = N.archivo_rom(rom, "/data_iz/logic/en/team.pkb")
    ids = [struct.unpack_from("<I", th, 0x30 + 4 * k)[0] for k in range(struct.unpack_from("<H", th, 0x16)[0])]
    gm = N.archivo_rom(rom, "/data_iz/logic/en/games.dat")
    equipo_de_mch = {}
    for k in range(len(gm) // 48):
        eq, mch = struct.unpack_from("<H", gm, k * 48)[0], struct.unpack_from("<I", gm, k * 48 + 20)[0]
        if mch and eq in ids: equipo_de_mch.setdefault(mch, eq)
    def ropa_equipo(eq, u):
        r = tb[ids.index(eq) * TEAM_REG:(ids.index(eq) + 1) * TEAM_REG]
        base = struct.unpack_from("<H", r, 38)[0]
        for h in range(32):
            uu, pos = struct.unpack_from("<HB", r, 64 + 8 * h)
            if uu == u: return base + (1 if pos == 1 else 0)
        return None
    # ejemplo de 0x301A con ropa (5 argumentos de numero): el del portero del 94001400
    _, m14 = N.ssd_leer(N.lz10_des(MCH[94001400]))
    plant_g = next(x for x in m14 if not x.etiqueta and x.op == 0x301A and x.argc == 5
                   and all(x.tipo(q) == 1 for q in range(5)))
    def cambiar(ssd, ropa_de, crear=False):
        cab, ins = N.ssd_leer(ssd)
        plant = next((x for x in ins if not x.etiqueta and x.op == 0x301A and x.argc == 5
                      and all(x.tipo(q) == 1 for q in range(5))), plant_g)
        n = 0
        for k, x in enumerate(ins):
            if (x.etiqueta or x.op != 0x301A or x.argc != 4 or x.tipo(1) != 1 or x.arg(1) not in unidades
                    or any(x.tipo(q) != 1 for q in range(4))):
                continue
            ropa = ropa_de(x.arg(1))
            if not ropa: continue
            y = plant.copia(); y.idx = x.idx
            for q in range(4): y.set(q, x.arg(q))
            y.set(4, ropa); ins[k] = y; n += 1
        if crear and plantilla_ropa is not None:
            for k, x in enumerate(ins):
                if (x.etiqueta or x.op != 0x3058 or x.argc != 2 or x.tipo(0) != 1 or x.tipo(1) != 1
                        or x.arg(0) not in unidades):
                    continue
                ropa = ropa_rom.get(x.arg(0))
                if not ropa: continue
                y = plantilla_ropa.copia(); y.idx = x.idx
                y.set(0, x.arg(0)); y.set(1, x.arg(1)); y.set(2, ropa); ins[k] = y; n += 1
        if not n: return None, 0
        return N.ssd_escribir(cab, ins, struct.unpack_from("<I", cab, 0x14)[0], struct.unpack_from("<H", cab, 0x0E)[0]), n
    for gid in sorted(E):
        if 10010000 <= gid < 10020000 or gid in GUIONES_REUSADOS: continue
        ssd = npc_guiones.get(gid)
        if ssd is None:
            try: ssd = N.lz10_des(E[gid])
            except Exception: continue
        if ssd[:4] != b"SSD\0": continue
        nuevo, n = cambiar(ssd, lambda u: ropa_rom.get(u), crear=True)
        if nuevo:
            npc_guiones[gid] = nuevo
            guardar(f"pk/eve/{gid}.lz", N.lz10_com(nuevo))
            print(f"  caras con su ropa en el guion {gid} ({n})")
    for gid in sorted(MCH):
        if 94200000 <= gid < 94300000: continue                # los de las pachangas del mod
        try: ssd = N.lz10_des(MCH[gid])
        except Exception: continue
        if ssd[:4] != b"SSD\0": continue
        eq = equipo_de_mch.get(gid)
        nuevo, n = cambiar(ssd, lambda u: (ropa_equipo(eq, u) if eq is not None else None) or ropa_rom.get(u))
        if nuevo:
            guardar(f"pk/mch/{gid}.lz", N.lz10_com(nuevo))
            print(f"  caras con la ropa del equipo en el partido {gid} ({n})")


def a_indice_1(ins, unidad):
    """El jugador como NPC (y en las escenas de la historia, donde nunca es tuyo) pasa a ser
    el personaje [unidad, 1] en vez del [unidad, 0]. El personaje del mapa se busca por
    unidad << 8 | numero (0x02085DEC) y el que te sigue cuando ya es tuyo es [unidad, 0]: con
    el 0 de siempre el NPC y el que te sigue eran el mismo y, al entrar en el mapa del NPC,
    desaparecia de tu lado y salia el del NPC (probado por el usuario con Edmonds,
    2026-11-22). El juego ya usa el numero 1 con NPC repetidos (0x669 en 80000350) y 0x4015
    (con quien hablas) da solo la unidad (el numero va aparte), asi que se le sigue hablando.
    Se cambian todas las instrucciones de personaje del guion con [unidad, 0] (en la primera
    pareja de argumentos o en la segunda: 0x306F [quien, n, a quien mira, n], 0x3065);
    0x301A (cuadro de texto: el tercer argumento es la cara) no lleva numero."""
    n = 0
    for x in ins:
        if x.etiqueta or x.op not in OPS_PERSONAJE: continue
        for q in (0, 2):
            if (q + 1 < x.argc and x.tipo(q) == 1 and x.arg(q) == unidad
                    and x.tipo(q + 1) == 1 and x.arg(q + 1) == 0):
                x.set(q + 1, 1); n += 1
    return n


OPS_PERSONAJE = {0x3058, 0x3059, 0x305A, 0x305C, 0x3065, 0x3066, 0x3068, 0x306F, 0x307A}


def main(argv=None, rom_bytes=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", default=f"{IE1}/games/ie1_eur.nds")
    ap.add_argument("--idiomas", default=f"{IE1}/idiomas")
    ap.add_argument("--mods", default=f"{IE1}/mods")
    # para buscar fallos: deja fuera fichajes (por nombre, p. ej. --sin Island Sweet) o
    # alguno de los cambios generales (--sin-indice: NPC con el numero 0 de siempre;
    # --sin-caras: caras de los dialogos sin ropa puesta; --sin-ropa: unitbase sin el
    # uniforme de Raimon)
    ap.add_argument("--sin", nargs="*", default=[])
    ap.add_argument("--sin-indice", action="store_true")
    ap.add_argument("--sin-caras", action="store_true")
    ap.add_argument("--sin-ropa", action="store_true")
    ap.add_argument("--guion-original", action="store_true")   # prueba: guiones nuevos = copia del de siempre
    # uniforme gris de las chicas de cuerpo grande: el mapa y el retrato los hace el script.
    # --retrato-grande dibujo.png (64x64) pone un retrato tuyo en vez del suyo.
    # --plantillas CARPETA guarda los retratos gris normal, azul grande y gris grande en PNG.
    ap.add_argument("--retrato-grande")
    ap.add_argument("--plantillas")
    ap.add_argument("--sin-grande", action="store_true")       # sin el cuerpo grande gris
    ap.add_argument("--sin-gerentes", action="store_true")     # no crear el mod de las gerentes
    # Equipo Layton (necesita la ROM japonesa: sus retratos solo estan en ella). --rom-jp
    # ROM.nds o --layton CARPETA (la que deja el lanzador al importar la japonesa).
    ap.add_argument("--rom-jp")
    ap.add_argument("--layton")
    ap.add_argument("--extension", action="store_true")   # ext_tablas_jugadores activo: se pueden anadir personajes nuevos (filas 2064+)
    a = ap.parse_args(argv)
    if a.sin:
        FICHAJES[:] = [f for f in FICHAJES if not any(x.lower() in f["nombre"].lower() for x in a.sin)]
        print("Fichajes:", ", ".join(f["nombre"] for f in FICHAJES))
    rom = rom_bytes if rom_bytes is not None else open(a.rom, "rb").read()
    jp_layton = None
    if a.rom_jp or a.layton:
        import equipo_layton
        jp_layton = (equipo_layton.datos_jp_de_rom(N, open(a.rom_jp, "rb").read()) if a.rom_jp
                     else equipo_layton.datos_jp_de_carpeta(a.layton))
    else:
        print("Sin la ROM japonesa: el Equipo Layton no se anade.")
    def con_layton(salida):
        if jp_layton is not None:
            import equipo_layton
            guardado = list(N.OTROS_GUIONES)
            try: equipo_layton.aplicar(N, sys.modules[__name__], rom, de_idioma, idiomas, salida, jp_layton)
            finally: N.OTROS_GUIONES[:] = guardado
        return salida
    def con_extension(salida):
        if a.extension:
            import extension_jugadores
            extension_jugadores.aplicar(N, sys.modules[__name__], rom, de_idioma, idiomas, salida)
            # marca para el C++ (paginas del album, parte de la Extension): sin ella no se instala nada
            salida["album.cfg"] = b"# paginas del album (Extension de tablas de jugadores)\n"
        else:
            print("Sin ext_tablas_jugadores activo: no se anaden personajes nuevos (Gerentes sigue igual).")
        return salida
    E = dict(N.pk_leer(N.archivo_rom(rom, "/data_iz/script/eve.pkh"), N.archivo_rom(rom, "/data_iz/script/eve.pkb")))
    MCH = dict(N.pk_leer(N.archivo_rom(rom, "/data_iz/script/mch.pkh"), N.archivo_rom(rom, "/data_iz/script/mch.pkb")))

    if a.extension and not a.sin_gerentes:
        import extension_jugadores
        extension_jugadores.registrar(N, sys.modules[__name__], rom)
    if not a.sin_gerentes:
        celia = next(f for f in GERENTES if f["unidad"] == 0x9AA)
        celia["ropa_mapa"], uniforme_celia = crear_uniforme_celia(rom)
        # 10070031 es un evento de ojeo existente sin jugador asignado.
        tabla = N.archivo_rom(rom, "/data_iz/logic/en/usearch.dat")
        if any(struct.unpack_from("<I", tabla, o + 52)[0] in (10070031, 10050010, 10050009)
               for o in range(0, len(tabla), REG)):
            sys.exit("Un evento reservado para las gerentes pertenece a otra ficha en esta ROM")
    # archivos de cada idioma: ingles de la ROM, el resto de los paquetes de idioma (si el
    # paquete no lo trae, el del ingles)
    def de_idioma(lang, ruta):
        if lang != "en":
            p = os.path.join(a.idiomas, lang, ruta.lstrip("/"))
            if os.path.exists(p):
                return open(p, "rb").read()
        return N.archivo_rom(rom, ruta)
    idiomas = ["en"] + [l for l in ("es", "fr", "de", "it")
                        if os.path.exists(os.path.join(a.idiomas, l, "data_iz", "script", "en", "evet.pkb"))]
    print("Idiomas:", ", ".join(idiomas))

    def construir(LISTA, globales):
        """Todo el mod para esa lista de fichajes; devuelve {ruta del mod: datos}. globales =
        lo que no es de un fichaje concreto (uniforme gris, caras de los dialogos)."""
        salida = {}
        def guardar(rel, datos):
            salida[rel] = datos

        # Archivos que tocan todos los fichajes: se leen una vez, se cambian por fichaje y se
        # escriben al final (si no, el segundo fichaje borraria lo del primero)
        hh = bytearray(N.archivo_rom(rom, "/data_iz/logic/HeadhuntData.dat"))   # no depende del idioma
        n_hh = struct.unpack_from("<H", hh, 0)[0]
        if len(hh) != 2 + 4 * n_hh:
            sys.exit(f"HeadhuntData.dat: tamano inesperado ({len(hh)} bytes para {n_hh} entradas)")
        usearch = {l: bytearray(de_idioma(l, "/data_iz/logic/en/usearch.dat")) for l in idiomas}
        equipos = {}
        for l in idiomas:
            th = bytes(de_idioma(l, "/data_iz/logic/en/team.pkh"))
            tb = bytearray(de_idioma(l, "/data_iz/logic/en/team.pkb"))
            if th[:7] != b"PackNum" or struct.unpack_from("<H", th, 0x1C)[0] != TEAM_REG:
                sys.exit(f"[{l}] team.pkh con un formato inesperado")
            n = struct.unpack_from("<H", th, 0x16)[0]
            equipos[l] = (th[:0x30], [struct.unpack_from("<I", th, 0x30 + 4 * k)[0] for k in range(n)], tb)
        games = {l: bytearray(de_idioma(l, "/data_iz/logic/en/games.dat")) for l in idiomas}
        unitbase = {l: bytearray(de_idioma(l, "/data_iz/logic/en/unitbase.dat")) for l in idiomas}
        sd = bytearray(N.archivo_rom(rom, "/data_iz/logic/ScoutData.dat"))     # niveles del ojeo de Celia
        originales = {l: (bytes(usearch[l]), bytes(equipos[l][2]), bytes(games[l]), bytes(unitbase[l])) for l in idiomas}
        hh0, sd0 = bytes(hh), bytes(sd)
        if a.extension and not a.sin_gerentes and any(f.get('nombre') == 'Camellia Travis' for f in LISTA):
            import extension_jugadores
            for l in idiomas:
                extension_jugadores.preparar(N, rom, l, usearch[l], unitbase[l])
        th_en, ids_en, tb_en = equipos["en"]
        # ancho de los nombres en la lista de Nelly (ver nombre_corto)
        ancho_nombre = fuente_nftr(N.archivo_rom(rom, "/data_iz/font/FONT12T.NFTR"))
        limite_nombre = {}
        for l in idiomas:
            u = usearch[l]
            limite_nombre[l] = max(ancho_nombre(bytes(u[k * REG + 16:k * REG + 42]).split(b"\0")[0])
                                   for k in range(len(u) // REG) if u[k * REG + 44] != 0xFF)

        # ejemplos de instrucciones para los guiones que no las tienen (N.plantilla busca aqui)
        N.OTROS_GUIONES[:] = [N.ssd_leer(N.lz10_des(E[g]))[1] for g in (91100000, 90000000)]
        _, ins_ropa = N.ssd_leer(N.lz10_des(E[GUION_ROPA]))
        plantilla_ropa = next(x for x in ins_ropa if not x.etiqueta and x.op == 0x3058 and x.argc == 3
                              and [x.tipo(0), x.tipo(1), x.tipo(2)] == [1, 1, 1])

        npc_guiones = {}                       # guiones de mapa/capitulo ya cambiados por ocultar_npc
        # chicas fichables que llevaran el uniforme gris (ver chicas_grises)
        if globales and a.plantillas:
            os.makedirs(a.plantillas, exist_ok=True)
            for i in (FAB_GRIS_NORMAL, 1900100):
                fab_a_png(rom, i, os.path.join(a.plantillas, f"fab_{i}.png"))
            fab_a_png(rom, 0, os.path.join(a.plantillas, f"fab_{FAB_GRIS_GRANDE}.png"), N.lz10_des(fab_gris_grande(rom)))
            print("Plantillas de retrato en", a.plantillas,
                  f"(fab_{FAB_GRIS_NORMAL}: gris normal; fab_1900100: azul grande; fab_{FAB_GRIS_GRANDE}: gris grande del mod)")
        mas_fab, mas_pcb = [], []
        if globales and not a.sin_grande:
            guardar(f"pk/spr/char/pcb/{PCB_GRIS_GRANDE}.lz", pcb_gris_grande(rom))
            mas_pcb.append(PCB_GRIS_GRANDE)
            if a.retrato_grande:
                guardar(f"pk/face2d/fab/{FAB_GRIS_GRANDE}.lz", fab_desde_png(rom, a.retrato_grande))
                mas_fab.append(FAB_GRIS_GRANDE)
                print("Retrato grande gris:", a.retrato_grande)
            else:
                guardar(f"pk/face2d/fab/{FAB_GRIS_GRANDE}.lz", fab_gris_grande(rom))
                mas_fab.append(FAB_GRIS_GRANDE)
        grises, sin_gris = (chicas_grises(rom, N.archivo_rom(rom, "/data_iz/logic/en/unitbase.dat"), mas_fab, mas_pcb)
                            if globales else ([], []))
        # fuera los fichajes (llevan su ropa_mapa) y las gerentes (su ropa de NPC; Aurelia tiene
        # la azul de siempre y saldria gris)
        grises = [u for u in grises if u not in {f["unidad"] for f in LISTA} | UNIDADES_GERENTES]
        for f in LISTA:
            p = f["pachanga"]
            if f["guion"] in E and f["guion"] not in GUIONES_REUSADOS:
                sys.exit(f"El guion {f['guion']} ya existe en la ROM: elige otro numero")
            if f["guion"] not in E:
                sys.exit(f"El guion {f['guion']} no existe en la ROM: anadir guiones nuevos estropea la lista de Nelly")
            if p["guion"] in MCH:
                sys.exit(f"El guion de partido {p['guion']} ya existe en la ROM: elige otro numero")
            # 0) rango en HeadhuntData (nivel que muestra la lista de Nelly): el primero que ya
            #    tenga ese nivel; si no hay, una entrada nueva al final
            niveles = [struct.unpack_from("<H", hh, 2 + 4 * k)[0] for k in range(n_hh)]
            if f.get("tipo") == "ojeo":
                # ojeo de Celia: rango propio en ScoutData (ver GERENTES); que no lo use nadie mas
                rango = f["rango_ojeo"]
                n_sd = struct.unpack_from("<H", sd, 0)[0]
                if not 1 <= rango <= n_sd or len(sd) < 2 + 4 * n_sd:
                    sys.exit(f"ScoutData.dat: rango {rango} fuera de la tabla ({n_sd})")
                for lang in idiomas:
                    u = usearch[lang]
                    for k in range(len(u) // REG):
                        if (u[k * REG + 48] == 1 and u[k * REG + 44] == rango
                                and struct.unpack_from("<H", u, k * REG + 42)[0] != f["unidad"]):
                            sys.exit(f"[{lang}] el rango de ojeo {rango} ya lo usa la fila {k}")
                tabla = [struct.unpack_from("<HH", sd0, 2 + 4 * k) for k in range(n_sd)]
                coste = next((c for lv, c in tabla[:121] if lv >= f["nivel"]), tabla[0][1])
                struct.pack_into("<HH", sd, 2 + 4 * (rango - 1), f["nivel"], coste)
            elif f["nivel"] in niveles:
                rango = niveles.index(f["nivel"]) + 1                # el juego lee la entrada rango - 1
            else:
                coste = struct.unpack_from("<H", hh, 2 + 4 * (n_hh - 1) + 2)[0]
                hh += struct.pack("<HH", f["nivel"], coste)
                n_hh += 1
                rango = n_hh
                struct.pack_into("<H", hh, 0, n_hh)

            # 1) guion de fichaje nuevo
            base = N.lz10_des(E[f["guion_base"]])
            ins, cab, claves_sitio = guion_nuevo(f, base, plantilla_ropa)
            n_txt = struct.unpack_from("<H", cab, 0x0E)[0]
            ins, recl, txt_nuevos, viejas = funcion_hablar(ins, f, E)

            # 2) textos por idioma: el sitio en los textos de Nelly y el nombre del mapa (solo si
            #    cambia de sitio) y los textos nuevos de las funciones 7 y 8
            tam = 0
            textos = {}
            orden = None
            for lang in idiomas:
                T = dict(N.pk_leer(de_idioma(lang, "/data_iz/script/en/evet.pkh"), de_idioma(lang, "/data_iz/script/en/evet.pkb")))
                ents = [list(e) for e in N.evet_leer(N.lz10_des(T[f["guion_base"]]))]
                if len(ents) != n_txt:
                    sys.exit(f"[{lang}] el guion {f['guion_base']} tiene {len(ents)} textos y no {n_txt}")
                cambiados = mapas = 0
                if "sitio" in f:
                    por_clave = {e[0]: e for e in ents}
                    # los textos del sitio son los que cambian entre guiones de sitios distintos:
                    # se comparan con el 10010004 (otro sitio) para no tocar "Diga?" ni "no pierdas tiempo"
                    otro = {e[0]: e[2] for e in N.evet_leer(N.lz10_des(T[10010004]))}
                    # Cada par es "le he dicho que te espere en <sitio>" + un comentario de Nelly que
                    # tambien cambia con el jugador: solo se toca la primera frase de cada par.
                    distintos = [k for k in claves_sitio
                                 if k in por_clave and otro.get(k) is not None and otro[k] != por_clave[k][2]]
                    if len(distintos) % 2 and not f.get("sitio_repetido"):
                        sys.exit(f"[{lang}] los textos de Nelly no van por pares: {distintos}")
                    elegidos = distintos[0::2]
                    if f.get("sitio_repetido"):
                        primera = por_clave[claves_sitio[0]][2]
                        elegidos = [k for k in claves_sitio if k in por_clave and por_clave[k][2] == primera]
                    for k in elegidos:
                        por_clave[k][:] = N.entrada_texto(k, f["sitio"].get(lang, f["sitio"]["en"]))
                        cambiados += 1
                    for e in ents:
                        viejos = f["mapa_viejo"] if isinstance(f["mapa_viejo"], list) else [f["mapa_viejo"]]
                        if e[2].split(b"\0")[0].decode("latin1") in viejos:
                            e[2] = f["mapa"].encode() + b"\0" * (len(e[2]) - len(f["mapa"]))
                            mapas += 1
                    if not cambiados or not mapas:
                        sys.exit(f"[{lang}] no encontre los textos del sitio ({cambiados}) o el mapa ({mapas})")
                # sus frases de antes del Si/No cambian de sitio dentro de la funcion 7; el resto
                # de textos de la funcion 7 vieja se quitan: el juego, al cargar el guion, pone
                # cada texto en el argumento (instruccion, posicion) de su entrada sea cual sea
                # su tipo, y con Maddie los que sobraban (192, 200 y 207) caian en instrucciones
                # nuevas (la referencia del 6008 del Si/No) y el juego se colgaba al decir que si
                nuevas_ents = []
                for e in ents:
                    if e[0] in recl and e[1] == 1: e[0] = recl[e[0]]
                    elif e[0] in viejas: continue
                    nuevas_ents.append(e)
                ents = nuevas_ents
                if "previas" in f.get("textos", {}):            # sus frases de antes del Si/No, propias
                    pv, claves = f["textos"]["previas"], list(recl.values())
                    if len(pv) != len(claves):
                        sys.exit(f"{f['nombre']}: el guion {f['guion_base']} tiene {len(claves)} frases antes del Si/No, no {len(pv)}")
                    for clave, t in zip(claves, pv):
                        hechas = 0
                        for e in ents:
                            if e[0] == clave and e[1] == 1:
                                e[:] = N.entrada_texto(clave, t.get(lang, t["en"])); hechas += 1
                        if hechas != 1: sys.exit(f"[{lang}] no encontre la frase {clave} de antes del Si/No")
                enc = textos_encuentro(T)
                for clave, pos, que in txt_nuevos:
                    if isinstance(que, tuple):                       # nombre de efecto del encuentro
                        if que not in enc: sys.exit(f"[{lang}] falta el texto {que} del guion {GUION_ENCUENTRO}")
                        ents.append([clave, pos, enc[que]])
                    else:
                        t = f["textos"][que]
                        ents.append(N.entrada_texto(clave, t.get(lang, t["en"])))
                print(f"  [{lang}] textos del sitio: {cambiados}, nombres de mapa: {mapas}, "
                      f"textos nuevos: {len(txt_nuevos)}")
                ents = numerar_textos(ins, ents)
                if orden is None: orden = [(e[0], e[1]) for e in ents]
                elif orden != [(e[0], e[1]) for e in ents]:
                    sys.exit(f"[{lang}] los textos no coinciden con los del ingles")
                textos[lang] = N.evet_escribir(ents)
                tam = max(tam, len(textos[lang]) - 4)
            guion = N.ssd_escribir(cab, ins, tam, len(orden))
            if a.guion_original:
                # prueba: el guion nuevo es una copia exacta del de siempre (sin pachanga)
                guion = N.lz10_des(E[f["guion_base"]])
                for lang in idiomas:
                    T = dict(N.pk_leer(de_idioma(lang, "/data_iz/script/en/evet.pkh"), de_idioma(lang, "/data_iz/script/en/evet.pkb")))
                    textos[lang] = N.lz10_des(T[f["guion_base"]])
            guardar(f"pk/eve/{f['guion']}.lz", N.lz10_com(guion))
            for lang, datos in textos.items():
                guardar(f"pk/evet/{lang}/{f['guion']}.lz", N.lz10_com(datos))

            # 3) usearch.dat de cada idioma: se puede buscar, su rango y el guion nuevo
            for lang in idiomas:
                u = usearch[lang]
                filas = [k for k in range(len(u) // REG) if struct.unpack_from("<H", u, k * REG + 42)[0] == f["unidad"]]
                if len(filas) != 1:
                    sys.exit(f"[{lang}] usearch.dat: {len(filas)} filas con la unidad {f['unidad']:#x}")
                o = filas[0] * REG
                # nombre en la lista de Nelly (+16, 26 bytes; FONT12T): si es mas ancho que el mas
                # ancho de los que ya salen en la lista (Cameron Morefield, 91 px), se acorta como
                # hace el juego (Samantha Moonlight -> S. Moonlight). Tambien en unitbase (+0, 32
                # bytes), como el juego con "A. Lovely". Visto por el usuario el 2026-11-22.
                nom = bytes(u[o + 16:o + 42]).split(b"\0")[0]
                corto = nombre_corto(nom, ancho_nombre, limite_nombre[lang])
                if corto != nom:
                    u[o + 16:o + 42] = corto.ljust(26, b"\0")
                    ub = unitbase[lang]
                    for k in range(len(ub) // 96):
                        if struct.unpack_from("<H", ub, k * 96 + 0x42)[0] == f["unidad"] and bytes(ub[k * 96:k * 96 + 32]).split(b"\0")[0] == nom:
                            ub[k * 96:k * 96 + 32] = corto.ljust(32, b"\0")
                    print(f"  [{lang}] nombre acortado: {nom.decode('latin-1')} -> {corto.decode('latin-1')}")
                antes = bytes(u[o + 44:o + 56])
                if f["unidad"] in UNIDADES_GERENTES:
                    # El álbum comprueba el bit 1 de usearch +0x31 al contar y listar.
                    u[o + 49] |= 0x02
                if f["unidad"] == 0x9A5:
                    ruta_club = "/data_iz/logic/en/clubinfo.dat"
                    guardar(f"idioma/{lang}{ruta_club}",
                            club_aurelia(de_idioma(lang, ruta_club), u, o, lang))
                u[o + 44] = rango
                struct.pack_into("<I", u, o + 52, f["guion"])
                print(f"  [{lang}] usearch fila {filas[0]}: {antes.hex(' ')} -> {bytes(u[o + 44:o + 56]).hex(' ')}")

            # 4) equipo de la pachanga (team.pkh/pkb de cada idioma): la estructura de una
            #    pachanga normal con el escudo y la equipacion de Zeus y sus 4 jugadores
            for lang in idiomas:
                th, ids, tb = equipos[lang]
                if p["equipo"] in ids:
                    sys.exit(f"[{lang}] el equipo {p['equipo']} ya existe")
                reg = lambda t: bytes(tb[ids.index(t) * TEAM_REG:(ids.index(t) + 1) * TEAM_REG])
                # equipo de donde salen escudo, ropa, equipaciones y huecos (Zeus si no se dice)
                zeus, pach = reg(p.get("equipo_origen", EQUIPO_ZEUS)), bytearray(reg(EQUIPO_BASE))
                pach[0:32] = nombre_equipo(lang, unitbase[lang], f["unidad"], f.get("nombre_equipo"))
                struct.pack_into("<H", pach, 32, p["equipo"])
                pach[34:36] = zeus[34:36]                            # escuela (escudo)
                pach[38:40] = zeus[38:40]
                pach[46:54] = zeus[46:54]                            # capitan, equipaciones
                struct.pack_into("<H", pach, 36, p["formacion"])
                struct.pack_into("<H", pach, 46, p["capitan"])
                huecos = {struct.unpack_from("<H", zeus, 64 + 8 * j)[0]: zeus[64 + 8 * j:72 + 8 * j] for j in range(32)}
                for j in range(32):                                  # todos los huecos vacios...
                    pach[64 + 8 * j:72 + 8 * j] = bytes([0, 0, 0, j + 1, 1 + j % 2, 0, 0, 0])
                for j, unidad in enumerate(p["jugadores"]):          # ...menos los de los 4 jugadores
                    if unidad not in huecos and p.get("jugadores_sueltos"):
                        huecos[unidad] = struct.pack("<H", unidad) + bytes(6)   # (unidad, puesto, numero, nivel de mas)
                    if unidad not in huecos:
                        sys.exit(f"[{lang}] la unidad {unidad:#x} no esta en el equipo {p.get('equipo_origen', EQUIPO_ZEUS)}")
                    h = bytearray(huecos[unidad]); h[2] = h[3] = j + 1
                    h[4] = 0                                         # sin niveles de mas
                    pach[64 + 8 * j:72 + 8 * j] = h
                k = next((k for k, i in enumerate(ids) if i > p["equipo"]), len(ids))
                ids.insert(k, p["equipo"])
                tb[k * TEAM_REG:k * TEAM_REG] = pach
                if lang == idiomas[0]:
                    print(f"  equipo {p['equipo']} '{pach[:32].split(bytes(1))[0].decode('latin-1')}': "
                          + ", ".join(f"{u:#x}" for u in p["jugadores"]))

            # 5) partido de games.dat de cada idioma
            for lang in idiomas:
                g = games[lang]
                o = p["partido"] * 48
                if any(g[o:o + 46]):
                    sys.exit(f"[{lang}] el partido {p['partido']} de games.dat no esta libre")
                r = bytearray(g[GAMES_BASE * 48:GAMES_BASE * 48 + 48])
                struct.pack_into("<H", r, 0, p["equipo"])
                r[2], r[3] = 1, p["nivel"]                           # nivel fijo
                r[8:10] = b"\0\0"     # ropa de pachanga del rival (0x16D = la del club de tenis): 0 = la de su equipo
                r[30:32] = b"\0\0"    # bit 2: orden de los jugadores al azar
                r[10] = p["regla"]
                r[18] = p["musica"]
                struct.pack_into("<I", r, 20, p["guion"])
                r[28] = p["premio"]
                if "campo" in p:                                     # campo (logic/en/fieldinf.dat, 384 bytes)
                    struct.pack_into("<H", r, 4, p["campo"])
                rr = p["partido_regla"] * 48
                if g[rr + 10] != p["regla"]:
                    sys.exit(f"[{lang}] el partido {p['partido_regla']} no tiene la regla {p['regla']:#x}")
                r[46:48] = g[rr + 46:rr + 48]                        # texto de la condicion de ese idioma
                g[o:o + 48] = r
                if lang == idiomas[0]:
                    print(f"  partido {p['partido']}: {bytes(r).hex(' ')}")

            # 6) guion del partido y sus textos
            base_mch = N.lz10_des(MCH[GAMES_BASE_GUION])
            o_eq = ids_en.index(p.get("equipo_origen", EQUIPO_ZEUS)) * TEAM_REG
            cab_m, ins_m = guion_partido(base_mch, f, struct.unpack_from("<H", tb_en, o_eq + 38)[0])
            n_m = struct.unpack_from("<H", cab_m, 0x0E)[0]
            tam_m = 0
            textos_m = {}
            clave_frase = next(x for x in ins_m if x.op == 0x301D and x.tipo(0) == 3).idx
            for lang in idiomas:
                T = dict(N.pk_leer(de_idioma(lang, "/data_iz/script/en/mcht.pkh"), de_idioma(lang, "/data_iz/script/en/mcht.pkb")))
                ents = [list(e) for e in N.evet_leer(N.lz10_des(T[GAMES_BASE_GUION]))]
                musica = 0
                for e in ents:                            # musica de antes del partido: P07 -> P0<musica>
                    if e[2].split(b"\0")[0] == b"P07":
                        e[2] = b"P0%d" % p["musica"] + e[2][3:]; musica += 1
                if musica != 1:
                    sys.exit(f"[{lang}] no encontre la musica P07 en el guion {GAMES_BASE_GUION}")
                hechos = 0
                for e in ents:
                    if e[0] == clave_frase and e[1] == 1:
                        e[:] = N.entrada_texto(clave_frase, f["textos"]["partido"].get(lang, f["textos"]["partido"]["en"]))
                        hechos += 1
                if hechos != 1:
                    sys.exit(f"[{lang}] no encontre la frase del rival en el guion {GAMES_BASE_GUION}")
                textos_m[lang] = N.evet_escribir(ents)
                tam_m = max(tam_m, len(textos_m[lang]) - 4)
            guardar(f"pk/mch/{p['guion']}.lz", N.lz10_com(N.ssd_escribir(cab_m, ins_m, tam_m, n_m)))
            for lang, datos in textos_m.items():
                guardar(f"pk/mcht/{lang}/{p['guion']}.lz", N.lz10_com(datos))
            if f["unidad"] == 0x9A5:
                gid = 80000090
                ssd = npc_guiones.get(gid) or N.lz10_des(E[gid])
                npc_guiones[gid] = filtrar_apariciones_aurelia(ssd)
                guardar(f"pk/eve/{gid}.lz", N.lz10_com(npc_guiones[gid]))
            # 7) su NPC normal del mapa: oculto mientras su fichaje este pendiente
            if f.get("ocultar_npc"):
                for gid in sorted(E):
                    if not (91000000 <= gid < 92000000 or 80000000 <= gid < 82000000): continue
                    if f.get("npc_guiones") and gid not in f["npc_guiones"]: continue
                    # si otro fichaje ya cambio este guion (Maddie y Samantha en 91050000), sobre ese
                    nuevo = ocultar_npc(npc_guiones.get(gid) or N.lz10_des(E[gid]), f["unidad"], plantilla_ropa,
                                        f.get("ropa_npc", 0), f.get("npc_unidad"), f.get("npc_cond"))
                    if nuevo:
                        npc_guiones[gid] = nuevo
                        guardar(f"pk/eve/{gid}.lz", N.lz10_com(nuevo))
                        print(f"  NPC de {f['nombre']} oculto con el fichaje pendiente en el guion {gid}")
                # el NPC y las escenas donde sale: personaje [unidad, 1] (ver a_indice_1). Los
                # guiones de fichaje (1001xxxx) crean al que se une con [0x20006, 0] y no se tocan.
                for gid in sorted(E):
                    if a.sin_indice or f.get("npc_unidad") is not None: break   # NPC con otra unidad: no hace falta
                    if 10010000 <= gid < 10020000 or gid in GUIONES_REUSADOS: continue
                    ssd = npc_guiones.get(gid)
                    if ssd is None:
                        try: ssd = N.lz10_des(E[gid])
                        except Exception: continue
                    if ssd[:4] != b"SSD\0": continue
                    cab_h, ins_h = N.ssd_leer(ssd)
                    if not a_indice_1(ins_h, f["unidad"]): continue
                    nuevo = N.ssd_escribir(cab_h, ins_h, struct.unpack_from("<I", cab_h, 0x14)[0],
                                           struct.unpack_from("<H", cab_h, 0x0E)[0])
                    npc_guiones[gid] = nuevo
                    guardar(f"pk/eve/{gid}.lz", N.lz10_com(nuevo))
                    print(f"  {f['nombre']} como personaje [unidad, 1] en el guion {gid}")
            print(f"{f['nombre']}: guion {f['guion']} (copia del {f['guion_base']}), "
                  f"mapa {f.get('mapa', 'el de siempre')}, nivel {f['nivel']} (rango {rango}); "
                  f"pachanga = partido {p['partido']} a nivel {p['nivel']}, guion de partido {p['guion']}")

        # caras de los dialogos: 0x301A [tipo, unidad, 0, cara] sin ropa usa la de siempre
        # (unitbase +0x50), que el mod cambia al uniforme de Raimon. En los amistosos con NPC
        # (94000046, Veteranos) Hillman salia con el de Raimon (probado por el usuario el
        # 2026-11-22). Se les pone la ropa: en los partidos (mch), la del equipo del partido
        # (team +38, +1 si es su portero, como hace el juego con los demas: 0x35/0x36); en el
        # mapa (eve), la de siempre de la ROM.
        if globales and not a.sin_caras:
            caras_ropa(E, MCH, rom, npc_guiones, guardar, grises, plantilla_ropa, LISTA)

        for lang in idiomas:
            u0, tb0, g0, ub0 = originales[lang]
            if bytes(usearch[lang]) != u0:
                guardar(f"idioma/{lang}/data_iz/logic/en/usearch.dat", bytes(usearch[lang]))
            th, ids, tb = equipos[lang]
            th2 = bytearray(th)
            for i in ids: th2 += struct.pack("<I", i)
            th2 += b"\xff\xff\xff\xff"
            struct.pack_into("<H", th2, 0x16, len(ids))
            struct.pack_into("<H", th2, 0x10, len(th2))
            if bytes(tb) != tb0:
                guardar(f"idioma/{lang}/data_iz/logic/en/team.pkh", bytes(th2))
                guardar(f"idioma/{lang}/data_iz/logic/en/team.pkb", bytes(tb))
            if bytes(games[lang]) != g0:
                guardar(f"idioma/{lang}/data_iz/logic/en/games.dat", bytes(games[lang]))
            # ropa de siempre de cada fichaje = uniforme de Raimon: unitbase +0x50 (Mark 0x191,
            # Maddie 0x29, Samantha 0x133). De ahi salen su ficha al unirse, sus fichas de
            # candidato y el muñeco de "Nuevo miembro" (0x0207A5C0); sus NPC normales llevan la
            # suya puesta por el mod (ropa_npc). Probado por el usuario: sin esto Samantha salia
            # con su ropa en el mapa y en "Nuevo miembro".
            ub = unitbase[lang]
            for f in ([] if a.sin_ropa else LISTA):
                for k in range(len(ub) // 96):
                    if struct.unpack_from("<H", ub, k * 96 + 0x42)[0] == f["unidad"]:
                        struct.pack_into("<H", ub, k * 96 + 0x50, f.get("ropa_mapa", ROPA_MAPA))
            # chicas del uniforme gris: tambien en unitbase, porque la pantalla de "Nuevo miembro"
            # y el selector al ficharlas usan la ropa de unitbase (0x0207A5C0) y no la de la ficha
            # (probado por el usuario con Lovely, 2026-11-22: salia con la de siempre)
            gset = set([] if a.sin_ropa else grises)
            for k in range(len(ub) // 96):
                if struct.unpack_from("<H", ub, k * 96 + 0x42)[0] in gset:
                    struct.pack_into("<H", ub, k * 96 + 0x50, ROPA_CHICAS)
            if bytes(ub) != ub0:
                guardar(f"idioma/{lang}/data_iz/logic/en/unitbase.dat", bytes(ub))
        # nombre del equipo de cada pachanga para el complemento (ver funcion_hablar)
        cfg = ["# nombre <equipo> <idioma> <texto en hex>: nombre del rival en la pachanga"]
        for f in LISTA:
            for lang in idiomas:
                t = nombre_equipo(lang, unitbase[lang], f["unidad"], f.get("nombre_equipo")).rstrip(b"\0")
                cfg.append(f"nombre {f['pachanga']['equipo']} {lang} {t.hex()}")
        # ropa del mapa de cada fichaje cuando ya es tuyo (la cambia el complemento en su ficha)
        cfg.append("# ropa <unidad> <ropa> (hex): ropa en el mapa de tu ficha de ese jugador")
        for f in LISTA:
            cfg.append(f"ropa {f['unidad']:x} {f.get('ropa_mapa', ROPA_MAPA):x}")
        # chicas fichables con el uniforme gris (cuando son tuyas o candidatas; sus NPC y sus caras
        # en la historia siguen con su ropa de siempre)
        for u in grises:
            cfg.append(f"ropa {u:x} {ROPA_CHICAS:x}")
        if globales:
            print(f"Chicas con el uniforme gris: {len(grises)} (+ Maddie y Samantha); sin el (falta su dibujo): {len(sin_gris)}")
        salida["fichajes.cfg"] = ("\n".join(cfg) + "\n").encode()
        if bytes(hh) != hh0: guardar("data_iz/logic/HeadhuntData.dat", bytes(hh))
        if bytes(sd) != sd0: guardar("data_iz/logic/ScoutData.dat", bytes(sd))
        return salida

    import contextlib, io
    def escribir(mod, salida, mod_txt):
        dest = os.path.join(a.mods, mod)
        for viejo in ("pk", "idioma", "data_iz", "fichajes.cfg", "album.cfg"):  # versiones anteriores
            q = os.path.join(dest, viejo)
            shutil.rmtree(q, ignore_errors=True) if os.path.isdir(q) else (os.path.exists(q) and os.remove(q))
        for rel, datos in salida.items():
            q = os.path.join(dest, rel); os.makedirs(os.path.dirname(q), exist_ok=True)
            open(q, "wb").write(datos)
        N.escribir_mod_txt(dest, mod_txt)
        print("Mod creado en", dest, f"({len(salida)} archivos) - activalo en Esc > Mods y reinicia")

    salida_f = con_layton(construir(FICHAJES, True))
    if a.sin_gerentes or not GERENTES:
        escribir(MOD, salida_f, MOD_TXT)
        return
    # Mod "gerentes": lo suyo sobre la ROM y, para los archivos que tambien cambia
    # fichajes_imposibles (usearch, equipos, partidos, guiones de capitulo...), la version con
    # los dos: "<archivo>+fichajes_imposibles" (el complemento la usa solo si ese mod esta
    # activo, y entonces manda sobre las dos sueltas, sea cual sea el orden de los mods)
    print("\n=== Gerentes ===")
    salida_g = construir(GERENTES, False)
    salida_g.update(uniforme_celia)
    salida_g = con_extension(salida_g)
    with contextlib.redirect_stdout(io.StringIO()):
        salida_fg = con_extension(con_layton(construir(FICHAJES + GERENTES, True)))
    juntos = 0
    for rel in list(salida_g):
        if rel == "fichajes.cfg" or rel not in salida_f or salida_fg.get(rel) in (None, salida_g[rel]):
            continue
        if rel.startswith("pk/"):
            base, ext = os.path.splitext(rel)
            salida_g[f"{base}+{MOD}{ext}"] = salida_fg[rel]
        else:
            salida_g[f"{rel}+{MOD}"] = salida_fg[rel]
        juntos += 1
    print(f"Archivos compartidos con {MOD} (version con los dos mods): {juntos}")
    ruta_ojeo = "pk/eve/97000001.lz"
    original = E[97000001]
    bancos = {}
    for lang in idiomas:
        prefijo = "/data_iz/script/en/evet"
        banco = dict(N.pk_leer(de_idioma(lang, prefijo + ".pkh"), de_idioma(lang, prefijo + ".pkb")))
        bancos[lang] = banco[97000001]
    def generar_celia(base, sufijo):
        comun = ojeo_retirar_al_aceptar(base, E[91100000])
        evento, textos = salida_periodista(comun, original, bancos)
        salida_g[f"pk/eve/97000001{sufijo}.lz"] = evento
        for lang, texto in textos.items():
            salida_g[f"pk/evet/{lang}/97000001{sufijo}.lz"] = texto
    generar_celia(original, "")
    ruta_instantanea = os.path.join(a.mods, "ojeo_instantaneo", ruta_ojeo)
    if os.path.isfile(ruta_instantanea):
        with open(ruta_instantanea, "rb") as archivo:
            generar_celia(archivo.read(), "+ojeo_instantaneo")
    escribir(MOD, salida_f, MOD_TXT)
    escribir(MOD_GERENTES, salida_g, MOD_TXT_GERENTES)


GAMES_BASE_GUION = 94200134                    # guion de partido del registro 134

MOD_TXT = {
    "nombre": "Fichajes imposibles", "nombre_en": "Impossible signings",
    "descripcion": "Jugadores que normalmente no se pueden fichar. Se buscan con Nelly, "
                   "te esperan en un sitio especial y antes de unirse te retan a una pachanga. "
                   "Byron Love (en lo alto de la Torre), Poseidon (delante de la estacion) y "
                   "Maddie Moonlight (en el barrio de tiendas).",
    "descripcion_en": "Players who normally can't be signed. Find them with Nelly; they wait "
                      "for you in a special place and challenge you to a match before joining. "
                      "Byron Love (top of the Tower), Poseidon (in front of the station) and "
                      "Maddie Moonlight (shopping district).",
    "desbloqueo": "Busca a Byron o a Poseidon (por equipo: Zeus) o a Maddie (Inazuma Kids FC) "
                  "con Nelly, ve a donde te diga y ganale la pachanga (Byron: el primero que "
                  "meta 2 goles; Poseidon y Maddie: el primer gol).",
    "desbloqueo_en": "Find Byron or Poseidon (by team: Zeus) or Maddie (Inazuma Kids FC) with "
                     "Nelly, go where she tells you and win the match (Byron: first to score 2 "
                     "goals; Poseidon and Maddie: first goal).",
}

if __name__ == "__main__":
    main()
