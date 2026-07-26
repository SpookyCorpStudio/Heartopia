"""
Systeme de routines - Enchainer plusieurs bots automatiquement.
Permet de creer des sequences comme : Ressources -> Depot -> Peche -> Depot -> Jardin.
"""

import time
import threading


class RoutineStep:
    """Une etape dans une routine."""

    def __init__(self, bot_class, name, duration=None, config_override=None, args=None):
        """
        bot_class: la classe du bot (AutoResource, AutoFish, etc.)
        name: nom affiche
        duration: duree max en secondes (None = jusqu'a fin naturelle)
        config_override: dict de config supplementaire
        args: args passes a bot.run()
        """
        self.bot_class = bot_class
        self.name = name
        self.duration = duration
        self.config_override = config_override or {}
        self.args = args or ()


class Routine:
    """Execute une sequence d'etapes de bot."""

    NAME = "Routine"

    def __init__(self, name, steps, config, antibot=None, on_status=None, loop=True):
        """
        name: nom de la routine
        steps: list[RoutineStep]
        loop: si True, repete la routine en boucle
        """
        self.name = name
        self.steps = steps
        self.config = config
        self.antibot = antibot
        self.on_status = on_status or print
        self.loop = loop
        self.running = False
        self.paused = False
        self.current_bot = None
        self.current_step_idx = 0
        self.stats = {"cycles": 0, "steps_done": 0}
        # Protege current_bot : stop() (thread externe) et run() (thread routine)
        # y accedent en concurrence -> evite un AttributeError TOCTOU.
        self._bot_lock = threading.Lock()

    def log(self, msg):
        self.on_status(f"  [ROUTINE:{self.name}] {msg}")

    def _run_step_bot(self, bot, args, name):
        """Cible du thread : isole les exceptions du bot pour qu'un crash
        n'apparaisse pas comme une 'fin naturelle' silencieuse."""
        try:
            bot.run(*args)
        except Exception as e:
            self.log(f"[ERREUR] etape '{name}': {type(e).__name__}: {e}")

    def run(self):
        self.running = True
        self.log(f"Demarrage routine '{self.name}' ({len(self.steps)} etapes)")

        if not self.steps:
            # Sans etapes, la boucle tournerait a 100% CPU (for vide + cycles++).
            self.log("Aucune etape dans la routine - arret")
            self.running = False
            return

        while self.running:
            for i, step in enumerate(self.steps):
                if not self.running:
                    break

                # Pause
                while self.paused and self.running:
                    time.sleep(0.1)
                if not self.running:
                    break

                self.current_step_idx = i
                self.log(f"Etape {i+1}/{len(self.steps)}: {step.name}")

                # Creer le bot avec la config
                merged_cfg = {**self.config, **step.config_override}
                bot = step.bot_class(merged_cfg, antibot=self.antibot, on_status=self.on_status)

                # stop() a pu etre demande pendant la creation du bot : ne pas
                # demarrer un thread qu'on devrait deja arreter.
                if not self.running:
                    break
                with self._bot_lock:
                    self.current_bot = bot

                # Lancer le bot dans un thread (exceptions capturees)
                bot_thread = threading.Thread(
                    target=self._run_step_bot,
                    args=(bot, step.args, step.name),
                    daemon=True,
                )
                bot_thread.start()

                # Attendre la duree ou la fin naturelle
                if step.duration:
                    start = time.time()
                    while bot_thread.is_alive() and self.running:
                        if time.time() - start >= step.duration:
                            bot.stop()
                            break
                        time.sleep(0.5)
                else:
                    while bot_thread.is_alive() and self.running:
                        time.sleep(0.5)

                # S'assurer que le bot est bien arrete
                bot.stop()
                bot_thread.join(timeout=10)
                if bot_thread.is_alive():
                    # Le thread n'a pas honore le stop a temps : on previent au lieu
                    # de demarrer l'etape suivante par-dessus (clics entrelaces).
                    self.log(f"[WARN] etape '{step.name}' ne s'est pas arretee a temps - "
                             "on continue (le thread daemon finira par sortir)")
                with self._bot_lock:
                    self.current_bot = None
                self.stats["steps_done"] += 1

                # Pause anti-bot entre les etapes
                if self.antibot and self.running:
                    self.antibot.long_delay()

            self.stats["cycles"] += 1
            self.log(f"Cycle {self.stats['cycles']} termine")

            if not self.loop:
                break

            # Pause entre les cycles
            if self.antibot and self.running:
                self.antibot.long_delay()

        self.log(f"Routine terminee. {self.stats['cycles']} cycles, {self.stats['steps_done']} etapes")

    def stop(self):
        self.running = False
        # Copie locale sous verrou : evite l'AttributeError si le thread routine
        # remet current_bot a None entre le test et l'appel.
        with self._bot_lock:
            bot = self.current_bot
        if bot:
            bot.stop()


# ============================================================================
#  Routines pre-definies
# ============================================================================

def create_farm_and_deposit(config, antibot=None, on_status=None):
    """Routine : Farm ressources -> Depot entrepot (boucle)."""
    from bots.auto_resource import AutoResource

    steps = [
        RoutineStep(AutoResource, "Farm Ressources", duration=1200),  # 20 min
    ]
    return Routine("Farm & Depot", steps, config, antibot, on_status, loop=True)


def create_fishing_pro(config, antibot=None, on_status=None):
    """Routine : Peche avec boosts -> Depot (boucle)."""
    from bots.auto_fish import AutoFish

    steps = [
        RoutineStep(AutoFish, "Peche Pro", duration=1800),  # 30 min
    ]
    return Routine("Peche Pro", steps, config, antibot, on_status, loop=True)


def create_full_auto(config, antibot=None, on_status=None):
    """Routine : Ressources -> Peche -> Jardin (cycle complet)."""
    from bots.auto_resource import AutoResource
    from bots.auto_fish import AutoFish
    from bots.auto_garden import AutoGarden

    steps = [
        RoutineStep(AutoGarden, "Jardin", duration=120),      # 2 min
        RoutineStep(AutoResource, "Ressources", duration=900), # 15 min
        RoutineStep(AutoFish, "Peche", duration=900),          # 15 min
    ]
    return Routine("Full Auto", steps, config, antibot, on_status, loop=True)
