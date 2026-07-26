"""
Systeme Anti-Detection pour Wraith.
Humanise toutes les actions pour eviter la detection par le serveur.
PRIORITE ABSOLUE - ban permanent, zero tolerance, sans appel.

Strategies :
- Delais gaussiens (jamais de timing regulier)
- Pauses AFK periodiques (simule un joueur qui fait autre chose)
- Jitter sur les positions de clic (jamais le meme pixel)
- Variation de vitesse (periodes rapides et lentes)
- Comportements idle aleatoires (camera, mouvements)
- Limite de session (jamais tourner trop longtemps)
- Ordre aleatoire partiel (pas toujours la meme sequence)
"""

import time
import random
import math
import threading


class AntiBot:
    """
    Gestionnaire anti-detection. Chaque bot recoit une instance
    et appelle ses methodes entre chaque action.
    """

    PROFILES = {
        "paranoid": {
            "delay_mult": 1.8,
            "break_min": 600,
            "break_max": 1200,
            "break_dur_min": 120,
            "break_dur_max": 420,
            "micro_pause_chance": 0.15,
            "idle_chance": 0.08,
            "session_max": 3600,
            "click_jitter": 5,
            "reaction_min": 0.25,
            "reaction_max": 0.6,
        },
        "normal": {
            "delay_mult": 1.0,
            "break_min": 900,
            "break_max": 1800,
            "break_dur_min": 60,
            "break_dur_max": 300,
            "micro_pause_chance": 0.10,
            "idle_chance": 0.05,
            "session_max": 7200,
            "click_jitter": 3,
            "reaction_min": 0.15,
            "reaction_max": 0.4,
        },
        "speed": {
            "delay_mult": 0.6,
            "break_min": 1500,
            "break_max": 2700,
            "break_dur_min": 30,
            "break_dur_max": 120,
            "micro_pause_chance": 0.05,
            "idle_chance": 0.02,
            "session_max": 14400,
            "click_jitter": 2,
            "reaction_min": 0.08,
            "reaction_max": 0.25,
        },
    }

    def __init__(self, profile="normal", log=None):
        self.log = log or (lambda msg: None)
        # Une instance AntiBot peut etre partagee par plusieurs bots (routines) :
        # ce verrou protege les compteurs/phases mutes depuis plusieurs threads.
        self._lock = threading.Lock()
        self.session_start = time.time()
        self.action_count = 0
        self.last_break = time.time()
        self._speed_phase = 1.0
        self._phase_until = time.time() + random.randint(60, 180)
        self.set_profile(profile)

    def set_profile(self, profile):
        self.profile_name = profile
        self.cfg = self.PROFILES.get(profile, self.PROFILES["normal"]).copy()
        self._next_break = self._rand_break_time()
        # Recaler aussi la phase de vitesse sur le nouveau profil.
        self._speed_phase = 1.0
        self._phase_until = time.time() + random.randint(60, 180)

    def _rand_break_time(self):
        return time.time() + random.randint(
            self.cfg["break_min"], self.cfg["break_max"]
        )

    def _update_speed_phase(self):
        """Alterne entre periodes rapides et lentes (comme un humain)."""
        with self._lock:
            if time.time() > self._phase_until:
                self._speed_phase = random.uniform(0.7, 1.4)
                self._phase_until = time.time() + random.randint(60, 240)

    # ── Delays ──────────────────────────────────────────────────────────

    def sleep(self, base, variance=None):
        """Delai gaussien. Le coeur de l'anti-detection."""
        if variance is None:
            variance = base * 0.3
        self._update_speed_phase()
        m = self.cfg["delay_mult"] * self._speed_phase
        delay = max(0.02, random.gauss(base * m, variance * m))
        time.sleep(delay)

    def click_delay(self):
        """Entre deux clics rapides (50-180ms)."""
        self.sleep(0.09, 0.04)

    def action_delay(self):
        """Entre deux actions majeures (250-700ms)."""
        with self._lock:
            self.action_count += 1
        self.sleep(0.4, 0.15)

        if random.random() < self.cfg["micro_pause_chance"]:
            self.micro_pause()
        if random.random() < self.cfg["idle_chance"]:
            self.idle_behavior()

    def reaction_delay(self):
        """Simule un temps de reaction humain avant de reagir a un evenement."""
        delay = random.uniform(
            self.cfg["reaction_min"], self.cfg["reaction_max"]
        )
        time.sleep(delay * self.cfg["delay_mult"])

    def long_delay(self):
        """Delai long entre phases (1-4s)."""
        self.sleep(2.0, 1.0)

    def micro_pause(self):
        """Pause de reflexion (0.5-3s)."""
        time.sleep(random.uniform(0.5, 3.0) * self.cfg["delay_mult"])

    # ── Position & Variation ────────────────────────────────────────────

    def jitter(self, x, y):
        """Offset aleatoire sur un clic. Jamais le meme pixel exact."""
        r = self.cfg["click_jitter"]
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(0, r)
        return int(x + dist * math.cos(angle)), int(y + dist * math.sin(angle))

    def vary(self, value, pct=0.2):
        """Fait varier une valeur numerique de +-pct%."""
        return value * random.uniform(1 - pct, 1 + pct)

    def vary_int(self, value, pct=0.2):
        return int(self.vary(value, pct))

    # ── Breaks ──────────────────────────────────────────────────────────

    def should_break(self):
        return time.time() >= self._next_break

    def take_break(self, running_flag=None):
        """
        Pause AFK. Retourne False si le bot a ete stoppe pendant la pause.
        running_flag = lambda: bot.running (pour interrompre la pause).
        """
        duration = random.randint(
            self.cfg["break_dur_min"], self.cfg["break_dur_max"]
        )
        self.log(f"[ANTIBOT] Pause naturelle ({duration}s)...")

        end = time.time() + duration
        while time.time() < end:
            if running_flag and not running_flag():
                return False
            time.sleep(1)

        with self._lock:
            self.last_break = time.time()
            self._next_break = self._rand_break_time()
        self.log("[ANTIBOT] Reprise")
        return True

    def check_break(self, running_flag=None):
        """Verifie et prend une pause si necessaire."""
        if self.should_break():
            return self.take_break(running_flag)
        return False

    # ── Session ─────────────────────────────────────────────────────────

    def session_expired(self):
        return (time.time() - self.session_start) >= self.cfg["session_max"]

    def session_elapsed(self):
        return time.time() - self.session_start

    def session_elapsed_str(self):
        e = int(self.session_elapsed())
        return f"{e // 3600}h{(e % 3600) // 60:02d}m"

    def reset_session(self):
        with self._lock:
            self.session_start = time.time()
            self.action_count = 0
            self.last_break = time.time()
            self._next_break = self._rand_break_time()

    # ── Idle Behaviors ──────────────────────────────────────────────────

    def idle_behavior(self):
        """Simule un comportement idle aleatoire."""
        choice = random.choices(
            ["camera", "pause", "jitter"],
            weights=[3, 5, 2],
            k=1
        )[0]

        if choice == "camera":
            self._random_camera()
        elif choice == "pause":
            time.sleep(random.uniform(0.5, 2.0))
        elif choice == "jitter":
            self._mouse_jitter()

    def _random_camera(self):
        try:
            from core.movement import turn_camera
            turn_camera(random.randint(-40, 40))
            time.sleep(random.uniform(0.2, 0.6))
        except Exception:
            pass

    def _mouse_jitter(self):
        try:
            from core.clicker import move, mouse_pos
            x, y = mouse_pos()
            move(x + random.randint(-5, 5), y + random.randint(-5, 5))
        except Exception:
            pass

    # ── Humanized Helpers ───────────────────────────────────────────────

    def humanized_click(self, click_func, x, y, **kwargs):
        """Clic avec position jitteree + delai humain."""
        jx, jy = self.jitter(x, y)
        self.click_delay()
        return click_func(jx, jy, **kwargs)

    def partial_shuffle(self, items):
        """
        Melange partiel d'une liste. Plus naturel qu'un shuffle total :
        les elements proches peuvent etre echanges, pas les distants.
        """
        result = list(items)
        for i in range(len(result) - 1):
            if random.random() < 0.3:
                j = min(i + random.randint(1, 3), len(result) - 1)
                result[i], result[j] = result[j], result[i]
        return result

    def vary_route(self, steps):
        """Ajoute de la variation aux durees d'une route de deplacement."""
        return [
            {**s, "duration": self.vary(s["duration"])}
            if "duration" in s else s
            for s in steps
        ]

    # ── Pre-action Check (a appeler en debut de boucle) ─────────────────

    def pre_action(self, running_flag=None):
        """
        Check complet a appeler en debut de chaque cycle de bot.
        Retourne 'stop' si le bot doit s'arreter,
        'break' si une pause a ete prise, None sinon.
        """
        if running_flag and not running_flag():
            return "stop"
        if self.session_expired():
            self.log(f"[ANTIBOT] Session max ({self.cfg['session_max']//3600}h) atteinte")
            return "stop"
        if self.check_break(running_flag):
            return "break"
        return None
