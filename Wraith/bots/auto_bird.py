"""
AutoBird - Observation d'oiseaux automatique.
Detecte les oiseaux, vise avec le scanner, prend la photo.
"""

from core.clicker import click, hold_click
from core.game import Screen, TEMPLATES_DIR
from core.warn_once import warn_once
from bots.base import BaseBot

screen = Screen()


class AutoBird(BaseBot):
    """Bot d'observation d'oiseaux."""

    NAME = "AutoBird"
    DESCRIPTION = "Observation et photo d'oiseaux automatique"
    LOG_PREFIX = "OISEAU"

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.stats = {"photos": 0}
        self.bird_threshold = config.get("bird_threshold", 0.7)

    def _check_templates(self):
        """Avertit une seule fois si les templates d'oiseaux manquent."""
        folder = TEMPLATES_DIR / "birds"
        if not folder.exists() or not any(folder.glob("*.png")):
            warn_once("bird.templates",
                      "templates/birds vide ou absent - aucun oiseau ne sera detecte",
                      self.log)

    def find_bird(self):
        """Detecte un oiseau a l'ecran."""
        img = screen.screenshot()
        return screen.find_template_in_folder(img, "birds", threshold=self.bird_threshold)

    def take_photo(self, x, y):
        """Vise et prend une photo (avec jitter anti-detection)."""
        jx, jy = self.antibot.jitter(x, y)
        hold_click(jx, jy, duration=1.5)  # maintenir pour verrouiller
        self.antibot.sleep(0.5, 0.15)
        jx, jy = self.antibot.jitter(x, y)
        click(jx, jy, hold=0.1)  # prendre la photo
        self.stats["photos"] += 1
        self.log(f"Photo prise ! (total: {self.stats['photos']})")

    def _run(self):
        """Boucle principale."""
        self.antibot.reset_session()
        self.log("Demarrage de l'observation d'oiseaux")
        self.log("Equipez le scanner et explorez")
        self._check_templates()

        while self.running:
            check = self.guard()
            if check == "stop":
                break
            if check == "break":
                continue

            bird = self.find_bird()
            if bird:
                bx, by, _ = bird
                self.log(f"Oiseau detecte a ({bx},{by})")
                self.take_photo(bx, by)
                self.antibot.sleep(3.0, 0.8)
            else:
                self.antibot.sleep(2.0, 0.5)

            # Limite de session anti-detection
            if self.antibot.session_expired():
                self.log(f"Session max atteinte ({self.antibot.session_elapsed_str()})")
                break

        self.log(f"Arrete. Stats: {self.stats}")
