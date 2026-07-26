"""
Navigation dans Heartopia.
Gere les deplacements entre zones via bus, teleportation maison,
et marche directionnelle avec scan visuel.
"""

import time
import random
from core.clicker import click, type_key
from core.game import Screen
from core.movement import walk, turn_camera, stop
from data.gamedata import BUS_STOPS, FARMING_ZONES

screen = Screen()


class Navigator:
    """Systeme de navigation entre les zones de Heartopia."""

    def __init__(self, config, antibot=None, log=print):
        self.cfg = config
        self.antibot = antibot
        self.log = log
        self.current_zone = None

    def _delay(self, base=0.5):
        if self.antibot:
            self.antibot.sleep(base)
        else:
            time.sleep(base)

    # ── Teleportation maison ────────────────────────────────────────────

    def go_home(self):
        """
        Teleporte a la maison via le menu montre.
        Necessite template: templates/navigation/home_btn.png
        """
        self.log("[NAV] Teleportation maison...")

        # Ouvrir le menu montre (touche M ou via UI)
        type_key("m")
        self._delay(1.0)

        # Chercher le bouton maison
        img = screen.screenshot()
        home = screen.find_template_in_folder(img, "navigation/home")
        if home:
            click(home[0], home[1], hold=0.1)
            self._delay(3.0)  # animation de teleportation
            self.current_zone = "home"
            self.log("[NAV] Arrive a la maison")
            return True

        # Fallback : fermer le menu et reessayer
        type_key("esc")
        self._delay(0.5)
        self.log("[NAV] Bouton maison non trouve")
        return False

    # ── Bus (Fast Travel) ───────────────────────────────────────────────

    def find_bus_stop(self):
        """Detecte un arret de bus a l'ecran."""
        img = screen.screenshot()
        return screen.find_template_in_folder(img, "navigation/bus_stop")

    def take_bus(self, destination_key):
        """
        Utilise un arret de bus pour voyager.
        destination_key = cle dans BUS_STOPS (ex: 'foret').
        """
        dest = BUS_STOPS.get(destination_key)
        if not dest:
            self.log(f"[NAV] Destination inconnue: {destination_key}")
            return False

        self.log(f"[NAV] Bus vers {dest['name']}...")

        # Approcher et interagir avec l'arret de bus
        bus = self.find_bus_stop()
        if not bus:
            self.log("[NAV] Pas d'arret de bus visible")
            return False

        click(bus[0], bus[1], hold=0.1)
        self._delay(1.5)

        # Chercher la destination dans le menu du bus
        img = screen.screenshot()
        dest_btn = screen.find_template_in_folder(
            img, f"navigation/bus_{destination_key}"
        )
        if dest_btn:
            click(dest_btn[0], dest_btn[1], hold=0.1)
            self._delay(3.0)  # animation de voyage
            self.current_zone = destination_key
            self.log(f"[NAV] Arrive a {dest['name']}")
            return True

        # Fallback : fermer le menu
        type_key("esc")
        self._delay(0.5)
        self.log(f"[NAV] Destination {dest['name']} non trouvee dans le menu")
        return False

    # ── Marche exploratoire ─────────────────────────────────────────────

    def explore_area(self, duration=30, run=True):
        """
        Explore une zone en marchant dans des directions aleatoires.
        Retourne quand la duree est ecoulee.
        """
        start = time.time()
        directions = ["w", "a", "s", "d", "wa", "wd", "sa", "sd"]

        while time.time() - start < duration:
            d = random.choice(directions)
            t = random.uniform(1.0, 4.0)
            walk(d, duration=t, run=run)
            self._delay(0.3)

            # Tourner la camera de temps en temps
            if random.random() < 0.3:
                turn_camera(random.randint(-100, 100))
                self._delay(0.3)

    def walk_pattern(self, steps, running_check=None):
        """
        Execute une sequence de deplacement.
        steps = [
            {"direction": "w", "duration": 3.0, "run": True},
            {"direction": "d", "duration": 2.0, "run": False},
            ...
        ]
        """
        for step in steps:
            if running_check and not running_check():
                stop()
                return False

            d = step.get("direction", "w")
            t = step.get("duration", 1.0)
            r = step.get("run", True)

            # Varier la duree pour l'anti-bot
            if self.antibot:
                t = self.antibot.vary(t, 0.15)

            walk(d, duration=t, run=r,
                 should_stop=(lambda: not running_check()) if running_check else None)
            self._delay(0.2)

        return True

    # ── Scan visuel de la zone ──────────────────────────────────────────

    def scan_360(self, template_folder, threshold=0.7):
        """
        Tourne la camera 360 degres en cherchant un template.
        Retourne la premiere detection (x, y, conf) ou None.
        """
        rotations = 6  # 6 x 60 degres = 360
        for _ in range(rotations):
            img = screen.screenshot()
            result = screen.find_template_in_folder(img, template_folder, threshold)
            if result:
                return result
            turn_camera(150)  # ~60 degres
            self._delay(0.5)
        return None

    def scan_for_any_resource(self, threshold=0.7):
        """Scanne pour n'importe quel type de ressource visible."""
        folders = [
            "resources/tree", "resources/rock", "resources/berry",
            "resources/mushroom", "resources/ore",
        ]
        img = screen.screenshot()
        for folder in folders:
            result = screen.find_template_in_folder(img, folder, threshold)
            if result:
                return result[0], result[1], folder.split("/")[-1]
        return None

    # ── Navigation haut niveau ──────────────────────────────────────────

    def go_to_zone(self, zone_key):
        """
        Se rend dans une zone de farm via le bus le plus proche.
        zone_key = cle dans FARMING_ZONES.
        """
        zone = FARMING_ZONES.get(zone_key)
        if not zone:
            self.log(f"[NAV] Zone inconnue: {zone_key}")
            return False

        if self.current_zone == zone_key:
            self.log(f"[NAV] Deja dans la zone {zone_key}")
            return True

        bus_key = zone["bus"]
        self.log(f"[NAV] Direction {zone['description']}...")

        # Aller au bus stop. Ne marquer la zone comme atteinte QUE si le bus
        # reussit : sinon current_zone reste faux et empoisonne la nav suivante.
        if self.current_zone != bus_key:
            if not self.take_bus(bus_key):
                self.log("[NAV] Echec du bus - zone non atteinte")
                return False

        self.current_zone = zone_key
        return True

    def return_and_deposit(self, warehouse):
        """Va a la maison, depose dans l'entrepot, et revient. Retourne True si OK."""
        prev_zone = self.current_zone
        if not self.go_home():
            self.log("[NAV] Retour maison impossible - depot annule")
            return False
        self._delay(1.0)

        warehouse.deposit_all()

        # Revenir a la zone precedente. Ne marquer current_zone QUE si le bus
        # reussit (sinon on croit etre en zone de farm alors qu'on est reste a
        # la maison -> le bot farme dans le vide).
        if prev_zone and prev_zone != "home":
            zone = FARMING_ZONES.get(prev_zone)
            if zone:
                if self.take_bus(zone["bus"]):
                    self.current_zone = prev_zone
                else:
                    self.log("[NAV] Retour en zone echoue apres depot")
        return True
