"""
AutoInsect - Capture d'insectes automatique.
Deux modes : Quick Cast (clic) et Stealth (maintenir pour charger bulle).
Items boost : Renforcateur Omniscient, Attracteur Abeilles Gonflable.
Depot entrepot quand inventaire plein.
"""

import time
import random
from core.clicker import click, mouse_down, mouse_up
from core.game import Screen
from core.survival import Survival
from core.inventory import Inventory
from core.navigation import Navigator
from core.warehouse import Warehouse
from core.movement import walk, turn_camera
from data.gamedata import INSECT_ROUTES
from bots.base import BaseBot

screen = Screen()


class AutoInsect(BaseBot):
    """Bot de capture d'insectes avec boosts et depot."""

    NAME = "AutoInsect"
    DESCRIPTION = "Capture automatique d'insectes avec boosts"
    LOG_PREFIX = "INSECTE"

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.survival = Survival(config, log=self._log)
        self.inventory = Inventory(config, self.antibot)
        self.navigator = Navigator(config, self.antibot, self._log)
        self.warehouse = Warehouse(config, self.antibot, self._log)
        self.stats = {"caught": 0, "missed": 0, "attempts": 0, "boosts_used": 0}
        self.use_boosts = True
        self.insect_threshold = config.get("insect_threshold", 0.65)
        self.caught_threshold = config.get("insect_caught_threshold", 0.7)
        self.current_zone = None

    # ── Detection ───────────────────────────────────────────────────────

    def _find_insect(self):
        """Detecte un insecte a l'ecran."""
        img = screen.screenshot()
        result = screen.find_template_in_folder(img, "insects/bug", threshold=self.insect_threshold)
        if result:
            return result[0], result[1]
        return None

    def _check_caught(self):
        """Verifie si un insecte a ete capture."""
        img = screen.screenshot()
        return screen.find_template_in_folder(img, "insects/caught", self.caught_threshold) is not None

    # ── Boosts ──────────────────────────────────────────────────────────

    def _use_attracteur(self):
        if not self.use_boosts:
            return False
        used = self.inventory.use_boost("attracteur_abeilles")
        if used:
            self.stats["boosts_used"] += 1
            self.log("Attracteur abeilles place")
        return used

    def _use_renforceur(self):
        if not self.use_boosts:
            return False
        used = self.inventory.use_boost("renforceur_omniscient")
        if used:
            self.stats["boosts_used"] += 1
            self.log("Renforceur omniscient active")
        return used

    # ── Capture ─────────────────────────────────────────────────────────

    def _stealth_catch(self, x, y):
        """Capture furtive : maintenir clic pour charger la bulle."""
        self.log(f"Approche furtive ({x},{y})...")
        jx, jy = self.antibot.jitter(x, y)

        # Maintenir pour charger la bulle. try/finally : le clic est TOUJOURS
        # relache, meme si Stop est demande pendant la charge.
        charge_time = random.uniform(1.8, 2.5)
        mouse_down(jx, jy)
        try:
            self.interruptible_sleep(charge_time)
        finally:
            mouse_up()
        self.stats["attempts"] += 1
        self.antibot.sleep(0.8, 0.2)

    def _quick_catch(self, x, y):
        """Capture rapide : clic simple."""
        jx, jy = self.antibot.jitter(x, y)
        click(jx, jy, hold=0.1)
        self.stats["attempts"] += 1
        self.antibot.sleep(0.8, 0.2)

    def _catch_insect(self, x, y):
        """Decide du mode de capture et execute."""
        # Stealth pour les insectes eloignes ou rares (70% du temps)
        if random.random() < 0.7:
            self._stealth_catch(x, y)
        else:
            self._quick_catch(x, y)

        # Verifier le resultat
        self.antibot.sleep(0.5, 0.2)
        if self._check_caught():
            self.stats["caught"] += 1
            self.log(f"Capture ! (total: {self.stats['caught']})")
            self.inventory.close_any_popup()
            return True
        else:
            self.stats["missed"] += 1
            self.log("Rate...")
            return False

    # ── Navigation vers zone d'insectes ────────────────────────────────

    def _go_to_insect_zone(self, route_key):
        """Navigue vers une zone d'insectes."""
        route = INSECT_ROUTES.get(route_key)
        if not route:
            return False

        self.log(f"Direction: {route['description']}")
        self.navigator.take_bus(route["bus"])
        self.antibot.long_delay()
        self.current_zone = route_key
        return True

    def _follow_route(self, route_key):
        """Suit une route d'insectes avec scan a chaque etape."""
        route = INSECT_ROUTES.get(route_key)
        if not route:
            return

        steps = self.antibot.vary_route(route["steps"])
        for step in steps:
            if not self.running:
                break

            self.wait_while_paused()
            if not self.running:
                break

            action = step.get("action")

            if action == "walk":
                walk(step.get("direction", "w"), step.get("duration", 1.0),
                     step.get("run", True), should_stop=lambda: not self.running)
                self.antibot.sleep(0.2)

            elif action == "scan":
                # Chercher et capturer, PUIS tourner a chaque iteration : on
                # balaye 360° et on ne recapture pas le meme spot en boucle.
                for _ in range(6):
                    if not self.running:
                        break
                    self.wait_while_paused()
                    insect = self._find_insect()
                    if insect:
                        self._catch_insect(insect[0], insect[1])
                        self.antibot.action_delay()
                    turn_camera(random.randint(80, 150))
                    self.antibot.sleep(0.4)

                # Verifier survie + inventaire pendant les longues routes
                if self.survival.check_and_handle():
                    self.antibot.action_delay()

                if self.inventory.is_full():
                    self.log("Inventaire plein, depot...")
                    self.navigator.return_and_deposit(self.warehouse)
                    self.antibot.long_delay()
                    self._go_to_insect_zone(route_key)

    # ── Boucle principale ───────────────────────────────────────────────

    def _run(self):
        self.antibot.reset_session()
        self.log("Demarrage capture d'insectes")
        self.log("Equipez le filet a bulles")

        # Rotation des zones
        zone_keys = list(INSECT_ROUTES.keys())
        random.shuffle(zone_keys)
        zone_idx = 0
        self.current_zone = None

        # Aller a la premiere zone
        self._go_to_insect_zone(zone_keys[0])
        self._use_renforceur()
        self._use_attracteur()

        while self.running:
            check = self.guard()
            if check == "stop":
                break
            if check == "break":
                continue

            if self.survival.check_and_handle():
                self.antibot.action_delay()
                continue

            # Suivre la route de la zone actuelle
            self._follow_route(zone_keys[zone_idx % len(zone_keys)])

            # Passer a la zone suivante
            zone_idx += 1
            self.log("Changement de zone...")
            self._go_to_insect_zone(zone_keys[zone_idx % len(zone_keys)])
            self._use_attracteur()

            # Re-utiliser renforceur periodiquement
            if zone_idx % 3 == 0:
                self._use_renforceur()

        self.log(f"Arrete. Stats: {self.stats}")
