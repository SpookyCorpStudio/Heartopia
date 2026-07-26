"""
Donnees du jeu Heartopia extraites de Maptopia (3T6-dsc/Maptopia).
Coordonnees carte, PNJ, arrets de bus, ressources, poissons, insectes.

Enrichi avec HeartoDex (Slyreus/Faunopia) : conditions de spawn par
espece (heure, meteo, lieu) pour 57 especes (oiseaux, insectes, poissons).
"""

import json
from pathlib import Path

# ============================================================================
#  ARRETS DE BUS (Fast Travel)
# ============================================================================

BUS_STOPS = {
    "banlieue_ouest":    {"name": "Banlieue Ouest",     "coords": [-533, 340]},
    "banlieue_village":  {"name": "Banlieue Village",    "coords": [-519, 639]},
    "village_pecheurs":  {"name": "Village Pecheurs",    "coords": [-654, 479]},
    "champ_fleurs":      {"name": "Champ de Fleurs",     "coords": [-532, 218]},
    "montagne_thermale": {"name": "Montagne Thermale",   "coords": [-222, 512]},
    "banlieue_nord":     {"name": "Banlieue Nord",       "coords": [-373, 480]},
    "place_centrale":    {"name": "Place Centrale",      "coords": [-497, 481]},
    "foret":             {"name": "Foret",               "coords": [-500, 798]},
}

# ============================================================================
#  PNJ IMPORTANTS
# ============================================================================

NPCS = {
    "albert_jr":    {"name": "Albert Jr.",    "coords": [-532.4, 634.8], "role": "Achat/Vente"},
    "vanya":        {"name": "Vanya",         "coords": [-456, 549],     "role": "Peche (items)"},
    "naniwa":       {"name": "Naniwa",        "coords": [-502, 582],     "role": "Insectes (items)"},
    "massimo":      {"name": "Massimo",       "coords": [-446, 493],     "role": "Cuisine"},
    "blanc":        {"name": "Blanc",         "coords": [-528.3, 560.3], "role": "Jardin"},
    "ka_ching":     {"name": "Ka Ching",      "coords": [-412, 418],     "role": "Magasin general"},
    "annie":        {"name": "Annie",         "coords": [-499.8, 499.0], "role": "Instruments"},
    "bill":         {"name": "Bill",          "coords": [-734.8, 445.8], "role": "Peche premium"},
    "mme_joan":     {"name": "Mme Joan",      "coords": [-502, 519],     "role": "Animaux"},
    "bob":          {"name": "Bob",           "coords": [-471, 501],     "role": "Quetes"},
    "bailey_j":     {"name": "Bailey J",      "coords": [-498, 526],     "role": "Oiseaux"},
    "doris":        {"name": "Doris (pluie)", "coords": [-509.4, 414],   "role": "Vendeur secret (arc-en-ciel)"},
}

# ============================================================================
#  COORDONNEES DES RESSOURCES (sans outil = ramassage a la main)
# ============================================================================

RESOURCES = {
    "framboise": {
        "type": "fruit",
        "tool": None,
        "coords": [
            [-680.8, 330.9], [-668.5, 352.1], [-667.9, 268.5], [-648.3, 288.6],
            [-613.5, 317.4], [-602.8, 274.5], [-617.6, 211.6], [-571.5, 254.4],
            [-538.9, 208.6], [-527.8, 251.6], [-535.8, 288.3], [-503.1, 242.9],
            [-495, 222.4], [-453.8, 222.4], [-438.6, 246], [-395, 247.4],
            [-387.1, 269.5],
        ],
    },
    "myrtille": {
        "type": "fruit",
        "tool": None,
        "coords": [
            [-642.9, 371.9], [-631.9, 368.4], [-628.5, 365.5], [-606.8, 350.3],
            [-602.5, 342.3], [-590.1, 334.1], [-575.6, 332.1], [-562.1, 330],
            [-544.9, 324.5], [-518.4, 320.3], [-515.9, 320.5], [-500.8, 321.1],
            [-479.3, 328.6], [-468.3, 320], [-437.3, 313.9], [-411.4, 311.4],
            [-400.3, 311.4], [-379.5, 304.1], [-327.4, 352], [-313.6, 339],
            [-328.6, 371.5], [-324.4, 389.3], [-297.9, 410.8], [-271.6, 395.4],
            [-319.9, 413.5], [-330.4, 421.6], [-333.4, 450], [-338.6, 468.6],
            [-297.4, 484.4], [-349, 489.4], [-356.5, 499.3], [-360.4, 526.4],
            [-355.5, 545.1], [-352.9, 565.9], [-316, 558.1], [-363.6, 578.4],
            [-365.3, 609], [-360.9, 628.1], [-343, 634], [-388, 655.4],
            [-400.9, 654.3], [-421.9, 656.4], [-444.1, 670.6], [-462.5, 654],
            [-476.8, 654.6], [-491.6, 656.3], [-506.4, 672.4], [-525.4, 688],
            [-542.6, 650], [-559.3, 644.9], [-575.6, 651], [-597.8, 643.8],
            [-604.8, 633.8], [-627.9, 619.4],
        ],
    },
    "pomme": {
        "type": "fruit",
        "tool": None,
        "coords": [
            [-356.3, 493], [-365.4, 560.1], [-362.4, 581], [-324.6, 570.1],
            [-296, 610.3], [-365.6, 619.5], [-362.8, 628.5], [-393.5, 654.8],
            [-420.6, 653.3], [-436.1, 665.4], [-444.4, 685.1], [-436.6, 697.5],
            [-458.4, 744.9], [-505, 677.3], [-494.5, 657], [-459.8, 653.6],
            [-530.1, 677.9], [-540.1, 648.6], [-592.8, 676.6], [-606.9, 634.1],
            [-629.3, 623],
        ],
    },
    "orange": {
        "type": "fruit",
        "tool": None,
        "coords": [
            [-650.1, 370.9], [-639.5, 372], [-607.3, 351.4], [-602.9, 343.5],
            [-588.6, 336.6], [-559.6, 329.5], [-542.1, 324.8], [-515, 319.5],
            [-470.5, 321], [-461.4, 271.5], [-410.8, 314], [-397.3, 310.1],
            [-310.9, 339.3], [-327.6, 373.9], [-324.9, 391.9], [-295.4, 411.1],
            [-330.4, 420.9], [-333.8, 452.9],
        ],
    },
    "pierre": {
        "type": "minerai",
        "tool": "pickaxe",
        "coords": [
            [-615.9, 316], [-641.5, 278.8], [-558.4, 257.4], [-535, 292],
            [-499.5, 241.1], [-466.8, 283.1], [-407.1, 244.1], [-284, 402.8],
            [-254.6, 367.9], [-309.4, 479.1], [-263, 466.6], [-289.1, 544.6],
            [-315.5, 567.9], [-298.6, 625.4], [-391.3, 726.9], [-443.6, 697],
            [-468.6, 733.8], [-519, 714.9], [-564.9, 732.8], [-605.1, 680.3],
            [-673.9, 684.1],
        ],
    },
    "grand_arbre": {
        "type": "bois",
        "tool": "axe",
        "coords": [
            [-612, 424.5], [-641.8, 369], [-351, 329.5], [-414.3, 337.1],
            [-396.3, 608.9], [-376.3, 624], [-616, 593.6], [-672.3, 642],
        ],
    },
    "cepe": {
        "type": "champignon",
        "tool": None,
        "coords": [
            [-615, 796.9], [-620, 778.1], [-610.6, 759.9], [-634.9, 745.5],
            [-650, 773.5], [-639, 800.6], [-543.5, 776.3], [-523.6, 777],
            [-524.3, 818.9], [-479.9, 780.8], [-464.3, 775.6], [-472.1, 801],
            [-477.3, 825.8], [-438.4, 789.3], [-410.5, 776.8], [-404.1, 794.1],
            [-415.8, 799.1],
        ],
    },
    "truffe_noire": {
        "type": "champignon",
        "tool": None,
        "coords": [
            [-358.1, 911.1], [-357.4, 926.1], [-340.4, 913.6],
            [-325.8, 920], [-342.1, 956.5], [-363.3, 961.8],
        ],
    },
    "lentin": {
        "type": "champignon",
        "tool": None,
        "coords": [
            [-772.3, 411.8], [-763.5, 397], [-736.8, 426.1], [-717.3, 446.8],
            [-705.8, 432.1], [-667.1, 462.5], [-666.6, 482.5], [-698.5, 491.8],
            [-698.3, 520.5], [-690.3, 542.6], [-686.4, 553.1], [-719.8, 546.6],
            [-724.8, 555.3], [-707.5, 575.9], [-714.9, 596.3],
        ],
    },
    "mousseron": {
        "type": "champignon",
        "tool": None,
        "coords": [
            [-676.3, 271.5], [-667.8, 264], [-686.3, 260.8], [-706.3, 253.5],
            [-632.8, 247.3], [-601.3, 229.5], [-577.5, 242.8], [-553.5, 237.3],
            [-491.8, 177.8], [-480.5, 192.5], [-459.8, 225.8], [-440.3, 230.3],
            [-420.3, 202.8], [-408.3, 178.8],
        ],
    },
    "pleurote": {
        "type": "champignon",
        "tool": None,
        "coords": [
            [-220.5, 355.3], [-207.5, 352.6], [-145.3, 303], [-162.5, 296],
            [-190.5, 294.3], [-210.3, 301.8], [-221.3, 310], [-214, 421.1],
            [-196.1, 428.4], [-174.4, 399.8], [-212.6, 470.8], [-232.5, 522.3],
            [-205.8, 512.4], [-194.9, 526.1], [-169, 510.6], [-167.9, 533.9],
            [-186, 547.6], [-189.3, 583.9],
        ],
    },
}

# ============================================================================
#  ZONES DE FARM (groupees par arret de bus le plus proche)
# ============================================================================

FARMING_ZONES = {
    "champ_fleurs": {
        "bus": "champ_fleurs",
        "resources": ["framboise", "mousseron", "orange", "pierre"],
        "description": "Nord - Fruits, champignons, pierres",
    },
    "banlieue_nord": {
        "bus": "banlieue_nord",
        "resources": ["myrtille", "orange", "pierre"],
        "description": "Centre-est - Myrtilles, oranges",
    },
    "banlieue_village": {
        "bus": "banlieue_village",
        "resources": ["pomme", "myrtille", "grand_arbre"],
        "description": "Sud - Pommes, myrtilles, bois",
    },
    "foret": {
        "bus": "foret",
        "resources": ["cepe", "pomme", "pierre", "grand_arbre"],
        "description": "Foret - Cepes, pommes, pierres, bois",
    },
    "village_pecheurs": {
        "bus": "village_pecheurs",
        "resources": ["lentin", "grand_arbre"],
        "description": "Ouest - Lentins, bois",
    },
    "montagne_thermale": {
        "bus": "montagne_thermale",
        "resources": ["pleurote", "pierre"],
        "description": "Est - Pleurotes, pierres, hot springs (regen energie)",
    },
}

# ============================================================================
#  ZONES DE PECHE (13 zones referencees)
# ============================================================================

FISHING_ZONES = {
    "lac_prairie":       {"name": "Lac de la Prairie",        "bus": "champ_fleurs",      "coords": [-536, 232]},
    "riviere_aurore":    {"name": "Riviere Aurore",           "bus": "banlieue_nord",      "coords": [-337, 319]},
    "lac_volcanique":    {"name": "Lac Volcanique",           "bus": "montagne_thermale",  "coords": [-176, 394]},
    "lac_source":        {"name": "Lac Source Thermale",      "bus": "montagne_thermale",  "coords": [-265, 537]},
    "riviere_profonde":  {"name": "Riviere Peu Profonde",     "bus": "banlieue_nord",      "coords": [-344, 652]},
    "lac_foret":         {"name": "Lac de la Foret",          "bus": "foret",              "coords": [-598, 748]},
    "lac_haut_foret":    {"name": "Haut Lac Foret",           "bus": "foret",              "coords": [-431, 774]},
    "lac_banlieue":      {"name": "Lac de Banlieue",          "bus": "banlieue_ouest",     "coords": [-608, 481]},
    "riviere_tranquille":{"name": "Riviere Tranquille",       "bus": "village_pecheurs",   "coords": [-669, 368]},
    "riviere_geants":    {"name": "Riviere Arbres Geants",    "bus": "banlieue_village",   "coords": [-674, 627]},
    "mer_calme":         {"name": "Mer Calme",               "bus": "village_pecheurs",   "coords": [-783, 478]},
    "mer_baleine":       {"name": "Mer de la Baleine",        "bus": "champ_fleurs",       "coords": [-534, 92]},
    "mer_ancienne":      {"name": "Mer Ancienne",             "bus": "montagne_thermale",  "coords": [-68, 497]},
}

# ============================================================================
#  POISSONS (70 especes referencees)
# ============================================================================

# Poissons rares par meteo
FISH_RAIN_ONLY = ["Brochet tachete", "Moule", "Poisson rouge"]
FISH_RAINBOW_ONLY = ["Chimere argentee", "Carpe papillon", "Regalec"]

# Poissons par zone d'eau (mer vs lac vs riviere)
FISH_BY_WATER = {
    "mer": ["Baudroie", "Bonite", "Maquereau atlantique", "Sardine",
            "Hippocampe", "Poisson-clown", "Langouste europeenne",
            "Seiche europeenne", "Pieuvre", "Roussette", "Turbot",
            "Crevette de la mer", "Rouget barbet", "Grondin perlon"],
    "lac": ["Carpe europeenne", "Carpe argentee", "Carpe noire",
            "Perche de riviere", "Silure europeen", "Tilapia",
            "Tanche doree", "Grand black-bass", "Omble chevalier"],
    "riviere": ["Ablette", "Barbeau", "Barbillon", "Vairon", "Tetard",
                "Chabot", "Eperlan", "Loche des fleurs", "Loche des rochers",
                "Grenouille europeenne", "Ecrevisse noble", "Crabe de ruisseau"],
}

FISH_SPECIES = [
    "Ablette", "Acantharchus pomotis", "Anguille europeenne",
    "Aphyosemion striatum", "Barbeau", "Barbillon", "Baudroie",
    "Bernard-l'ermite", "Blennie de riviere", "Bonite",
    "Brochet tachete", "Carpe argentee", "Carpe europeenne",
    "Carpe papillon", "Carpe noire", "Chabot", "Chimere argentee",
    "Comete coussut", "Crabe de ruisseau", "Crevette de la mer",
    "Crevette verte", "Ecrevisse noble", "Ecrevisse noble bleue",
    "Eglefin", "Eperlan", "Fera", "Grand black-bass",
    "Grenouille europeenne", "Gobie", "Grondin perlon",
    "Hippocampe", "Huchon", "Langouste europeenne",
    "Loche des fleurs", "Loche des rochers", "Lotte",
    "Maquereau atlantique", "Moule", "Omble chevalier", "Ombrine",
    "Pagellus bogaraveo", "Perche de mer", "Perche de prunier",
    "Perche de riviere", "Pieuvre", "Pieuvre naine",
    "Poisson-tigre", "Plie europeenne", "Poisson-clown",
    "Poisson epineux", "Poisson-globe de riviere", "Poisson rouge",
    "Poisson-ruban", "Poisson aux yeux rouges", "Regalec",
    "Rouget barbet", "Roussette", "Sandre blanc",
    "Saumon atlantique", "Saumon keta", "Saurel", "Sardine",
    "Seiche europeenne", "Silure europeen", "Tanche doree",
    "Tetard", "Tilapia", "Turbot", "Vairon", "Zingel streber",
]

# ============================================================================
#  INSECTES (39 especes)
# ============================================================================

INSECT_SPECIES = [
    "Abeille a queue blanche", "Abeille charpentiere bleue",
    "Abeille charpentiere violette", "Actias neidhoederi",
    "Azure des nerpruns", "Bourdon", "Capricorne tigre",
    "Cetoine etoile bleue", "Cicindele verte", "Cigale",
    "Citron aspasia", "Coccinelle a 7 points", "Coccinelle asiatique",
    "Criocere de l'asperge", "Criquet a ailes reticulees",
    "Criquet aux pattes massives", "Fourmi", "Grand agrion",
    "Grillon", "Libellule a queue blanche", "Libellule tachetee",
    "Mante arc-en-ciel", "Mante papoue", "Melitee leopard",
    "Paon-du-jour", "Papillon a anneaux rouges",
    "Papillon a col rouge", "Papillon blanc", "Papillon dore",
    "Papillon sorciere blanche", "Parnassien",
    "Pieride du cresson", "Punaise Picasso", "Pyrochroa",
    "Pyrrhocore", "Sauterelle de l'oasis", "Sauterelle rose",
    "Scarabee licorne", "Vanesse violette",
]

# ============================================================================
#  LIEUX NOMMES
# ============================================================================

LOCATIONS = {
    "place_centrale":    [-538, 492],
    "village_pecheurs":  [-692, 506],
    "rue_habitants":     [-438, 513],
    "champ_fleurs":      [-649, 185],
    "montagne_baleine":  [-440, 184],
    "les_ruines":        [-184, 291],
    "montagne_thermale": [-223, 501],
    "falaise_rocheuse":  [-228, 627],
    "foret_chenes":      [-531, 805],
    "rue_arts":          [-494, 429],
    "rue_jardins":       [-510, 558],
    "quai_oriental":     [-736, 602],
    "le_quai":           [-690, 402],
    "phare":             [-780, 387],
    "tremplin":          [-691, 783],
    "ile_foret":         [-338, 933],
    "banlieue":          [-587, 406],
    "plage_violette":    [-725, 208],
    "champ_moulin":      [-600, 600],
    "ponton_est":        [-670, 450],
}

# ============================================================================
#  ANIMAUX (zones de spawn avec rayon)
# ============================================================================

ANIMALS = {
    "panda":    {"coords": [-691, 783], "radius": 60},
    "capybara": {"coords": [-184, 291], "radius": 50},
    "lapin":    {"coords": [-533, 340], "radius": 40},
    "renard":   {"coords": [-649, 185], "radius": 70},
    "loutre":   {"coords": [-737, 512], "radius": 40},
    "vison":    {"coords": [-354.3, 277.3], "radius": 10},
    "cerf":     {"coords": [-531, 805], "radius": 60},
    "lama":     {"coords": [-725, 208], "radius": 50},
}

# ============================================================================
#  MUSIQUE - Mapping notes MIDI -> touches clavier
# ============================================================================

# Layout 22 touches (3 octaves)
NOTE_MAP_22 = {
    # Octave basse (C3-B3) : z x c v b n m
    48: "z", 50: "x", 52: "c", 53: "v", 55: "b", 57: "n", 59: "m",
    # Octave moyenne (C4-B4) : a s d f g h j
    60: "a", 62: "s", 64: "d", 65: "f", 67: "g", 69: "h", 71: "j",
    # Octave haute (C5-B5) : q w e r t y u i
    72: "q", 74: "w", 76: "e", 77: "r", 79: "t", 81: "y", 83: "u", 84: "i",
}

# Layout 15 touches (2 octaves)
NOTE_MAP_15 = {
    60: "a", 62: "s", 64: "d", 65: "f", 67: "g", 69: "h", 71: "j",
    72: "q", 74: "w", 76: "e", 77: "r", 79: "t", 81: "y", 83: "u", 84: "i",
}

# Layout PIANO CHROMATIQUE (37 touches, demi-tons inclus) - source: DonElf/
# Heartopia-Midi-Player. A utiliser quand le piano est en "Mode chromatique"
# in-game. Les touches NE sont PAS les memes qu'en mode blanches : ici la rangee
# du milieu (z x c v b n m) = do re mi fa sol la si, et les DIESES sont sur
# s d g h j (octave milieu) et 2 3 5 6 7 (octave haute). Octave grave = ponctuation.
NOTE_MAP_PIANO_CHROMATIC = {
    48: ",", 49: "l", 50: ".", 51: ";", 52: "/", 53: "o", 54: "0", 55: "p",
    56: "-", 57: "[", 58: "=", 59: "]",
    60: "z", 61: "s", 62: "x", 63: "d", 64: "c", 65: "v", 66: "g", 67: "b",
    68: "h", 69: "n", 70: "j", 71: "m",
    72: "q", 73: "2", 74: "w", 75: "3", 76: "e", 77: "r", 78: "5", 79: "t",
    80: "6", 81: "y", 82: "7", 83: "u", 84: "i",
}

# Instruments Heartopia -> layout clavier utilise.
# La plupart des instruments melodiques partagent le clavier 15 touches (2 octaves) ;
# le piano a 2 modes : "blanches" (22 touches, 3 octaves naturelles) et "chromatique"
# (avec les demi-tons). Le convertisseur MIDI (auto_music) gere l'auto-transposition
# et le rapprochement des notes pour TOUS ces instruments.
INSTRUMENTS = {
    "Piano":             "22",      # mode blanches (3 octaves naturelles)
    "Piano chromatique": "chroma",  # mode chromatique in-game (demi-tons)
    "Violon":            "15",
    "Lyre":              "15",
    "Luth":              "15",
    "Guitare":           "15",
    "Contrebasse":       "15",
    "Flute":             "15",
    "Ocarina":           "15",
}

# ============================================================================
#  CUISINE - Recettes connues et ingredients
# ============================================================================

RECIPES = {
    "fish_n_chips":     {"ingredients": ["poisson", "pomme_de_terre"], "profit": 150, "level": 1},
    "confiture":        {"ingredients": ["fruit"],                     "profit": 80,  "level": 1},
    "soupe_champignon": {"ingredients": ["champignon"],               "profit": 100, "level": 2},
    "salade_fruits":    {"ingredients": ["fruit", "fruit"],           "profit": 120, "level": 3},
    "ratatouille":      {"ingredients": ["legume", "legume"],         "profit": 200, "level": 5},
    "gateau_carotte":   {"ingredients": ["carotte", "oeuf"],          "profit": 250, "level": 7},
    "pizza_fruits_mer": {"ingredients": ["poisson", "farine"],        "profit": 300, "level": 10},
}

# ============================================================================
#  ITEMS BOOST
# ============================================================================

# ============================================================================
#  ROUTES DE FARM PRE-DEFINIES
#  Calculees a partir des coordonnees Maptopia.
#  Chaque route part d'un arret de bus et passe par les clusters de ressources.
#  Format: liste d'etapes {"action": "walk"/"scan"/"turn", ...}
#  Les durees sont des estimations a affiner en jeu.
# ============================================================================

FARMING_ROUTES = {
    "foret_cepes": {
        "bus": "foret",
        "description": "Foret - Cepes, pommes, pierres, bois",
        "resources": ["cepe", "pomme", "pierre", "grand_arbre"],
        "steps": [
            # Bus Foret [-500, 798] → Cepes [-550, 790] : legrement NW
            {"action": "walk", "direction": "wa", "duration": 3.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "w",  "duration": 4.0, "run": True},
            {"action": "scan"},
            # Remonter vers les cepes nord [-480, 775]
            {"action": "walk", "direction": "wd", "duration": 3.5, "run": True},
            {"action": "scan"},
            # Revenir vers le centre de la foret
            {"action": "walk", "direction": "a",  "duration": 4.0, "run": True},
            {"action": "scan"},
            # Descendre vers les cepes sud [-640, 800]
            {"action": "walk", "direction": "sa", "duration": 5.0, "run": True},
            {"action": "scan"},
            # Remonter vers le bus
            {"action": "walk", "direction": "wd", "duration": 4.0, "run": True},
            {"action": "scan"},
        ],
    },
    "champ_fruits": {
        "bus": "champ_fleurs",
        "description": "Nord - Framboises, mousserons, oranges, pierres",
        "resources": ["framboise", "mousseron", "orange", "pierre"],
        "steps": [
            # Bus Champ Fleurs [-532, 218] → Framboises [-600, 275] : SW
            {"action": "walk", "direction": "sa", "duration": 3.5, "run": True},
            {"action": "scan"},
            # Vers mousserons [-550, 237] : NW
            {"action": "walk", "direction": "w",  "duration": 3.0, "run": True},
            {"action": "scan"},
            # Balayer vers l'est (oranges [-470, 321])
            {"action": "walk", "direction": "sd", "duration": 5.0, "run": True},
            {"action": "scan"},
            # Plus a l'est (framboises [-395, 247])
            {"action": "walk", "direction": "d",  "duration": 4.0, "run": True},
            {"action": "scan"},
            # Remonter vers le bus
            {"action": "walk", "direction": "wa", "duration": 5.0, "run": True},
            {"action": "scan"},
        ],
    },
    "pecheurs_lentins": {
        "bus": "village_pecheurs",
        "description": "Ouest - Lentins, bois",
        "resources": ["lentin", "grand_arbre"],
        "steps": [
            # Bus Village Pecheurs [-654, 479] → Lentins [-720, 470] : W
            {"action": "walk", "direction": "a",  "duration": 4.0, "run": True},
            {"action": "scan"},
            # Descendre le long de la cote [-700, 520]
            {"action": "walk", "direction": "s",  "duration": 3.5, "run": True},
            {"action": "scan"},
            # Continuer sud [-720, 555]
            {"action": "walk", "direction": "sa", "duration": 3.0, "run": True},
            {"action": "scan"},
            # Vers le quai [-710, 596]
            {"action": "walk", "direction": "s",  "duration": 3.5, "run": True},
            {"action": "scan"},
            # Remonter vers le bus
            {"action": "walk", "direction": "wd", "duration": 5.0, "run": True},
            {"action": "scan"},
        ],
    },
    "thermale_pleurotes": {
        "bus": "montagne_thermale",
        "description": "Est - Pleurotes, pierres, hot springs (regen energie)",
        "resources": ["pleurote", "pierre"],
        "steps": [
            # Bus Montagne Thermale [-222, 512] → Pleurotes [-210, 355] : N
            {"action": "walk", "direction": "w",  "duration": 5.0, "run": True},
            {"action": "scan"},
            # Vers l'est [-145, 303]
            {"action": "walk", "direction": "wd", "duration": 4.0, "run": True},
            {"action": "scan"},
            # Descendre [-175, 400]
            {"action": "walk", "direction": "sa", "duration": 3.5, "run": True},
            {"action": "scan"},
            # Continuer sud vers pleurotes [-212, 470]
            {"action": "walk", "direction": "s",  "duration": 4.0, "run": True},
            {"action": "scan"},
            # Plus au sud [-190, 548]
            {"action": "walk", "direction": "s",  "duration": 3.0, "run": True},
            {"action": "scan"},
            # Retour bus
            {"action": "walk", "direction": "w",  "duration": 3.0, "run": True},
            {"action": "scan"},
        ],
    },
    "village_pommes": {
        "bus": "banlieue_village",
        "description": "Sud - Pommes, myrtilles, bois",
        "resources": ["pomme", "myrtille", "grand_arbre"],
        "steps": [
            # Bus Banlieue Village [-519, 639] → Pommes [-430, 660] : E/SE
            {"action": "walk", "direction": "d",  "duration": 4.0, "run": True},
            {"action": "scan"},
            # Vers les pommes sud [-440, 685]
            {"action": "walk", "direction": "sd", "duration": 3.0, "run": True},
            {"action": "scan"},
            # Continuer vers [-460, 745]
            {"action": "walk", "direction": "s",  "duration": 4.0, "run": True},
            {"action": "scan"},
            # Balayer ouest [-530, 678]
            {"action": "walk", "direction": "a",  "duration": 4.0, "run": True},
            {"action": "scan"},
            # Myrtilles [-600, 644]
            {"action": "walk", "direction": "wa", "duration": 3.5, "run": True},
            {"action": "scan"},
            # Retour bus
            {"action": "walk", "direction": "d",  "duration": 4.0, "run": True},
            {"action": "scan"},
        ],
    },
    "nord_myrtilles": {
        "bus": "banlieue_nord",
        "description": "Centre-est - Myrtilles, oranges, pierres",
        "resources": ["myrtille", "orange", "pierre"],
        "steps": [
            # Bus Banlieue Nord [-373, 480] → Myrtilles [-330, 450] : NE
            {"action": "walk", "direction": "wd", "duration": 3.0, "run": True},
            {"action": "scan"},
            # Descendre vers [-340, 490]
            {"action": "walk", "direction": "s",  "duration": 3.0, "run": True},
            {"action": "scan"},
            # Continuer SE [-310, 560]
            {"action": "walk", "direction": "sd", "duration": 4.0, "run": True},
            {"action": "scan"},
            # Pierres [-285, 545]
            {"action": "walk", "direction": "d",  "duration": 3.0, "run": True},
            {"action": "scan"},
            # Remonter NW vers le bus
            {"action": "walk", "direction": "wa", "duration": 5.0, "run": True},
            {"action": "scan"},
        ],
    },
}

# ============================================================================
#  ROUTES DE PECHE
# ============================================================================

FISHING_ROUTES = {
    "lac_prairie": {
        "bus": "champ_fleurs",
        "description": "Lac de la Prairie - nord, eau douce",
        "steps": [
            {"action": "walk", "direction": "s",  "duration": 3.0, "run": True},
            {"action": "walk", "direction": "sa", "duration": 2.0, "run": True},
            # Arrivee au bord du lac, se positionner
            {"action": "turn", "angle": 90},
        ],
    },
    "riviere_aurore": {
        "bus": "banlieue_nord",
        "description": "Riviere Aurore - centre, eau douce",
        "steps": [
            {"action": "walk", "direction": "w",  "duration": 3.0, "run": True},
            {"action": "walk", "direction": "wa", "duration": 2.5, "run": True},
        ],
    },
    "lac_foret": {
        "bus": "foret",
        "description": "Lac de la Foret - sud, eau douce",
        "steps": [
            {"action": "walk", "direction": "a",  "duration": 4.0, "run": True},
            {"action": "walk", "direction": "wa", "duration": 2.0, "run": True},
        ],
    },
    "mer_calme": {
        "bus": "village_pecheurs",
        "description": "Mer Calme - ouest, poissons de mer",
        "steps": [
            {"action": "walk", "direction": "a",  "duration": 5.0, "run": True},
            {"action": "walk", "direction": "sa", "duration": 3.0, "run": True},
        ],
    },
    "lac_banlieue": {
        "bus": "banlieue_ouest",
        "description": "Lac de Banlieue - centre-ouest, eau douce",
        "steps": [
            {"action": "walk", "direction": "a",  "duration": 3.0, "run": True},
            {"action": "walk", "direction": "s",  "duration": 2.0, "run": True},
        ],
    },
    "riviere_tranquille": {
        "bus": "village_pecheurs",
        "description": "Riviere Tranquille - ouest, eau douce",
        "steps": [
            {"action": "walk", "direction": "w",  "duration": 3.5, "run": True},
            {"action": "walk", "direction": "wa", "duration": 2.5, "run": True},
        ],
    },
}

# ============================================================================
#  ROUTES INSECTES
# ============================================================================

INSECT_ROUTES = {
    "foret_insectes": {
        "bus": "foret",
        "description": "Foret des Chenes - insectes forestiers",
        "steps": [
            {"action": "walk", "direction": "w",  "duration": 4.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "d",  "duration": 3.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "w",  "duration": 3.5, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "a",  "duration": 4.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "s",  "duration": 3.0, "run": True},
            {"action": "scan"},
        ],
    },
    "champ_papillons": {
        "bus": "champ_fleurs",
        "description": "Champ de Fleurs - papillons, abeilles",
        "steps": [
            {"action": "walk", "direction": "s",  "duration": 3.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "a",  "duration": 4.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "sa", "duration": 3.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "d",  "duration": 5.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "w",  "duration": 3.0, "run": True},
            {"action": "scan"},
        ],
    },
    "thermale_insectes": {
        "bus": "montagne_thermale",
        "description": "Montagne Thermale - cigales, libellules",
        "steps": [
            {"action": "walk", "direction": "w",  "duration": 3.5, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "wd", "duration": 3.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "s",  "duration": 4.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "a",  "duration": 3.0, "run": True},
            {"action": "scan"},
        ],
    },
    "banlieue_insectes": {
        "bus": "banlieue_nord",
        "description": "Banlieue Nord - coccinelles, criquets",
        "steps": [
            {"action": "walk", "direction": "sd", "duration": 3.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "d",  "duration": 4.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "s",  "duration": 3.0, "run": True},
            {"action": "scan"},
            {"action": "walk", "direction": "wa", "duration": 5.0, "run": True},
            {"action": "scan"},
        ],
    },
}

# ============================================================================
#  HEARTODEX - Conditions de spawn par espece
#  Source: Slyreus/Faunopia (https://github.com/Slyreus/Faunopia)
#  57 especes: 14 oiseaux + 23 insectes + 20 poissons
#  Chaque espece : type, schedules[], weather[], location, details
# ============================================================================

_DEX_FILE = Path(__file__).parent / "heartodex.json"


def _load_heartodex():
    """Charge le HeartoDex depuis JSON. Retourne une structure vide si absent
    ou corrompu : ce module est importe par gui.py, donc un heartodex.json
    invalide ne doit PAS empecher toute l'application de demarrer."""
    if not _DEX_FILE.exists():
        return {"species": [], "meta": {}}
    try:
        with open(_DEX_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"[WARN] heartodex.json illisible ({type(e).__name__}) - HeartoDex desactive")
        return {"species": [], "meta": {}}
    if not isinstance(data, dict):
        return {"species": [], "meta": {}}
    return data


HEARTODEX = _load_heartodex()
# Garde de type : un JSON valide mais mal forme (species non-liste) ne doit pas
# faire planter les fonctions species_by_* a l'usage.
_species = HEARTODEX.get("species")
DEX_SPECIES = _species if isinstance(_species, list) else []
_meta = HEARTODEX.get("meta")
DEX_META = _meta if isinstance(_meta, dict) else {}


def species_by_type(type_name):
    """Retourne la liste des especes d'un type ('Oiseaux', 'Insectes', 'Poissons')."""
    return [s for s in DEX_SPECIES if s.get("type") == type_name]


def species_by_location(location):
    """Retourne les especes presentes a une location donnee."""
    return [s for s in DEX_SPECIES if s.get("location") == location]


def species_by_weather(weather):
    """Retourne les especes spawnant par cette meteo ('Soleil', 'Pluie', 'Arc-en-ciel')."""
    return [s for s in DEX_SPECIES if weather in s.get("weather", [])]


def species_by_schedule(schedule):
    """Retourne les especes actives a cette periode ('Matin', 'Apres-midi', 'Soir', 'Nuit')."""
    return [s for s in DEX_SPECIES if schedule in s.get("schedules", [])]


def species_for_conditions(weather=None, schedule=None, location=None, type_name=None):
    """
    Filtre combinable : retourne les especes qui matchent TOUTES les conditions specifiees.
    Toute condition None est ignoree.
    """
    result = DEX_SPECIES
    if type_name:
        result = [s for s in result if s.get("type") == type_name]
    if location:
        result = [s for s in result if s.get("location") == location]
    if weather:
        result = [s for s in result if weather in s.get("weather", [])]
    if schedule:
        result = [s for s in result if schedule in s.get("schedules", [])]
    return result


# ============================================================================
#  ITEMS BOOST
# ============================================================================

BOOST_ITEMS = {
    "fishing": {
        "parfum_sirene":     {"name": "Parfum de Sirene",        "level_req": 6, "effect": "Skip mini-jeu"},
        "attracteur_sirene": {"name": "Attracteur de Sirene",    "level_req": 4, "effect": "Attire 3 poissons"},
    },
    "insects": {
        "renforceur":        {"name": "Renforcateur Omniscient", "level_req": 0, "effect": "Detection amelioree"},
        "attracteur":        {"name": "Attracteur Abeilles",     "level_req": 4, "effect": "Attire insectes 1min"},
    },
    "garden": {
        "engrais":           {"name": "Engrais",                 "level_req": 0, "effect": "Qualite +1 etoile"},
        "boost_croissance":  {"name": "Boost Croissance",        "level_req": 0, "effect": "Reduit temps pousse"},
    },
}
