"""
Calibration des positions UI de Heartopia.
Sauvegarde dans config.json pour ne pas recalibrer a chaque fois.
"""

import os
import json
import time
from pathlib import Path

try:
    import keyboard
except ImportError:
    import sys
    sys.exit("[!] pip install keyboard")

from core.clicker import mouse_pos

CONFIG_FILE = Path(__file__).parent.parent / "config.json"


def save_config(data):
    """Sauvegarde atomique : ecrit dans un fichier temporaire puis remplace.
    Evite une config.json tronquee/corrompue si le process est tue pendant
    l'ecriture (ce qui ferait perdre TOUTE la calibration au prochain demarrage)."""
    tmp = CONFIG_FILE.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, CONFIG_FILE)
    print(f"  [OK] Config sauvegardee : {CONFIG_FILE}")


def load_config():
    if not CONFIG_FILE.exists():
        return {}
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def f5_capture(msg):
    """Attend F5 et capture la position de la souris."""
    print(f"\n  -> {msg}")
    print("     Placez la souris puis appuyez sur F5")
    keyboard.wait("f5")
    x, y = mouse_pos()
    print(f"     OK : ({x}, {y})")
    time.sleep(0.3)
    return x, y


def calibrate_all():
    """Calibration complete interactive."""
    print("\n  ==========================================")
    print("  CALIBRATION HEARTOPIA AUTO-FARM")
    print("  ==========================================")
    print("\n  Ouvrez Heartopia. Vous utiliserez F5 pour capturer les positions.\n")
    input("  Appuyez Entree quand c'est pret...")

    cfg = load_config()

    # --- Barre d'energie ---
    print("\n  === BARRE D'ENERGIE ===")
    print("  La barre d'energie/stamina en haut de l'ecran.")
    e1x, e1y = f5_capture("Coin GAUCHE de la barre d'energie (debut)")
    e2x, e2y = f5_capture("Coin DROITE de la barre d'energie (fin)")
    cfg["energy_bar"] = {"x": min(e1x, e2x), "y": e1y,
                         "w": max(1, abs(e2x - e1x)), "h": max(10, abs(e2y - e1y))}

    # --- Inventaire ---
    print("\n  === INVENTAIRE ===")
    print("  Ouvrez votre inventaire (touche B)")
    input("  Appuyez Entree quand l'inventaire est ouvert...")

    fx, fy = f5_capture("Position d'un ALIMENT dans l'inventaire (pour manger)")
    cfg["food_slot"] = {"x": fx, "y": fy}

    rx, ry = f5_capture("Position d'un REPAIR KIT dans l'inventaire")
    cfg["repair_slot"] = {"x": rx, "y": ry}

    print("\n  Fermez l'inventaire.")
    input("  Appuyez Entree quand c'est fait...")

    # --- Outil equipe ---
    print("\n  === DURABILITE OUTIL ===")
    print("  Equipez un outil (pioche, canne, filet).")
    print("  Il devrait y avoir une barre de durabilite quelque part.")
    has_bar = input("  Voyez-vous une barre de durabilite ? (o/N) : ").strip().lower()
    if has_bar in ("o", "oui", "y"):
        d1x, d1y = f5_capture("Coin GAUCHE de la barre de durabilite")
        d2x, d2y = f5_capture("Coin DROITE de la barre de durabilite")
        cfg["tool_durability"] = {"x": min(d1x, d2x), "y": d1y,
                                  "w": max(1, abs(d2x - d1x)), "h": max(5, abs(d2y - d1y))}

    # --- Peche ---
    print("\n  === PECHE (optionnel) ===")
    do_fish = input("  Calibrer la peche ? (o/N) : ").strip().lower()
    if do_fish in ("o", "oui", "y"):
        print("  Allez au bord de l'eau avec la canne equipee.")
        print("  Lancez la ligne et attendez qu'un poisson morde.")
        lx, ly = f5_capture("Position de la LIGNE de peche (ou la couleur change)")
        cfg["fishing"] = {
            "line_x": lx, "line_y": ly,
            "line_check_w": 20, "line_check_h": 20,
        }

    # --- General ---
    cfg["backpack_key"] = "b"
    cfg["energy_threshold"] = 0.2

    save_config(cfg)
    print("\n  [OK] Calibration terminee !")
    return cfg
