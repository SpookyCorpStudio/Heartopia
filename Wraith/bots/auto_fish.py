"""
AutoFish - Peche automatique complete.
Mini-jeu tension de ligne (blanc/jaune/rouge).
Items boost : Parfum de Sirene (skip mini-jeu), Attracteur (attire poissons).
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
from core.warn_once import warn_once
from data.gamedata import FISHING_ROUTES
from bots.base import BaseBot

screen = Screen()


class AutoFish(BaseBot):
    """Bot de peche automatique avec boosts et depot."""

    NAME = "AutoFish"
    DESCRIPTION = "Peche automatique avec gestion tension + boosts"
    LOG_PREFIX = "PECHE"

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.survival = Survival(config, log=self._log)
        self.inventory = Inventory(config, self.antibot)
        self.navigator = Navigator(config, self.antibot, self._log)
        self.warehouse = Warehouse(config, self.antibot, self._log)
        self.stats = {"caught": 0, "breaks": 0, "casts": 0, "boosts_used": 0}
        self.use_boosts = True
        self.fish_threshold = config.get("fish_threshold", 0.7)
        self.current_spot = None

    # ── Detection couleur ligne ─────────────────────────────────────────

    def _get_line_color(self):
        fish_cfg = self.cfg.get("fishing", {})
        lx = fish_cfg.get("line_x", 0)
        ly = fish_cfg.get("line_y", 0)
        w = fish_cfg.get("line_check_w", 20)
        h = fish_cfg.get("line_check_h", 20)
        if lx == 0:
            warn_once("fish.line_x",
                      "fishing.line_x non calibre - le mini-jeu de tension ne se lancera "
                      "pas (calibre 'Position ligne'). La peche tournera a vide.",
                      self._log)
            return None
        return screen.get_region_dominant_color(lx - w // 2, ly - h // 2, w, h)

    def _line_calibrated(self):
        return self.cfg.get("fishing", {}).get("line_x", 0) != 0

    def _classify_line(self, color):
        if color is None:
            return "unknown"
        r, g, b = color
        if r > 180 and g < 100 and b < 100:
            return "red"
        if r > 180 and g > 150 and b < 100:
            return "yellow"
        if r > 170 and g > 170 and b > 170:
            return "white"
        return "unknown"

    # ── Boost items ─────────────────────────────────────────────────────

    def _use_boost(self, boost_name):
        """Utilise un boost de peche depuis l'inventaire."""
        if not self.use_boosts:
            return False
        used = self.inventory.use_boost(boost_name)
        if used:
            self.stats["boosts_used"] += 1
            self.log(f"Boost {boost_name} utilise")
        return used

    def _try_use_attracteur(self):
        """Essaie d'utiliser l'attracteur de sirene."""
        return self._use_boost("attracteur_sirene")

    def _try_use_parfum(self):
        """Essaie d'utiliser le parfum de sirene (skip mini-jeu)."""
        return self._use_boost("parfum_sirene")

    # ── Actions de peche ────────────────────────────────────────────────

    def _cast_line(self):
        """Lance la ligne."""
        self.log("Lancer...")
        cx = self.cfg.get("fishing", {}).get("cast_x", 960)
        cy = self.cfg.get("fishing", {}).get("cast_y", 540)
        jx, jy = self.antibot.jitter(cx, cy)
        click(jx, jy, hold=0.1)
        self.stats["casts"] += 1
        self.antibot.sleep(2.0, 0.5)

    def _wait_for_bite(self, timeout=30):
        """Attend qu'un poisson morde."""
        self.log("Attente touche...")
        start = time.time()
        while self.running and time.time() - start < timeout:
            self.wait_while_paused()
            img = screen.screenshot()
            bite = screen.find_template_in_folder(img, "fishing/bite", self.fish_threshold)
            if bite:
                self.antibot.reaction_delay()
                return True
            time.sleep(0.2)
        return False

    def _reel_fish(self):
        """Mini-jeu de moulinage avec gestion tension."""
        # Sans calibration de la ligne, le moulinage tournerait 30s a vide en
        # capturant l'ecran en boucle : on sort tout de suite.
        if not self._line_calibrated():
            self._get_line_color()  # declenche le warn_once explicatif
            return False

        self.log("Poisson ! Moulinage...")
        reeling = False
        start = time.time()

        try:
            while self.running and time.time() - start < 30:
                self.wait_while_paused()
                if not self.running:
                    break
                color = self._get_line_color()
                state = self._classify_line(color)

                if state == "red":
                    if reeling:
                        mouse_up()
                        reeling = False
                    self.antibot.sleep(0.12, 0.04)

                elif state == "yellow":
                    if reeling:
                        mouse_up()
                        reeling = False
                    self.antibot.sleep(0.25, 0.08)

                elif state == "white":
                    if not reeling:
                        mouse_down()
                        reeling = True
                    self.antibot.sleep(0.08, 0.03)

                else:
                    if reeling:
                        mouse_up()
                        reeling = False

                    # Verifier si poisson attrape
                    img = screen.screenshot()
                    caught = screen.find_template_in_folder(img, "fishing/caught", self.fish_threshold)
                    if caught:
                        self.stats["caught"] += 1
                        self.log(f"Attrape ! (total: {self.stats['caught']})")
                        # Fermer le popup
                        self.inventory.close_any_popup()
                        return True

                    self.antibot.sleep(0.15, 0.05)
        finally:
            # Garantit que le clic gauche est relache, quoi qu'il arrive
            # (Stop pendant le moulinage, exception de capture...).
            if reeling:
                mouse_up()

        self.stats["breaks"] += 1
        self.log("Ligne cassee ou timeout")
        return False

    # ── Inventaire ──────────────────────────────────────────────────────

    def _check_inventory(self):
        if self.inventory.is_full():
            self.log("Inventaire plein, depot entrepot...")
            self.navigator.return_and_deposit(self.warehouse)
            self.antibot.long_delay()
            return True
        return False

    # ── Navigation vers spot de peche ───────────────────────────────────

    def _go_to_fishing_spot(self, route_key):
        """Navigue vers un spot de peche via les routes pre-definies."""
        route = FISHING_ROUTES.get(route_key)
        if not route:
            return False

        self.log(f"Direction: {route['description']}")
        self.navigator.take_bus(route["bus"])
        self.antibot.long_delay()

        # Suivre les etapes jusqu'au spot
        steps = self.antibot.vary_route(route["steps"])
        for step in steps:
            if not self.running:
                return False
            action = step.get("action")
            if action == "walk":
                walk(step.get("direction", "w"), step.get("duration", 1.0),
                     step.get("run", True), should_stop=lambda: not self.running)
                self.antibot.sleep(0.2)
            elif action == "turn":
                turn_camera(step.get("angle", 90))
                self.antibot.sleep(0.3)

        self.current_spot = route_key
        self.log(f"Arrive au spot: {route['description']}")
        return True

    # ── Boucle principale ───────────────────────────────────────────────

    def _run(self):
        self.antibot.reset_session()
        self.log("Demarrage peche automatique")
        self.log("Equipez la canne a peche")

        # Rotation des spots
        spot_keys = list(FISHING_ROUTES.keys())
        random.shuffle(spot_keys)
        spot_idx = 0
        casts_this_spot = 0
        self.current_spot = None

        # Aller au premier spot
        self._go_to_fishing_spot(spot_keys[0])
        self._try_use_attracteur()

        while self.running:
            check = self.guard()
            if check == "stop":
                break
            if check == "break":
                continue

            if self.survival.check_and_handle():
                self.antibot.action_delay()
                continue

            if self._check_inventory():
                # Apres depot, retourner au spot
                self._go_to_fishing_spot(spot_keys[spot_idx % len(spot_keys)])
                continue

            # Lancer la ligne
            self._cast_line()
            casts_this_spot += 1

            # Attendre la touche
            if self._wait_for_bite(timeout=self.antibot.vary_int(30)):
                self._reel_fish()
                self.antibot.sleep(1.5, 0.5)
            else:
                self.log("Pas de touche, relance...")
                self.antibot.sleep(0.8, 0.3)

            # Re-utiliser boost periodiquement
            if self.stats["casts"] % random.randint(15, 25) == 0:
                self._try_use_attracteur()

            # Changer de spot tous les 15-25 lancers
            if casts_this_spot >= random.randint(15, 25):
                spot_idx += 1
                casts_this_spot = 0
                self.log("Changement de spot...")
                self._go_to_fishing_spot(spot_keys[spot_idx % len(spot_keys)])
                self._try_use_attracteur()

        self.log(f"Arrete. Stats: {self.stats}")
