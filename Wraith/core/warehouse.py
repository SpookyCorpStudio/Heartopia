"""
Gestion de l'entrepot (warehouse) de Heartopia.
Accessible uniquement depuis la maison.
Capacite par defaut : 350 slots.
"""

import time
from pathlib import Path
from core.clicker import click, type_key
from core.game import Screen
from core.warn_once import warn_once

screen = Screen()
TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


class Warehouse:
    """Gere le depot d'items dans l'entrepot de la maison."""

    def __init__(self, config, antibot=None, log=print):
        self.cfg = config
        self.antibot = antibot
        self.log = log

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

    def open_inventory(self):
        """Ouvre l'inventaire."""
        type_key(self.cfg.get("backpack_key", "b"))
        self._delay(0.8)

    def close_inventory(self):
        """Ferme l'inventaire."""
        type_key(self.cfg.get("backpack_key", "b"))
        self._delay(0.5)

    def find_store_button(self):
        """Detecte le bouton 'Stocker' dans l'inventaire."""
        store_folder = TEMPLATES_DIR / "warehouse" / "store"
        if not (store_folder.exists() and any(store_folder.glob("*.png"))):
            warn_once("warehouse.store.template",
                      "Template warehouse/store absent - le depot d'items est desactive",
                      self.log)
            return None
        img = screen.screenshot()
        return screen.find_template_in_folder(img, "warehouse/store", threshold=0.75)

    def find_warehouse_open(self):
        """Detecte si l'interface entrepot est ouverte."""
        img = screen.screenshot()
        return screen.find_template_in_folder(img, "warehouse/open", threshold=0.75)

    def deposit_all(self):
        """
        Depose tous les items de l'inventaire dans l'entrepot.
        Doit etre appele quand le joueur est a la maison.

        Methode :
        1. Ouvrir inventaire
        2. Pour chaque item, cliquer dessus puis cliquer 'Stocker'
        3. Repeter jusqu'a inventaire vide
        """
        self.log("[ENTREPOT] Depot des items...")
        self.open_inventory()
        self._delay(0.5)

        deposited = 0
        max_attempts = 50  # securite (borne dure)
        hit_limit = True
        inv_slots = self.cfg.get("inventory_slots", [])
        if not inv_slots:
            warn_once("warehouse.inventory_slots",
                      "inventory_slots non calibres - depot limite au scan template 'inventory/item'",
                      self.log)

        # Regle : on SELECTIONNE toujours un item d'abord, puis on clique 'Stocker'
        # seulement s'il apparait. Evite de marteler un bouton 'Stocker' statique.
        for _ in range(max_attempts):
            store = None
            if inv_slots:
                for slot in inv_slots:
                    self._click(slot["x"], slot["y"], hold=0.1)
                    self._delay(0.3)
                    store = self.find_store_button()
                    if store:
                        break
            else:
                item = screen.find_template_in_folder(
                    screen.screenshot(), "inventory/item", 0.7)
                if item:
                    self._click(item[0], item[1], hold=0.1)
                    self._delay(0.3)
                    store = self.find_store_button()

            if not store:
                hit_limit = False
                break  # plus rien a selectionner/stocker

            self._click(store[0], store[1], hold=0.1)
            self._delay(0.4)
            deposited += 1
            if self.antibot:
                self.antibot.click_delay()

        self.close_inventory()
        if hit_limit:
            self.log(f"[ENTREPOT] {deposited} items deposes (limite de {max_attempts} "
                     "atteinte - depot possiblement incomplet)")
        else:
            self.log(f"[ENTREPOT] {deposited} items deposes")
        return deposited

    def deposit_selective(self, keep_items=None):
        """
        Depose tout sauf certains items (ex: garder la nourriture).
        keep_items = liste de noms de templates a garder.
        """
        if keep_items is None:
            return self.deposit_all()

        self.log(f"[ENTREPOT] Depot selectif (garde: {keep_items})...")
        self.open_inventory()
        self._delay(0.5)

        deposited = 0
        templates_dir = TEMPLATES_DIR

        # Pre-calcule la liste des fichiers "keep" (une fois, pas dans la boucle).
        keep_files = []
        for keep in keep_items:
            keep_folder = templates_dir / "inventory" / keep
            if keep_folder.exists():
                keep_files.extend(keep_folder.glob("*.png"))

        item_folders = ["inventory/fish", "inventory/resource",
                        "inventory/mushroom", "inventory/fruit"]

        # Apres chaque depot, l'inventaire se retrie : on doit RE-CAPTURER l'ecran
        # a chaque tour (un screenshot fige donnerait des coordonnees obsoletes et
        # ferait cliquer sur le mauvais slot, voire stocker la nourriture a garder).
        max_passes = 50
        for _ in range(max_passes):
            img = screen.screenshot()

            # Trouver le premier item NON-garde a stocker
            target = None
            for item_folder in item_folders:
                folder_path = templates_dir / item_folder
                if not folder_path.exists():
                    continue
                items = []
                for tpl_file in folder_path.glob("*.png"):
                    items.extend(screen.find_all_templates(img, tpl_file, 0.7))
                for ix, iy, _ in items:
                    should_keep = False
                    for kf in keep_files:
                        check = screen.find_template(img, kf, 0.8)
                        if check and abs(check[0] - ix) < 30 and abs(check[1] - iy) < 30:
                            should_keep = True
                            break
                    if not should_keep:
                        target = (ix, iy)
                        break
                if target:
                    break

            if not target:
                break  # plus rien a stocker

            self._click(target[0], target[1], hold=0.1)
            self._delay(0.3)
            store = self.find_store_button()
            if not store:
                break
            self._click(store[0], store[1], hold=0.1)
            deposited += 1
            self._delay(0.4)

        self.close_inventory()
        self.log(f"[ENTREPOT] {deposited} items deposes (selectif)")
        return deposited
