"""
BaseBot - socle commun a tous les bots Wraith.

Centralise ce qui etait copie-colle (et divergeait) dans chaque bot :
- construction (config / antibot / running / paused / on_status / stats)
- log prefixe
- cycle de vie run() -> _run() avec nettoyage GARANTI en finally :
  relache la souris (clic jamais colle) et ferme les instances mss du thread
  (corrige la fuite de handles GDI sur sessions longues).
- garde de boucle commune (pause + stop + anti-bot) : un seul endroit a corriger.
- sleep interruptible et attente de hotkey NON bloquante (evite les threads
  zombies bloques dans keyboard.wait apres un Stop).
"""

import time

try:
    import keyboard
except ImportError:
    keyboard = None

from core.antibot import AntiBot
from core.clicker import mouse_up
from core.game import Screen


class BaseBot:
    NAME = "Bot"
    LOG_PREFIX = "BOT"
    ANTIBOT_PROFILE = "normal"

    def __init__(self, config, antibot=None, on_status=None):
        self.cfg = config
        self.on_status = on_status or print
        self.antibot = antibot or AntiBot(profile=self.ANTIBOT_PROFILE, log=self._log)
        self.running = False
        self.paused = False
        self.stats = {}

    # ── Logs ────────────────────────────────────────────────────────────

    def _log(self, msg):
        self.on_status(f"  [{self.LOG_PREFIX}] {msg}")

    def log(self, msg):
        self._log(msg)

    # ── Cycle de vie ────────────────────────────────────────────────────

    def run(self, *args):
        """Wrapper commun : garantit le nettoyage meme en cas d'exception."""
        self.running = True
        try:
            self._run(*args)
        finally:
            self.running = False
            self._cleanup()

    def _run(self, *args):
        raise NotImplementedError

    def _cleanup(self):
        """Relache la souris et ferme le mss du thread courant (anti-fuite GDI)."""
        try:
            mouse_up()
        except Exception:
            pass
        try:
            Screen.close_all_current_thread()
        except Exception:
            pass

    def stop(self):
        self.running = False
        # Relache defensivement le clic gauche : un bot interrompu en plein
        # clic maintenu (peche/insecte/photo) ne doit pas laisser le bouton colle.
        try:
            mouse_up()
        except Exception:
            pass

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    # ── Helpers de boucle ───────────────────────────────────────────────

    def wait_while_paused(self):
        while self.paused and self.running:
            time.sleep(0.1)

    def guard(self):
        """En-tete de boucle commun. Renvoie 'stop', 'break' ou None.
        Gere la pause, l'arret, et les checks anti-bot (session/pause AFK)."""
        self.wait_while_paused()
        if not self.running:
            return "stop"
        return self.antibot.pre_action(lambda: self.running)

    def interruptible_sleep(self, duration):
        """Sleep decoupe en tranches : reagit a Stop sans attendre la fin."""
        end = time.time() + duration
        while self.running:
            remaining = end - time.time()
            if remaining <= 0:
                break
            time.sleep(min(0.05, remaining))

    def wait_for_hotkey(self, key="f6", fallback=5):
        """Attend une touche de maniere INTERRUPTIBLE.
        keyboard.wait() bloque le thread pour toujours : apres un Stop, le bot
        reste vivant et reprend si l'utilisateur presse la touche plus tard
        (bot fantome). Ici on sonde en boucle et on sort des que running=False."""
        if keyboard is None:
            self._log(f"Module keyboard absent, lancement dans {fallback}s...")
            self.interruptible_sleep(fallback)
            return
        try:
            while self.running and not keyboard.is_pressed(key):
                time.sleep(0.05)
        except Exception as e:
            self._log(f"Attente {key.upper()} impossible ({type(e).__name__}), "
                      f"lancement dans {fallback}s...")
            self.interruptible_sleep(fallback)
