"""
Deplacement du personnage dans Heartopia.
WASD + Shift (courir) + Espace (sauter).
"""

import time
import threading

from core.clicker import (
    key_down as _vk_down,
    key_up as _vk_up,
    right_down,
    right_up,
    send_input_rel_move,
)

# Virtual Key Codes
VK = {
    "w": 0x57, "a": 0x41, "s": 0x53, "d": 0x44,
    "shift": 0x10, "space": 0x20,
}


def _key_down(key):
    # SendInput + scancode : Unity ignore keybd_event(scancode=0).
    _vk_down(VK[key])


def _key_up(key):
    _vk_up(VK[key])


def walk(direction, duration=1.0, run=False, should_stop=None):
    """
    Marche dans une direction pendant une duree.
    direction = 'w', 'a', 's', 'd' ou combinaison ('wa' = diagonale)
    should_stop = callback optionnel : si renvoie True, on relache et on sort
    immediatement (rend le Stop reactif au lieu d'attendre la fin du pas).
    """
    if run:
        _key_down("shift")
        time.sleep(0.05)

    for key in direction:
        if key in VK:
            _key_down(key)

    # Sommeil par tranches pour pouvoir s'arreter vite.
    elapsed = 0.0
    while elapsed < duration:
        if should_stop and should_stop():
            break
        chunk = min(0.1, duration - elapsed)
        time.sleep(chunk)
        elapsed += chunk

    for key in direction:
        if key in VK:
            _key_up(key)

    if run:
        _key_up("shift")


def jump():
    """Sauter."""
    _key_down("space")
    time.sleep(0.1)
    _key_up("space")


def turn_camera(dx, dy=0):
    """
    Tourne la camera en deplacant la souris (clic droit maintenu), via SendInput.
    dx > 0 = droite, dx < 0 = gauche.
    NB: certains jeux Unity lisent la camera en raw-input/DirectInput et peuvent
    ignorer meme SendInput - a verifier en jeu.
    """
    right_down()
    try:
        time.sleep(0.05)
        send_input_rel_move(int(dx), int(dy))
        time.sleep(0.1)
    finally:
        # Garantit que le bouton droit est relache meme si une exception survient
        # (sinon la camera reste bloquee, clic droit colle).
        right_up()


def stop():
    """Arrete tout mouvement."""
    for key in VK.values():
        _vk_up(key)


# ============================================================================
#  Auto Walk (inspire de Heartopia-Instrument-MIDI)
# ============================================================================

class AutoWalk:
    """
    Marche automatique avec camera lock.
    Maintient une direction + empeche la camera de tourner.
    """

    def __init__(self):
        self.walking = False
        self._direction = None
        self._running = False

    def start(self, direction="w", run=True):
        """Demarre la marche continue dans une direction."""
        self.stop_walk()
        self._direction = direction
        self._running = run

        if run:
            _key_down("shift")
            time.sleep(0.02)

        for key in direction:
            if key in VK:
                _key_down(key)

        self.walking = True

    def stop_walk(self):
        """Arrete la marche continue."""
        if not self.walking:
            return

        if self._direction:
            for key in self._direction:
                if key in VK:
                    _key_up(key)

        if self._running:
            _key_up("shift")

        self.walking = False
        self._direction = None
        self._running = False

    def change_direction(self, new_direction, run=True):
        """Change de direction sans s'arreter."""
        self.stop_walk()
        self.start(new_direction, run)


class CameraLock:
    """
    Verrouille la camera en position fixe.
    Compense les mouvements de camera non desires.
    """

    def __init__(self):
        self.locked = False
        self._lock_dx = 0

    def lock(self):
        """Verrouille la camera a la position actuelle."""
        self.locked = True

    def unlock(self):
        """Deverrouille la camera."""
        self.locked = False

    def compensate(self, dx=0, dy=0):
        """
        A appeler periodiquement pour recentrer la camera.
        Utile quand le terrain fait tourner la camera automatiquement.
        Passe (dx, dy) pour appliquer une correction reelle ; sans argument
        c'est un no-op (rien a compenser).
        """
        if not self.locked or (dx == 0 and dy == 0):
            return
        # Mouvement correctif pour stabiliser (SendInput), bouton garanti relache.
        right_down()
        try:
            time.sleep(0.02)
            send_input_rel_move(int(dx), int(dy))
            time.sleep(0.02)
        finally:
            right_up()


# ============================================================================
#  Route Recorder / Player
# ============================================================================

class RouteRecorder:
    """
    Enregistre les mouvements du joueur pour les rejouer.
    Utilise les touches WASD pour capturer la sequence.
    """

    def __init__(self):
        self.steps = []
        self.recording = False
        self._current_keys = set()
        self._step_start = 0
        # on_key_change vient du thread de hook clavier, start/stop du thread GUI :
        # un verrou protege l'etat partage (liste steps, set de touches).
        self._lock = threading.Lock()

    def start_recording(self):
        """Demarre l'enregistrement."""
        with self._lock:
            self.steps = []
            self.recording = True
            self._current_keys = set()
            self._step_start = time.time()

    def stop_recording(self):
        """Arrete l'enregistrement et finalise la derniere etape."""
        with self._lock:
            if self._current_keys and self.recording:
                duration = time.time() - self._step_start
                if duration > 0.1:
                    self.steps.append({
                        "direction": "".join(sorted(self._current_keys)),
                        "duration": round(duration, 2),
                        "run": True,
                    })
            self.recording = False
            self._current_keys = set()
            return list(self.steps)

    def on_key_change(self, keys_pressed):
        """
        A appeler quand les touches changent.
        keys_pressed = set de touches actives ('w', 'a', 's', 'd').
        """
        with self._lock:
            if not self.recording:
                return

            wasd = keys_pressed & {"w", "a", "s", "d"}
            if wasd != self._current_keys:
                # Sauvegarder l'etape precedente
                if self._current_keys:
                    duration = time.time() - self._step_start
                    if duration > 0.1:
                        self.steps.append({
                            "direction": "".join(sorted(self._current_keys)),
                            "duration": round(duration, 2),
                            "run": True,
                        })
                self._current_keys = wasd
                self._step_start = time.time()

    def play(self, steps=None, speed_mult=1.0, running_check=None):
        """Rejoue une sequence de mouvements enregistree."""
        route = steps or self.steps
        for step in route:
            if running_check and not running_check():
                stop()
                return False

            d = step.get("direction", "w")
            t = step.get("duration", 1.0) / speed_mult
            r = step.get("run", True)

            walk(d, duration=t, run=r,
                 should_stop=(lambda: not running_check()) if running_check else None)
            time.sleep(0.05)

        return True
