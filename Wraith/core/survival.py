"""
Gestion de survie automatique pour Heartopia.
- Detection energie basse -> manger
- Detection outil use -> reparer
Partage entre tous les bots.
"""

import time
from core.clicker import click, type_key
from core.game import Screen
from core.warn_once import warn_once

screen = Screen()


class Survival:
    """Gere la survie du personnage (energie + outils)."""

    def __init__(self, config, log=None):
        self.cfg = config
        self.log = log or (lambda msg: None)
        self.last_eat_time = 0
        self.last_repair_time = 0
        # Cooldowns et seuils configurables (etaient codes en dur).
        self.eat_cooldown = config.get("eat_cooldown", 30)
        self.repair_cooldown = config.get("repair_cooldown", 120)
        self.tool_threshold = config.get("tool_threshold", 0.15)
        # Saturation min pour considerer un pixel "rempli" (colore vs gris/vide).
        self.bar_saturation = config.get("bar_saturation_threshold", 30)

    def _bar_fill_ratio(self, bar):
        """Ratio de remplissage CONTIGU depuis la gauche (0.0-1.0).

        Robuste : on compte la longueur du segment colore continu a partir du
        bord gauche, et on s'arrete au premier pixel "vide" (gris/sombre). Un
        pixel colore isole a droite (bordure, icone, reflet) ne fait donc plus
        croire que la barre est pleine. En cas d'erreur de capture -> 1.0 (on ne
        declenche rien plutot que de manger/reparer en boucle).
        """
        try:
            img = screen.screenshot(region=(bar["x"], bar["y"], bar["w"], bar["h"]))
        except Exception:
            return 1.0

        h, w = img.shape[:2]
        mid_y = h // 2
        filled = 0
        for x in range(w):
            b, g, r = (int(v) for v in img[mid_y, x])
            if max(r, g, b) - min(r, g, b) > self.bar_saturation:
                filled = x + 1
            else:
                break
        return filled / max(1, w)

    def check_energy(self):
        """Retourne un ratio d'energie (0.0 = vide, 1.0 = plein)."""
        bar = self.cfg.get("energy_bar")
        if not bar:
            warn_once("survival.energy_bar",
                      "energy_bar non calibree (config.json) - check_energy renvoie toujours 1.0",
                      self.log)
            return 1.0
        return self._bar_fill_ratio(bar)

    def need_eat(self):
        if time.time() - self.last_eat_time < self.eat_cooldown:
            return False
        threshold = self.cfg.get("energy_threshold", 0.2)
        return self.check_energy() < threshold

    def eat(self):
        """Ouvre l'inventaire et mange."""
        self.log("  [SURVIE] Energie basse, on mange...")

        type_key(self.cfg.get("backpack_key", "b"))
        time.sleep(0.8)

        food = self.cfg.get("food_slot")
        if food:
            click(food["x"], food["y"])
            time.sleep(0.5)
            click(food["x"], food["y"])
            time.sleep(0.5)
        else:
            warn_once("survival.food_slot",
                      "food_slot non calibre - eat() ouvre l'inventaire mais ne mange rien",
                      self.log)

        type_key(self.cfg.get("backpack_key", "b"))
        time.sleep(0.5)

        self.last_eat_time = time.time()
        self.log("  [SURVIE] Nourriture consommee")

    def check_tool_durability(self):
        """Retourne un ratio de durabilite (0.0 = casse, 1.0 = neuf)."""
        bar = self.cfg.get("tool_durability")
        if not bar:
            warn_once("survival.tool_durability",
                      "tool_durability non calibree (config.json) - check_tool_durability renvoie toujours 1.0",
                      self.log)
            return 1.0
        return self._bar_fill_ratio(bar)

    def need_repair(self):
        if time.time() - self.last_repair_time < self.repair_cooldown:
            return False
        return self.check_tool_durability() < self.tool_threshold

    def repair_tool(self):
        """Ouvre l'inventaire et repare l'outil."""
        self.log("  [SURVIE] Outil use, on repare...")

        type_key(self.cfg.get("backpack_key", "b"))
        time.sleep(0.8)

        repair = self.cfg.get("repair_slot")
        if repair:
            click(repair["x"], repair["y"])
            time.sleep(0.5)
            click(repair["x"], repair["y"])
            time.sleep(0.5)
        else:
            warn_once("survival.repair_slot",
                      "repair_slot non calibre - repair_tool() ouvre l'inventaire mais ne repare rien",
                      self.log)

        type_key(self.cfg.get("backpack_key", "b"))
        time.sleep(0.5)

        self.last_repair_time = time.time()
        self.log("  [SURVIE] Outil repare")

    def check_and_handle(self):
        """Verifie et agit si necessaire. Retourne True si action effectuee."""
        acted = False
        if self.need_eat():
            self.eat()
            acted = True
        if self.need_repair():
            self.repair_tool()
            acted = True
        return acted
