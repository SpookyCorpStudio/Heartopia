"""
AutoGarden - Jardin automatique.
Plante, arrose, desherbe, recolte. Ne coute pas d'energie pour recolter.
Arroser coute de l'energie. Cycle : recolter > desherber > arroser > planter.
Supporte plusieurs parcelles.
"""

import time
from pathlib import Path
from core.clicker import click
from core.game import Screen, TEMPLATES_DIR
from core.survival import Survival
from bots.base import BaseBot

screen = Screen()


class AutoGarden(BaseBot):
    """Bot de jardinage automatique."""

    NAME = "AutoGarden"
    DESCRIPTION = "Planter, arroser, desherber et recolter"
    LOG_PREFIX = "JARDIN"

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.survival = Survival(config, log=self._log)
        self.stats = {"planted": 0, "watered": 0, "harvested": 0, "weeded": 0, "cycles": 0}
        self.cycle_wait = config.get("garden_cycle_wait", 120)  # secondes entre cycles
        self.plot_threshold = config.get("garden_threshold", 0.65)

    # ── Detection parcelles ─────────────────────────────────────────────

    def _find_plots(self):
        """Detecte les parcelles et leur etat."""
        img = screen.screenshot()
        plots = []

        # Priorite : recolter > desherber > arroser > planter
        # Scan dossier-par-dossier (plusieurs variantes par etat)
        for state, folder in [
            ("ready", "garden/ready"),
            ("weedy", "garden/weed"),
            ("dry", "garden/dry"),
            ("empty", "garden/empty"),
        ]:
            folder_path = TEMPLATES_DIR / folder
            if not folder_path.exists():
                continue
            for tpl_file in folder_path.glob("*.png"):
                results = screen.find_all_templates(img, tpl_file, self.plot_threshold)
                for x, y, conf in results:
                    plots.append((x, y, state))

        return plots

    # ── Actions ─────────────────────────────────────────────────────────

    def _harvest(self, x, y):
        jx, jy = self.antibot.jitter(x, y)
        click(jx, jy, hold=0.1)
        self.antibot.sleep(0.7, 0.2)
        self.stats["harvested"] += 1

    def _weed(self, x, y):
        jx, jy = self.antibot.jitter(x, y)
        click(jx, jy, hold=0.1)
        self.antibot.sleep(0.5, 0.15)
        self.stats["weeded"] += 1

    def _water(self, x, y):
        jx, jy = self.antibot.jitter(x, y)
        click(jx, jy, hold=0.1)
        self.antibot.sleep(0.6, 0.2)
        self.stats["watered"] += 1

    def _plant(self, x, y):
        jx, jy = self.antibot.jitter(x, y)
        click(jx, jy, hold=0.1)
        self.antibot.sleep(0.8, 0.2)
        self.stats["planted"] += 1

    # ── Cycle de jardinage ──────────────────────────────────────────────

    def _garden_cycle(self):
        """Un cycle complet : scanner et agir sur toutes les parcelles."""
        plots = self._find_plots()

        if not plots:
            self.log("Aucune parcelle detectee")
            return False

        self.log(f"{len(plots)} parcelle(s) detectee(s)")

        # Randomiser un peu l'ordre des parcelles de meme type
        plots = self.antibot.partial_shuffle(plots)

        for x, y, state in plots:
            if not self.running:
                break

            self.wait_while_paused()

            if state == "ready":
                self.log(f"Recolte ({x},{y})")
                self._harvest(x, y)
            elif state == "weedy":
                self.log(f"Desherbage ({x},{y})")
                self._weed(x, y)
            elif state == "dry":
                # Arroser coute de l'energie : manger d'abord si besoin (seuil
                # config energy_threshold via need_eat), puis arroser.
                if self.survival.need_eat():
                    self.log("Energie basse, repas avant arrosage")
                    self.survival.eat()
                self.log(f"Arrosage ({x},{y})")
                self._water(x, y)
            elif state == "empty":
                self.log(f"Plantation ({x},{y})")
                self._plant(x, y)

            self.antibot.click_delay()

        self.stats["cycles"] += 1
        return True

    # ── Boucle principale ───────────────────────────────────────────────

    def _run(self):
        self.antibot.reset_session()
        self.log("Demarrage jardinage automatique")
        self.log("Placez-vous devant vos parcelles")

        while self.running:
            check = self.guard()
            if check == "stop":
                break
            if check == "break":
                continue

            # Survie
            if self.survival.check_and_handle():
                self.antibot.action_delay()
                continue

            # Cycle de jardinage
            had_work = self._garden_cycle()

            if had_work:
                self.log(f"Cycle {self.stats['cycles']} termine. Stats: {self.stats}")

            # Attendre avant le prochain cycle (interruptible, respecte la pause)
            wait = int(self.antibot.vary(self.cycle_wait, 0.3))
            self.log(f"Prochain cycle dans {wait}s...")
            waited = 0
            while waited < wait and self.running:
                self.wait_while_paused()
                if not self.running:
                    break
                time.sleep(1)
                waited += 1

        self.log(f"Arrete. Stats: {self.stats}")
