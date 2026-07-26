"""
AutoCook - Cuisine automatique multi-fourneau.
Techniques integrees de heartopia-auto-cooker et Heartopia-Instrument-MIDI :
- Detection QTE spatule par template matching (OpenCV)
- Clics humanises (offset aleatoire + timing variable)
- Support 1-4 fourneaux simultanes
- Timeout avec screenshot de debug
- Detection 'plus d'ingredients' pour arret auto
Ne consomme pas d'energie. Ingredients de l'inventaire uniquement.
"""

import time
import random
from pathlib import Path

try:
    import cv2
except ImportError:
    cv2 = None

from core.clicker import click
from core.game import Screen, TEMPLATES_DIR
from bots.base import BaseBot

screen = Screen()
DEBUG_DIR = Path(__file__).parent.parent / "logs"


class AutoCook(BaseBot):
    """Bot de cuisine automatique avec multi-stove et QTE."""

    NAME = "AutoCook"
    DESCRIPTION = "Cuisine automatique multi-fourneau (inventaire uniquement)"

    LOG_PREFIX = "CUISINE"

    # Etats du bot
    STATE_WAITING = "attente"
    STATE_COOKING = "cuisson"
    STATE_DONE = "termine"

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.state = self.STATE_WAITING
        self.stats = {"cooked": 0, "qte_hit": 0, "qte_miss": 0, "no_ingredients": 0}
        self.last_click_time = 0
        self.min_click_interval = 0.3
        self.save_debug = config.get("save_error_screenshots", False)
        self.cook_threshold = config.get("cook_threshold", 0.7)

    def _set_state(self, new_state):
        if new_state != self.state:
            self.state = new_state
            self.log(f"Etat: {new_state}")

    # ── Clics humanises (technique auto-cooker) ─────────────────────────

    def _humanized_click(self, x, y):
        """
        Clic humanise avec :
        - Offset aleatoire de position
        - Delai variable entre clics
        - Double-clic simule pour certaines actions
        """
        now = time.time()
        if now - self.last_click_time < self.min_click_interval:
            time.sleep(self.min_click_interval - (now - self.last_click_time))

        jx, jy = self.antibot.jitter(x, y)
        click(jx, jy, hold=random.uniform(0.05, 0.12))
        self.last_click_time = time.time()

    # ── Detection ───────────────────────────────────────────────────────

    def _find(self, template_folder, threshold=None):
        """Cherche un template et retourne (x, y, conf) ou None."""
        img = screen.screenshot()
        return screen.find_template_in_folder(
            img, template_folder, threshold or self.cook_threshold)

    def _find_all(self, template_folder, threshold=None):
        """Cherche toutes les occurrences d'un template."""
        img = screen.screenshot()
        results = []
        folder = TEMPLATES_DIR / template_folder
        if not folder.exists():
            return results
        for img_path in folder.glob("*.png"):
            found = screen.find_all_templates(
                img, str(img_path), threshold or self.cook_threshold)
            results.extend(found)
        return results

    def _find_spatula(self):
        return self._find("cooking/spatula")

    def _find_start(self):
        return self._find("cooking/start")

    def _find_done(self):
        return self._find("cooking/done")

    def _find_no_ingredients(self):
        return self._find("cooking/no_ingredients")

    def _find_has_ingredients(self):
        return self._find("cooking/has_ingredients")

    # ── Debug ───────────────────────────────────────────────────────────

    def _save_debug_screenshot(self, reason=""):
        """Sauvegarde un screenshot pour debug (technique auto-cooker)."""
        if not self.save_debug or cv2 is None:
            return
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        img = screen.screenshot()
        ts = time.strftime("%Y%m%d_%H%M%S")
        path = DEBUG_DIR / f"cook_debug_{ts}_{reason}.png"
        cv2.imwrite(str(path), img)
        self.log(f"Debug screenshot: {path.name}")

    # ── Cuisson d'un plat ───────────────────────────────────────────────

    def _cook_one(self):
        """Cuisine un plat avec gestion QTE spatule."""
        self._set_state(self.STATE_COOKING)
        start = time.time()
        timeout = 60

        while self.running and time.time() - start < timeout:
            self.wait_while_paused()
            # QTE spatule - priorite absolue, scan rapide
            spatula = self._find_spatula()
            if spatula:
                sx, sy, conf = spatula
                self.antibot.reaction_delay()
                self._humanized_click(sx, sy)
                self.stats["qte_hit"] += 1
                self.log(f"Spatule ! (conf: {conf:.2f})")
                self.antibot.sleep(0.3, 0.1)
                continue

            # Plat termine ?
            done = self._find_done()
            if done:
                dx, dy, _ = done
                self.antibot.sleep(0.3, 0.1)
                self._humanized_click(dx, dy)
                self.stats["cooked"] += 1
                self._set_state(self.STATE_DONE)
                self.log(f"Plat OK ! (total: {self.stats['cooked']})")
                return True

            # Plus d'ingredients ?
            no_ing = self._find_no_ingredients()
            if no_ing:
                self.stats["no_ingredients"] += 1
                self.log("Plus d'ingredients")
                return False

            time.sleep(0.10)  # scan rapide pour ne pas rater le QTE

        # Timeout
        self.log("Timeout cuisson")
        self._save_debug_screenshot("timeout")
        return False

    # ── Multi-stove : detecter et lancer plusieurs fourneaux ────────────

    def _find_all_start_buttons(self):
        """
        Detecte tous les boutons 'start' visibles (multi-fourneau).
        Technique inspiree de Heartopia-Instrument-MIDI.
        """
        return self._find_all("cooking/start")

    def _cook_multi_stove(self):
        """
        Gere plusieurs fourneaux simultanement.
        Detecte tous les boutons start visibles et les lance en sequence,
        puis surveille les QTE de tous les fourneaux.
        """
        starts = self._find_all_start_buttons()
        if not starts:
            return 0

        stove_count = len(starts)
        self.log(f"{stove_count} fourneau(x) detecte(s)")

        # Lancer chaque fourneau
        for sx, sy, conf in starts:
            if not self.running:
                break
            self._humanized_click(sx, sy)
            self.antibot.sleep(0.8, 0.2)

        # Surveiller les QTE de tous les fourneaux
        cooked = 0
        recent_done = []  # positions des 'done' deja cliques (anti double-comptage)
        start_time = time.time()
        max_time = 120  # 2 min max pour tous les fourneaux

        while self.running and time.time() - start_time < max_time:
            self.wait_while_paused()
            if not self.running:
                break
            # Scanner pour spatule
            spatula = self._find_spatula()
            if spatula:
                sx, sy, _ = spatula
                self.antibot.reaction_delay()
                self._humanized_click(sx, sy)
                self.stats["qte_hit"] += 1
                self.antibot.sleep(0.2, 0.05)
                continue

            # Scanner pour plat termine
            done = self._find_done()
            if done:
                dx, dy, _ = done
                # Ne pas recompter le meme fourneau si son template 'done' reste
                # affiche plusieurs frames (tolerance ~25px).
                already = any(abs(dx - px) < 25 and abs(dy - py) < 25
                              for px, py in recent_done)
                self.antibot.sleep(0.2, 0.05)
                self._humanized_click(dx, dy)
                if not already:
                    recent_done.append((dx, dy))
                    cooked += 1
                    self.stats["cooked"] += 1
                    self.log(f"Plat OK ! ({cooked}/{stove_count})")
                self.antibot.sleep(0.3, 0.1)

                if cooked >= stove_count:
                    break
                continue

            time.sleep(0.10)

        return cooked

    # ── Boucle principale ───────────────────────────────────────────────

    def _run(self):
        self.antibot.reset_session()
        self.log("Demarrage cuisine automatique")
        self.log("Placez-vous devant le(s) fourneau(x), selectionnez une recette")

        consecutive_fails = 0
        idle_scans = 0   # iterations sans aucun fourneau detecte (mode simple)
        use_multi = self.cfg.get("multi_stove", False)

        while self.running:
            check = self.guard()
            if check == "stop":
                break
            if check == "break":
                continue

            if use_multi:
                # Mode multi-fourneau
                cooked = self._cook_multi_stove()
                if cooked > 0:
                    consecutive_fails = 0
                    self.antibot.sleep(1.5, 0.5)
                else:
                    consecutive_fails += 1
            else:
                # Mode simple
                start_btn = self._find_start()
                if start_btn:
                    idle_scans = 0
                    sx, sy, _ = start_btn
                    self.antibot.reaction_delay()
                    self._humanized_click(sx, sy)
                    self.antibot.sleep(1.0, 0.3)

                    if self._cook_one():
                        consecutive_fails = 0
                        self.antibot.sleep(1.5, 0.5)
                    else:
                        consecutive_fails += 1
                else:
                    # Aucun bouton 'start' : sinon boucle infinie silencieuse si
                    # on n'est pas devant un fourneau / mauvais ecran.
                    idle_scans += 1
                    if idle_scans >= 40:  # ~20s sans rien voir
                        self.log("Aucun fourneau detecte (40 scans) - arret")
                        break
                    self.antibot.sleep(0.5, 0.2)

            if consecutive_fails >= 3:
                self.log("3 echecs consecutifs, arret (plus d'ingredients?)")
                break

        self.log(f"Arrete. Stats: {self.stats}")
