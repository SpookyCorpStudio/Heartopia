"""
Gestion de l'inventaire Heartopia.
Ouvrir/fermer, detecter plein, chercher items, equiper outils.
"""

import time
from pathlib import Path
from core.clicker import click, type_key
from core.game import Screen
from core.warn_once import warn_once

screen = Screen()
TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


def _folder_has_templates(folder_name):
    folder = TEMPLATES_DIR / folder_name
    return folder.exists() and any(folder.glob("*.png"))


class Inventory:
    """Gere l'inventaire du joueur."""

    def __init__(self, config, antibot=None):
        self.cfg = config
        self.antibot = antibot
        self.is_open = False
        # Seuils de matching centralises (etaient codes en dur, incoherents).
        self.threshold = config.get("inventory_threshold", 0.75)
        self.detect_threshold = config.get("inventory_detect_threshold", 0.7)

    def _delay(self, base=0.5):
        if self.antibot:
            self.antibot.sleep(base)
        else:
            time.sleep(base)

    def _click(self, x, y, **kwargs):
        if self.antibot:
            self.antibot.humanized_click(click, x, y, **kwargs)
        else:
            click(x, y, **kwargs)

    # ── Ouvrir / Fermer ─────────────────────────────────────────────────

    def _detect_open(self):
        """True/False si un template inventory/open existe, sinon None (indetermine)."""
        if not _folder_has_templates("inventory/open"):
            return None
        return screen.find_template_in_folder(
            screen.screenshot(), "inventory/open", self.detect_threshold) is not None

    def open(self):
        # Si on peut detecter l'etat reel, on s'y fie (le flag peut desync si une
        # touche est ratee). Sinon on retombe sur le flag.
        state = self._detect_open()
        if state is True:
            self.is_open = True
            return
        if state is False or not self.is_open:
            type_key(self.cfg.get("backpack_key", "b"))
            self._delay(0.8)
            self.is_open = True

    def close(self):
        state = self._detect_open()
        if state is False:
            self.is_open = False
            return
        if state is True or self.is_open:
            type_key(self.cfg.get("backpack_key", "b"))
            self._delay(0.5)
            self.is_open = False

    # ── Detection inventaire plein ──────────────────────────────────────

    def is_full(self):
        """
        Detecte si l'inventaire est plein.
        Methode 1 : template matching sur l'icone 'inventaire plein'
        Methode 2 : verifier la couleur du dernier slot
        """
        if not (_folder_has_templates("inventory/full") or _folder_has_templates("inventory/full_popup")):
            warn_once("inventory.is_full.templates",
                      "Templates inventory/full ou inventory/full_popup absents - is_full() renvoie toujours False",
                      log=lambda m: print(m))
            return False

        img = screen.screenshot()

        # Methode 1 : template
        full_indicator = screen.find_template_in_folder(
            img, "inventory/full", threshold=self.threshold
        )
        if full_indicator:
            return True

        # Methode 2 : popup 'inventaire plein'
        popup = screen.find_template_in_folder(
            img, "inventory/full_popup", threshold=self.threshold
        )
        if popup:
            # Fermer le popup
            self._close_popup(popup)
            return True

        return False

    def _close_popup(self, popup_pos=None):
        """Ferme un popup : bouton X si trouve, sinon la position du popup, sinon Echap."""
        close = screen.find_template_in_folder(
            screen.screenshot(), "ui/popup_close", self.detect_threshold
        )
        if close:
            self._click(close[0], close[1], hold=0.1)
        elif popup_pos:
            self._click(popup_pos[0], popup_pos[1], hold=0.1)
        else:
            type_key("esc")
        self._delay(0.5)

    # ── Gestion d'items ─────────────────────────────────────────────────

    def click_slot(self, slot_name):
        """Clique sur un slot pre-calibre."""
        slot = self.cfg.get(slot_name)
        if slot:
            self._click(slot["x"], slot["y"], hold=0.1)
            self._delay(0.3)
            return True
        return False

    def use_item(self, slot_name):
        """Ouvre inventaire, utilise un item (double-clic), ferme."""
        self.open()
        self.click_slot(slot_name)
        self._delay(0.3)
        self.click_slot(slot_name)  # double-clic
        self._delay(0.5)
        self.close()

    def equip_tool(self, toolbar_slot):
        """Equipe un outil de la barre rapide (1-8)."""
        type_key(str(toolbar_slot))
        self._delay(0.3)

    def find_item(self, template_name, threshold=None):
        """Cherche un item dans l'inventaire ouvert."""
        self.open()
        img = screen.screenshot()
        return screen.find_template_in_folder(
            img, f"inventory/{template_name}", threshold or self.threshold
        )

    def find_and_use_item(self, template_name, threshold=None):
        """Cherche un item et l'utilise (double-clic)."""
        result = self.find_item(template_name, threshold)
        if result:
            self._click(result[0], result[1], hold=0.1)
            self._delay(0.2)
            self._click(result[0], result[1], hold=0.1)  # double-clic
            self._delay(0.5)
            return True
        return False

    # ── Boost Items ─────────────────────────────────────────────────────

    def use_boost(self, boost_template):
        """
        Utilise un item boost depuis l'inventaire.
        boost_template = nom du template (ex: 'parfum_sirene')
        """
        was_open = self.is_open
        self.open()

        result = screen.find_template_in_folder(
            screen.screenshot(), f"inventory/{boost_template}", self.detect_threshold
        )
        if result:
            self._click(result[0], result[1], hold=0.1)
            self._delay(0.3)
            self._click(result[0], result[1], hold=0.1)
            self._delay(0.5)
            if not was_open:
                self.close()
            return True

        if not was_open:
            self.close()
        return False

    # ── Close popups ────────────────────────────────────────────────────

    def close_any_popup(self):
        """Ferme n'importe quel popup a l'ecran."""
        img = screen.screenshot()
        close = screen.find_template_in_folder(img, "ui/popup_close", self.detect_threshold)
        if close:
            self._click(close[0], close[1], hold=0.1)
            self._delay(0.5)
            return True
        return False
