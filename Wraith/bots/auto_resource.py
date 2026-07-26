"""
AutoResource - Farm automatique de toutes les ressources.
Suit des routes pre-definies basees sur les coordonnees Maptopia.
A chaque etape : scan visuel + recolte + deplacement.
Depot entrepot quand inventaire plein.
"""

import random
from core.clicker import click
from core.game import Screen
from core.survival import Survival
from core.inventory import Inventory
from core.navigation import Navigator
from core.warehouse import Warehouse
from core.movement import walk, turn_camera
from data.gamedata import FARMING_ROUTES
from bots.base import BaseBot

screen = Screen()


class AutoResource(BaseBot):
    """Bot de farm de ressources avec routes pre-definies."""

    NAME = "AutoResource"
    DESCRIPTION = "Farm toutes les ressources (routes automatiques)"
    LOG_PREFIX = "RESOURCE"

    RESOURCE_TEMPLATES = [
        ("resources/tree",     "bois",       5),
        ("resources/rock",     "pierre",     5),
        ("resources/ore",      "minerai",    5),
        ("resources/berry",    "fruit",      1),
        ("resources/mushroom", "champignon", 1),
    ]

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.survival = Survival(config, log=self._log)
        self.inventory = Inventory(config, self.antibot)
        self.navigator = Navigator(config, self.antibot, self._log)
        self.warehouse = Warehouse(config, self.antibot, self._log)
        self.resource_threshold = config.get("resource_threshold", 0.7)
        # Les cles correspondent aux 'rtype' de RESOURCE_TEMPLATES (FR) pour que
        # self.stats[rtype] increment les bons compteurs (et pas des cles fantomes).
        self.stats = {
            "bois": 0, "pierre": 0, "minerai": 0, "fruit": 0,
            "champignon": 0, "deposits": 0, "routes_done": 0,
        }

    # ── Detection & Recolte ─────────────────────────────────────────────

    def _find_resource(self):
        """Cherche n'importe quelle ressource visible."""
        img = screen.screenshot()
        for folder, rtype, hits in self.RESOURCE_TEMPLATES:
            result = screen.find_template_in_folder(img, folder, threshold=self.resource_threshold)
            if result:
                return result[0], result[1], rtype, hits
        return None

    def _harvest(self, x, y, rtype, hits):
        """Recolte une ressource trouvee."""
        self.log(f"{rtype} ({x},{y})")

        if hits > 1:
            for i in range(hits):
                if not self.running:
                    break
                jx, jy = self.antibot.jitter(x, y)
                click(jx, jy, hold=0.08)
                self.antibot.sleep(0.5, 0.15)
        else:
            jx, jy = self.antibot.jitter(x, y)
            click(jx, jy, hold=0.1)
            self.antibot.sleep(0.6, 0.2)

        self.stats[rtype] = self.stats.get(rtype, 0) + 1

    # ── Scan & Farm (a chaque arret de la route) ────────────────────────

    def _scan_and_farm(self):
        """
        Scan 360° et recolte tout ce qui est visible.
        Appele a chaque point d'arret de la route.
        """
        total_found = 0
        rotations = 4  # 4 x 90° = 360°

        for _ in range(rotations):
            if not self.running:
                break

            # Chercher plusieurs ressources sans tourner
            attempts = 0
            while self.running and attempts < 8:
                self.wait_while_paused()
                if not self.running:
                    break
                resource = self._find_resource()
                if resource:
                    x, y, rtype, hits = resource
                    self._harvest(x, y, rtype, hits)
                    total_found += 1
                    self.antibot.action_delay()

                    # Verifier inventaire apres chaque recolte
                    if self.inventory.is_full():
                        return total_found
                else:
                    break
                attempts += 1

            # Tourner la camera pour voir plus
            turn_camera(random.randint(120, 180))
            self.antibot.sleep(0.4, 0.1)

        if total_found > 0:
            self.log(f"  {total_found} ressource(s) recoltee(s)")

        return total_found

    # ── Execution d'une route ───────────────────────────────────────────

    def _run_route(self, route_key):
        """Execute une route de farm complete."""
        route = FARMING_ROUTES.get(route_key)
        if not route:
            self.log(f"Route inconnue: {route_key}")
            return

        self.log(f"Route: {route['description']}")

        # Aller au bus de depart
        bus_key = route["bus"]
        self.navigator.take_bus(bus_key)
        self.antibot.long_delay()

        # Varier les etapes pour l'anti-bot
        steps = self.antibot.vary_route(route["steps"])

        for step in steps:
            if not self.running:
                break

            check = self.guard()
            if check == "stop":
                return
            if check == "break":
                continue

            # Survie
            if self.survival.check_and_handle():
                self.antibot.action_delay()

            action = step.get("action", "walk")

            if action == "walk":
                direction = step.get("direction", "w")
                duration = step.get("duration", 2.0)
                run = step.get("run", True)
                walk(direction, duration=duration, run=run,
                     should_stop=lambda: not self.running)
                self.antibot.sleep(0.2, 0.05)

            elif action == "scan":
                self._scan_and_farm()

                # Inventaire plein ? Depot et retour
                if self.inventory.is_full():
                    self.log("Inventaire plein, depot...")
                    self.navigator.return_and_deposit(self.warehouse)
                    self.stats["deposits"] += 1
                    # Reprendre la route au bus
                    if self.running:
                        self.navigator.take_bus(bus_key)
                        self.antibot.long_delay()

            elif action == "turn":
                angle = step.get("angle", 90)
                turn_camera(angle)
                self.antibot.sleep(0.3, 0.1)

        self.stats["routes_done"] += 1

    # ── Boucle principale ───────────────────────────────────────────────

    def _run(self):
        self.antibot.reset_session()
        self.log("Demarrage du farm de ressources")

        # Rotation des routes
        route_keys = list(FARMING_ROUTES.keys())
        random.shuffle(route_keys)

        route_idx = 0
        while self.running:
            self.wait_while_paused()
            if not self.running:
                break
            # Choisir la prochaine route
            route_key = route_keys[route_idx % len(route_keys)]
            route_idx += 1

            self._run_route(route_key)

            if not self.running:
                break

            self.log(f"Route terminee. Stats: {self.stats}")
            self.antibot.long_delay()

            # Verifier session
            if self.antibot.session_expired():
                self.log(f"Session max atteinte ({self.antibot.session_elapsed_str()})")
                break

        self.log(f"Arrete. Stats: {self.stats}")
